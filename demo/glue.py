"""Glue between the PolAnon tool page and the polanon package.

demo/worker.js runs this file in Pyodide, inside the visitor's browser. The update workflow runs the
same file with CPython before it accepts a new polanon release:

    python demo/glue.py --self-test

so a release that changes what the tool relies on fails there instead of breaking the published page.

One visit is one case: the files a visitor adds are masked first, in the order they were added, and
the text typed on the page is masked after them with their mapping. A person therefore has one token
in every file and in the text, and typing does not mask the files again. Nothing is kept anywhere but
in this module's memory and in Pyodide's in-memory file system.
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

#: Characters of a masked file shown on the page; the file itself is whole.
PREVIEW_CHARS = 4000
#: Words a visitor may add to hide, and the longest of them.
MAX_TERMS = 200
MAX_TERM_CHARS = 200

# Rules only: spaCy and its language model are too large to load in a browser. The last guard of
# default_guards is its denylist; the visitor's own words replace it, and the rules are built once.
_RULES = default_guards(with_ner=False)[:-1]

_work = Path("/work")
_terms: list[str] = []
_anonymizer = Anonymizer([*_RULES, DenylistGuard([])])
# id -> the file's record; a dict keeps the order the files were added in.
_files: dict[str, dict[str, object]] = {}
_files_mapping: dict[str, str] = {}
_mapping: dict[str, str] = {}


def version() -> str:
    return str(getattr(polanon, "__version__", ""))


def mask(text: str) -> str:
    """Mask `text` after the files and keep the mapping for restore(). JSON: masked and mapping."""
    global _mapping
    result = _anonymizer.anonymize_sync(text, _files_mapping)
    _mapping = dict(result.mapping)
    return json.dumps({"masked": result.anonymized, "mapping": _mapping}, ensure_ascii=False)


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


def add_file(file_id: str, name: str) -> str:
    """Take a file written at source_path() into the case and mask the files. JSON: files()."""
    _files[_safe_id(file_id)] = {"name": Path(source_path(file_id, name)).name}
    return _mask_files()


def remove_file(file_id: str) -> str:
    """Forget a file and what was made of it, and mask the rest again. JSON: files()."""
    key = _safe_id(file_id)
    _files.pop(key, None)
    for kind in ("in", "out"):
        shutil.rmtree(_work / kind / key, ignore_errors=True)
    return _mask_files()


def set_terms(terms_json: str) -> str:
    """Replace the visitor's own words to hide and mask the files again. JSON: files()."""
    global _terms, _anonymizer
    wanted: list[str] = []
    for term in json.loads(terms_json):
        term = " ".join(str(term).split())[:MAX_TERM_CHARS]
        # A token is no word of the text, and one character would mask half of it.
        if len(term) < 2 or _TOKEN_NAME.search(term) or term in wanted:
            continue
        wanted.append(term)
    _terms = wanted[:MAX_TERMS]
    _anonymizer = Anonymizer([*_RULES, DenylistGuard(_terms)])
    return _mask_files()


def masked_path(file_id: str) -> str:
    """The masked copy of a file, for the page to read and offer as a download; "" when none."""
    record = _files.get(_safe_id(file_id), {})
    return str(record.get("path") or "")


def _safe_id(file_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(file_id)) or "x"


def _mask_files() -> str:
    """Mask every file of the case with one mapping, in order. JSON: terms and the files' state."""
    global _files_mapping
    from polanon.docs import UnsupportedFileError, mask_file, masked_name

    mapping: dict[str, str] = {}
    for key, record in _files.items():
        source = Path(source_path(key, str(record["name"])))
        folder = _work / "out" / key
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)
        record.update(path="", out="", count=0, preview="", cut=False, error="")
        try:
            target = folder / masked_name(source)
            result = mask_file(source, target, _anonymizer, mapping)
        except UnsupportedFileError as exc:
            # The reason is one of polanon's own words and never quotes the file.
            record["error"] = exc.reason
        except Exception:  # noqa: BLE001 - a parser's message can hold a piece of the document
            record["error"] = "failed"
        else:
            mapping = dict(result.mapping)
            text = result.anonymized
            record.update(
                path=str(target),
                out=target.name,
                count=len({m.group() for m in _TOKEN_NAME.finditer(text)}),
                preview=text[:PREVIEW_CHARS],
                cut=len(text) > PREVIEW_CHARS,
            )
    _files_mapping = mapping
    return files()


def files() -> str:
    """JSON: the visitor's words to hide, and each file's name, masked name, count and preview."""
    listed = [
        {"id": key, **{k: v for k, v in record.items() if k != "path"}}
        for key, record in _files.items()
    ]
    return json.dumps({"terms": _terms, "files": listed}, ensure_ascii=False)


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
    assert listed["pismo.pdf"]["out"] == "pismo.txt", listed["pismo.pdf"]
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

    state = json.loads(set_terms("[]"))
    for entry in list(state["files"]):
        state = json.loads(remove_file(entry["id"]))
    assert state == {"terms": [], "files": []}, state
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
