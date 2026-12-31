"""Glue between the PolAnon tool page and the polanon package.

demo/worker.js runs this file in Pyodide, inside the visitor's browser. The update workflow runs the
same file with CPython before it accepts a new polanon release:

    python demo/glue.py --self-test

so a release that changes what the tool relies on fails there instead of breaking the published page.

One visit is one session with one mapping for the text and the files, in the order their values first
appeared. A visitor may have copied any token the page showed, so a token never gets another value:
the mapping only grows, and only clear() drops it. A value known from any part of the session is
masked in all of it, so a file is masked again when something learned later concerns it. Nothing is
kept anywhere but in this module's memory and in Pyodide's in-memory file system.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import polanon
from polanon import Anonymizer, default_guards
from polanon.guards.denylist import DenylistGuard

# A token as PolAnon and a model write it: <OSOBA_1>, <OSOBA_1:celownik> for a name in another
# case, <OSOBA_1:nazwisko> and <OSOBA_1:nazwisko:celownik> for the surname alone.
_TOKEN = re.compile(r"<[A-Z_]+_\d+(?::[a-ząćęłńóśźż]+){0,2}>")
# The token alone, as the mapping names it.
_TOKEN_NAME = re.compile(r"<[A-Z_]+_\d+")
# What a file name cannot hold on some system.
_NOT_IN_A_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')

#: Characters of a masked file shown on the page; the file itself is whole.
PREVIEW_CHARS = 4000
#: Words a visitor may add to hide, and the longest of them.
MAX_TERMS = 200
MAX_TERM_CHARS = 200
#: What tells the name of a masked copy from the original, unless the page gives its own word.
MASKED_SUFFIX = "zamaskowany"
#: How many times at most the text and the files are masked in turn, each with what the other told.
_PASSES = 4

# Rules only: spaCy and its language model are too large to load in a browser. The last guard of
# default_guards is its denylist; the visitor's own words replace it, and the rules are built once.
_RULES = default_guards(with_ner=False)[:-1]

_work = Path("/work")
_terms: list[str] = []
_anonymizer = Anonymizer([*_RULES, DenylistGuard([])])
# id -> the file's record; a dict keeps the order the files were added in.
_files: dict[str, dict[str, object]] = {}
# Every token of the session with its value. Entries are only added, and only clear() drops them.
_mapping: dict[str, str] = {}
# Tokens whose values are no longer looked for: a word no longer hidden, a piece of a value typed
# since. They still restore, no other value takes them, and a value found again gets its own back.
_resting: set[str] = set()
# Tokens first given in the text, where a value may still be half typed.
_typed: set[str] = set()
_masked = ""


def version() -> str:
    return str(getattr(polanon, "__version__", ""))


def mask(text: str) -> str:
    """Mask the visitor's text, and again each file it tells something new about.

    JSON: masked, mapping (the tokens the text and the files now hold) and files, as in files().
    """
    global _masked
    for _ in range(_PASSES):
        _masked = _mask_known(lambda known: _anonymizer.anonymize_sync(text, known), _typed).anonymized
        _rest_typed_pieces()
        before = _known()
        _mask_files()
        if _known() == before:
            break
    shown = {"masked": _masked, "mapping": _in_use(), "files": _listed()}
    return json.dumps(shown, ensure_ascii=False)


def restore(text: str) -> str:
    """Put the real values back into an answer. JSON: [text, token or null] segments.

    Each token is restored by polanon itself, so the page can highlight what came back. If the
    pieces ever disagree with restoring the whole text, the whole text wins, without highlights.
    """
    whole = Anonymizer.restore(text, _mapping)
    segments: list[list[str | None]] = []
    last = 0
    for match in _TOKEN.finditer(text):
        value = Anonymizer.restore(match.group(), _mapping)
        if value == match.group():
            continue
        segments.append([text[last : match.start()], None])
        segments.append([value, match.group()])
        last = match.end()
    segments.append([text[last:], None])
    if "".join(piece for piece, _ in segments) != whole:
        segments = [[whole, None]]
    return json.dumps(segments, ensure_ascii=False)


def source_path(file_id: str, name: str) -> str:
    """Where the page writes a file before add_file(): a directory of its own, and its bare name."""
    folder = _work / "in" / _safe_id(file_id)
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder / (Path(name.replace("\\", "/")).name or "plik"))


def add_file(file_id: str, name: str, suffix: str = MASKED_SUFFIX) -> str:
    """Take a file written at source_path() into the session and mask it. JSON: files().

    `suffix` is the word added to the name of the masked copy.
    """
    path = Path(source_path(file_id, name))
    _files[_safe_id(file_id)] = {"name": path.name, "suffix": suffix, "rev": 0}
    _mask_files()
    return files()


def remove_file(file_id: str) -> str:
    """Forget a file and what was made of it; its tokens keep their values. JSON: files()."""
    key = _safe_id(file_id)
    _files.pop(key, None)
    for kind in ("in", "out"):
        shutil.rmtree(_work / kind / key, ignore_errors=True)
    return files()


def clear() -> str:
    """Start a new session: no text, files, words to hide or tokens. JSON: files()."""
    global _masked
    for key in list(_files):
        remove_file(key)
    _masked = ""
    _mapping.clear()
    _resting.clear()
    _typed.clear()
    return set_terms("[]")


def set_terms(terms_json: str) -> str:
    """Replace the visitor's own words to hide and mask again what holds them. JSON: files().

    Words over MAX_TERMS are not taken; "dropped" says how many.
    """
    global _terms, _anonymizer
    wanted: list[str] = []
    for term in json.loads(terms_json):
        term = " ".join(str(term).split())[:MAX_TERM_CHARS]
        # A token is no word of the text, and one character would mask half of it.
        if len(term) < 2 or _TOKEN_NAME.search(term) or term in wanted:
            continue
        wanted.append(term)
    before, _terms = _terms, wanted[:MAX_TERMS]
    _anonymizer = Anonymizer([*_RULES, DenylistGuard(_terms)])
    gone = [term for term in before if term not in _terms]
    changed = gone + [term for term in _terms if term not in before]
    if gone:
        # What the rules find without the word comes back with the same token.
        finder = Anonymizer([DenylistGuard(gone)])
        _resting.update(token for token, value in _mapping.items() if _finds(finder, value))
    if changed:
        finder = Anonymizer([DenylistGuard(changed)])
        for record in _files.values():
            if _finds(finder, f"{record['name']}\n{record.get('text', '')}"):
                record["known"] = None
        _mask_files()
    return json.dumps(
        {"terms": _terms, "files": _listed(), "dropped": len(wanted) - len(_terms)},
        ensure_ascii=False,
    )


def masked_path(file_id: str) -> str:
    """The masked copy of a file, for the page to read and offer as a download; "" when none."""
    record = _files.get(_safe_id(file_id), {})
    return str(record.get("path") or "")


def _safe_id(file_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(file_id)) or "x"


def _token_name(token: str) -> str:
    """<OSOBA_1> for <OSOBA_1:nazwisko:celownik>."""
    return token.split(":")[0].rstrip(">") + ">"


def _rests(token: str) -> bool:
    """Whether a token is put to rest, or is the surname of a person whose token is."""
    return token in _resting or _token_name(token) in _resting


def _known() -> dict[str, str]:
    """The mapping to mask with. A resting token stands for itself, which only keeps its number."""
    return {
        token: token if _rests(token) else value
        for token, value in _mapping.items()
        if not _rests(token) or token == _token_name(token)
    }


def _finds(anonymizer: Anonymizer, text: str) -> bool:
    return bool(anonymizer.anonymize_sync(text).spans)


def _mask_known(run, typed: set[str] | None = None):
    """Mask with the session's mapping by `run(mapping)`, and take the new tokens into it.

    A value found again after its token was put to rest gets that token, not a new one. `typed`
    collects the tokens given for the first time, when they come from the text.
    """
    while True:
        known = _known()
        result = run(dict(known))
        new = {token: value for token, value in result.mapping.items() if token not in known}
        found = {_folded(value) for value in new.values()}
        back = {token for token in _resting if _folded(_mapping[token]) in found}
        if not back:
            break
        _resting.difference_update(back)
        if typed is None:
            _typed.difference_update(back)
    for token, value in new.items():
        if token not in _mapping:
            _mapping[token] = value
            if typed is not None:
                typed.add(token)
        elif token in _resting:
            _resting.discard(token)
    return result


def _folded(value: str) -> str:
    return " ".join(value.split()).casefold()


def _rest_typed_pieces() -> None:
    """Stop looking for the pieces a slowly typed value left: "Jan Kow" before "Jan Kowalski"."""
    used = {_token_name(match.group()) for match in _TOKEN.finditer(_masked)}
    values = [_folded(value) for token, value in _mapping.items() if value != token]
    for token in _typed - _resting:
        piece = _folded(_mapping[token])
        if _token_name(token) not in used and any(
            value != piece and value.startswith(piece) for value in values
        ):
            _resting.add(token)


def _in_use() -> dict[str, str]:
    """The part of the mapping whose tokens the masked text and files hold now."""
    written = {match.group() for match in _TOKEN.finditer(_masked)}
    for record in _files.values():
        written |= record.get("tokens", set())
    names = {_token_name(token) for token in written}
    return {t: value for t, value in _mapping.items() if t in written or t in names}


def _mask_files() -> None:
    """Mask every file that is new, or that something learned since it was masked concerns."""
    for _ in range(_PASSES):
        before = _known()
        for key, record in _files.items():
            if not record.get("error") and _is_stale(record):
                _mask_one(key, record)
        if _known() == before:
            return


def _is_stale(record: dict[str, object]) -> bool:
    masked_with = record.get("known")
    if masked_with is None:
        return True
    known = _known()
    if known == masked_with:
        return False
    if any(_rests(token) for token in record["tokens"] | record["name_tokens"]):
        return True
    added = {t: v for t, v in known.items() if v != t and masked_with.get(t) != v}
    # Without guards PolAnon looks for the known values alone, by the rules it masks them with.
    held = f"{_words(str(record['name']))}\n{record['text']}"
    if added and Anonymizer([]).anonymize_sync(held, added).spans:
        return True
    record["known"] = known
    return False


def _mask_one(key: str, record: dict[str, object]) -> None:
    """Mask one file and its name; its "rev" grows when what the visitor would download changed."""
    from polanon.docs import UnsupportedFileError, mask_file, masked_name

    source = Path(source_path(key, str(record["name"])))
    folder = _work / "out" / key
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    before = (record.get("masked"), record.get("out"))
    record.update(path="", out="", count=0, preview="", cut=False, error="", masked="")
    record.update(tokens=set(), name_tokens=set(), text="")
    try:
        ending = Path(masked_name(source)).suffix
        target = folder / f"plik{ending}"
        result = _mask_known(lambda known: mask_file(source, target, _anonymizer, known))
        stem, name_tokens = _masked_stem(source.stem)
    except UnsupportedFileError as exc:
        # The reason is one of polanon's own words and never quotes the file.
        record["error"] = exc.reason
        return
    except Exception:  # noqa: BLE001 - a parser's message can hold a piece of the document
        record["error"] = "failed"
        return
    text = result.anonymized
    tokens = {match.group() for match in _TOKEN.finditer(text)}
    record.update(
        path=str(target),
        out=f"{stem}-{record['suffix']}{ending}",
        count=len({_token_name(token) for token in tokens}),
        preview=text[:PREVIEW_CHARS],
        cut=len(text) > PREVIEW_CHARS,
        text=result.original,
        masked=text,
        tokens=tokens,
        name_tokens=name_tokens,
        known=_known(),
    )
    if (record["masked"], record["out"]) != before:
        record["rev"] += 1


def _words(name: str) -> str:
    """A file name as text: "Umowa_Jan_Kowalski" has no word the rules would read."""
    return re.sub(r"_+", " ", name)


def _masked_stem(stem: str) -> tuple[str, set[str]]:
    """A file's name masked with the session's mapping, without its ending, and its tokens."""

    def masked(text: str) -> str:
        return _mask_known(lambda known: _anonymizer.anonymize_sync(text, known)).anonymized

    text = masked(_words(stem))
    if "<OSOBA_" not in text:
        # Names in a file name are often written small or joined: "umowa-jan-kowalski".
        apart = re.sub(r"(?<=[^\W\d_])[-.]+(?=[^\W\d_])|(?<=[a-ząćęłńóśźż])(?=[A-ZĄĆĘŁŃÓŚŹŻ])", " ", text)
        tried = _anonymizer.anonymize_sync(_capitals(apart), _known())
        if "<OSOBA_" in tried.anonymized:
            text = masked(_capitals(apart))
    tokens = {match.group() for match in _TOKEN.finditer(text)}
    text = _TOKEN.sub(lambda match: _token_name(match.group())[1:-1], text)
    return _NOT_IN_A_NAME.sub(" ", text).strip(" .") or "plik", tokens


def _capitals(text: str) -> str:
    """The text with a capital at every word, and its tokens as they are."""
    return re.sub(r"<[^<>]*>|[^\W\d_]+", lambda m: m[0] if m[0][0] == "<" else m[0].capitalize(), text)


#: What the page is told about a file.
_SHOWN = ("name", "out", "count", "preview", "cut", "error", "rev")


def _listed() -> list[dict[str, object]]:
    return [{"id": key, **{k: record[k] for k in _SHOWN}} for key, record in _files.items()]


def files() -> str:
    """JSON: the visitor's words to hide, and each file's names, count, preview and revision."""
    return json.dumps({"terms": _terms, "files": _listed()}, ensure_ascii=False)


def _pdf_with_text(path: Path, text: str) -> None:
    """Write a minimal one-page PDF that draws `text`; no library that writes PDFs is needed."""
    import io

    body = io.BytesIO()
    offsets: dict[int, int] = {}
    content = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode("latin-1")

    def obj(number: int, payload: bytes) -> None:
        offsets[number] = body.tell()
        body.write(f"{number} 0 obj\n".encode() + payload + b"\nendobj\n")

    body.write(b"%PDF-1.4\n")
    obj(1, b"<< /Type /Catalog /Pages 2 0 R >>")
    obj(2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    obj(
        3,
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
    )
    obj(4, b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    obj(5, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    start = body.tell()
    body.write(b"xref\n0 6\n0000000000 65535 f \n")
    for number in range(1, 6):
        body.write(f"{offsets[number]:010d} 00000 n \n".encode())
    body.write(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + f"{start}\n%%EOF\n".encode())
    path.write_bytes(body.getvalue())


def _self_test_text() -> None:
    sample = (
        "Proszę o korektę faktury dla Jana Kowalskiego, PESEL 50810112354, "
        "konto PL61 1090 1014 0000 0712 1981 2874."
    )
    out = json.loads(mask(sample))
    # A name met in another case goes out with the case after the token's number, and the mapping
    # keeps the nominative under the token alone.
    expected = "Proszę o korektę faktury dla <OSOBA_1:dopełniacz>, PESEL <PESEL_1>, konto <IBAN_1>."
    assert out["masked"] == expected, out["masked"]
    assert out["mapping"]["<OSOBA_1>"] == "Jan Kowalski", out["mapping"]
    assert out["mapping"]["<IBAN_1>"] == "PL61 1090 1014 0000 0712 1981 2874", out["mapping"]

    answer = json.loads(restore("Przekażę to <OSOBA_1:celownik>. Zwrot na konto <IBAN_1>."))
    text = "".join(piece for piece, _ in answer)
    expected = "Przekażę to Janowi Kowalskiemu. Zwrot na konto PL61 1090 1014 0000 0712 1981 2874."
    assert text == expected, text
    assert [token for _, token in answer if token] == ["<OSOBA_1:celownik>", "<IBAN_1>"], answer

    back = json.loads(restore(out["masked"]))
    assert "".join(piece for piece, _ in back) == sample, back
    alone = json.loads(restore("Podpisano: <OSOBA_1>"))
    assert "".join(piece for piece, _ in alone) == "Podpisano: Jan Kowalski", alone


def _self_test_files() -> None:
    """Files of every kind the page takes, built here with invented data."""
    import zipfile

    from docx import Document
    from openpyxl import Workbook, load_workbook

    def put(file_id: str, name: str) -> Path:
        return Path(source_path(file_id, name))

    document = Document()
    paragraph = document.add_paragraph("Zleceniobiorca: ")
    paragraph.add_run("Jan Kowalski").bold = True
    paragraph.add_run(", PESEL 50810112354. Przelew dla Jana Kowalskiego.")
    document.save(str(put("a", "umowa.docx")))

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Klient", "E-mail", "Kwota"])
    sheet.append(["Jan Kowalski", "jan.kowalski@example.com", 1200.5])
    sheet["D2"] = "=C2*2"
    workbook.save(str(put("b", "klienci.xlsx")))

    _pdf_with_text(put("c", "pismo.pdf"), "Jan Kowalski, PESEL 50810112354")
    put("d", "lista.csv").write_text("klient,telefon\nJan Kowalski,600 100 200\n", encoding="utf-8")
    put("e", "dane.json").write_text('{"klient": "Jan Kowalski"}', encoding="utf-8")
    put("f", "notatka.txt").write_text("Dzwonił Brzęczyszczykiewicz z Zetki.", encoding="utf-8")
    put("g", "skan.jpg").write_bytes(b"\xff\xd8\xff\xe0 not a picture")
    put("h", "stary.doc").write_bytes(b"\xd0\xcf\x11\xe0")

    names = [
        "umowa.docx", "klienci.xlsx", "pismo.pdf", "lista.csv", "dane.json", "notatka.txt",
        "skan.jpg", "stary.doc",
    ]  # fmt: skip
    state: dict = {}
    for file_id, name in zip("abcdefgh", names, strict=True):
        state = json.loads(add_file(file_id, name))
    listed = {entry["name"]: entry for entry in state["files"]}

    secrets = ["Kowalski", "50810112354", "jan.kowalski@example.com", "600 100 200"]
    for name in ["umowa.docx", "klienci.xlsx", "pismo.pdf", "lista.csv", "dane.json"]:
        entry = listed[name]
        assert not entry["error"], (name, entry["error"])
        assert entry["count"] >= 1, (name, entry)
        path = masked_path(entry["id"])
        raw = Path(path).read_bytes()
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                raw = b"\n".join(archive.read(member) for member in archive.namelist())
        text = raw.decode("utf-8", errors="replace")
        assert not [s for s in secrets if s in text], (name, [s for s in secrets if s in text])
        # One person, one token, in every file of the case.
        assert "<OSOBA_1" in entry["preview"], (name, entry["preview"])
    assert listed["pismo.pdf"]["out"] == "pismo-zamaskowany.txt", listed["pismo.pdf"]
    assert listed["skan.jpg"]["error"] and listed["stary.doc"]["error"], listed

    masked = Document(masked_path(listed["umowa.docx"]["id"]))
    runs = masked.paragraphs[0].runs
    assert runs[1].bold and runs[1].text == "<OSOBA_1>", [(r.text, r.bold) for r in runs]
    cells = load_workbook(masked_path(listed["klienci.xlsx"]["id"])).active
    assert cells["C2"].value == 1200.5 and cells["D2"].value == "=C2*2", cells["D2"].value

    # The text typed on the page comes after the files and shares their tokens.
    out = json.loads(mask("Odpisz Janowi Kowalskiemu."))
    assert out["masked"] == "Odpisz <OSOBA_1:celownik>.", out["masked"]

    # A word the rules cannot know is hidden once the visitor names it, in files and text alike.
    assert "Brzęczyszczykiewicz" in listed["notatka.txt"]["preview"], listed["notatka.txt"]
    state = json.loads(set_terms(json.dumps(["Brzęczyszczykiewicz", "<OSOBA_1>", "x", "Zetki"])))
    assert state["terms"] == ["Brzęczyszczykiewicz", "Zetki"], state["terms"]
    note = next(entry for entry in state["files"] if entry["name"] == "notatka.txt")
    assert "Brzęczyszczykiewicz" not in note["preview"] and "Zetki" not in note["preview"], note
    out = json.loads(mask("Brzęczyszczykiewicz prosi o kontakt."))
    assert "Brzęczyszczykiewicz" not in out["masked"], out["masked"]
    back = json.loads(restore(out["masked"]))
    assert "".join(piece for piece, _ in back) == "Brzęczyszczykiewicz prosi o kontakt.", back

    # A token keeps its value whatever is added or removed, and a cleared session starts again.
    for entry in list(state["files"]):
        state = json.loads(remove_file(entry["id"]))
    assert state["files"] == [], state
    assert json.loads(mask("Anna Nowak, Jan Kowalski"))["masked"].endswith(", <OSOBA_1>")
    state = json.loads(clear())
    assert state["terms"] == [] and state["files"] == [], state
    assert json.loads(mask("Jan Kowalski"))["mapping"] == {"<OSOBA_1>": "Jan Kowalski"}


def _self_test() -> None:
    import tempfile

    global _work
    _self_test_text()
    with tempfile.TemporaryDirectory() as folder:
        _work = Path(folder)
        _self_test_files()
    print("tool glue ok with polanon", version())


if __name__ == "__main__" and "--self-test" in sys.argv:
    _self_test()
