"""The session kept by demo/glue.py, in plain Python: labels that never change their value.

All data is invented.
"""

import importlib
import json
import random
import re
from pathlib import Path
from types import ModuleType

import pytest

LABEL = re.compile(r"<[A-Z_]+_\d+(?::[a-ząćęłńóśźż]+){0,2}>")


class Session:
    """The calls demo/worker.js makes, and what they showed."""

    def __init__(self, glue: ModuleType) -> None:
        self.glue = glue
        self.text = ""
        self.state: dict = {"files": [], "terms": []}

    def mask(self, text: str) -> str:
        self.text = text
        out = json.loads(self.glue.mask(text))
        if "files" in out:
            self.state["files"] = out["files"]
        return out["masked"]

    def add(self, file_id: str, name: str, text: str) -> None:
        Path(self.glue.source_path(file_id, name)).write_text(text, encoding="utf-8")
        self.state = json.loads(self.glue.add_file(file_id, name))

    def remove(self, file_id: str) -> None:
        self.state = json.loads(self.glue.remove_file(file_id))

    def terms(self, *terms: str) -> None:
        self.state = json.loads(self.glue.set_terms(json.dumps(terms)))

    def file(self, file_id: str) -> dict:
        return next(entry for entry in self.state["files"] if entry["id"] == file_id)

    def restore(self, text: str) -> str:
        return "".join(piece for piece, _ in json.loads(self.glue.restore(text)))


@pytest.fixture
def session(tmp_path: Path) -> Session:
    import glue

    glue = importlib.reload(glue)
    glue._work = tmp_path
    return Session(glue)


def test_a_later_file_does_not_take_a_label_of_the_text(session: Session) -> None:
    assert session.mask("Klient Jan Kowalski prosi o zwrot.") == "Klient <OSOBA_1> prosi o zwrot."
    session.add("a", "notatka.txt", "Klientka Anna Nowak czeka.")
    session.mask(session.text)
    assert session.restore("Zwrot dla <OSOBA_1> zatwierdzony.") == "Zwrot dla Jan Kowalski zatwierdzony."
    assert session.file("a")["preview"] == "Klientka <OSOBA_2> czeka."


def test_a_name_typed_earlier_in_the_text_gets_a_new_label(session: Session) -> None:
    session.mask("Klient Jan Kowalski prosi o zwrot.")
    masked = session.mask("Pisze Anna Nowak. Klient Jan Kowalski prosi o zwrot.")
    assert masked == "Pisze <OSOBA_2>. Klient <OSOBA_1> prosi o zwrot."


def test_removing_does_not_renumber(session: Session) -> None:
    session.add("a", "a.txt", "Klientka Anna Nowak czeka.")
    session.add("b", "b.txt", "Klient Jan Kowalski czeka.")
    session.remove("a")
    assert session.file("b")["preview"] == "Klient <OSOBA_2> czeka."
    assert session.mask("Piotr Wiśniewski i Jan Kowalski") == "<OSOBA_3> i <OSOBA_2>"
    assert session.restore("<OSOBA_1>") == "Anna Nowak"


def test_clear_starts_again(session: Session) -> None:
    session.add("a", "a.txt", "Klientka Anna Nowak czeka.")
    session.terms("czeka")
    session.mask("Jan Kowalski")
    assert json.loads(session.glue.clear())["files"] == []
    assert session.mask("Piotr Wiśniewski czeka.") == "<OSOBA_1> czeka."
    assert session.restore("<OSOBA_2>") == "<OSOBA_2>"


def test_every_label_shown_keeps_its_value(session: Session) -> None:
    """Random edits, files and hidden words: whatever was shown restores to what it stood for."""
    people = [
        "Jan Kowalski", "Jana Kowalskiego", "Janowi Kowalskiemu", "Anna Nowak", "Anny Nowak",
        "Piotr Wiśniewski", "Piotrem Wiśniewskim", "pan Ewa Brzoza", "Brzoza", "Kowalski", "JAN KOWALSKI",
        "Jan Nowak", "Nowak", "Tomasz Wróbel", "Wróbla",
    ]  # fmt: skip
    others = [
        "PESEL 50810112354", "tel. 600 100 200", "tel. 600-100-200", "jan.kowalski@example.com",
        "ul. Lipowa 5, 00-950 Warszawa", "Zetka", "Orzeł", "<OSOBA_3>", "umowa", "Przykład Handel Sp. z o.o.",
    ]  # fmt: skip
    pool = people + others
    for seed in range(12):
        chance = random.Random(seed)
        getattr(session.glue, "clear", lambda: None)()
        shown: dict[str, str] = {}
        held: list[str] = []
        terms: list[str] = []
        text = ""

        def sentence(chance: random.Random = chance) -> str:
            return ". ".join(f"Sprawa: {value}" for value in chance.sample(pool, chance.randint(1, 4))) + "."

        for step in range(25):
            action = chance.choice(["type", "type", "cut", "replace", "add", "remove", "hide", "unhide"])
            if action == "type":
                text = f"{sentence()} {text}" if chance.random() < 0.5 else f"{text} {sentence()}"
            elif action == "cut":
                text = text[: chance.randint(0, len(text))]
            elif action == "replace":
                text = sentence()
            elif action == "add" and len(held) < 4:
                held.append(f"f{step}")
                session.add(held[-1], f"{chance.choice(pool).replace('<', '').replace('>', '')} {step}.txt", sentence())
            elif action == "remove" and held:
                session.remove(held.pop(chance.randrange(len(held))))
            elif action == "hide":
                terms.append(chance.choice(["Zetka", "Orzeł", "umowa", "Sprawa", "Brzoza"]))
                session.terms(*terms)
            elif action == "unhide" and terms:
                terms.pop()
                session.terms(*terms)
            masked = session.mask(text)
            visible = [masked, *(entry["preview"] for entry in session.state["files"])]
            for label in {match for piece in visible for match in LABEL.findall(piece)}:
                shown.setdefault(label, session.restore(label))
            for label, value in shown.items():
                assert session.restore(label) == value, (seed, step, action, label)


def test_a_value_known_from_the_text_is_masked_in_an_earlier_file(session: Session) -> None:
    session.add("a", "notatka.txt", "Dzwonił Brzoza w sprawie umowy.")
    assert "Brzoza" in session.file("a")["preview"]
    revision = session.file("a").get("rev")
    session.mask("Odpisz: pan Ewa Brzoza.")
    assert "Brzoza" not in session.file("a")["preview"]
    assert session.file("a")["rev"] != revision


def test_a_value_known_from_a_later_file_is_masked_in_an_earlier_one(session: Session) -> None:
    session.add("a", "notatka.txt", "Dzwonił Brzoza w sprawie umowy.")
    session.add("b", "umowa.txt", "Zleceniobiorca: pan Ewa Brzoza.")
    assert "Brzoza" not in session.file("a")["preview"]
    assert "Brzoza" not in Path(session.glue.masked_path("a")).read_text(encoding="utf-8")
    assert "Brzoza" not in session.mask("Brzoza dzwonił.")


def test_a_file_nothing_new_concerns_keeps_its_revision(session: Session) -> None:
    session.add("a", "notatka.txt", "Klientka Anna Nowak czeka.")
    revision = session.file("a")["rev"]
    session.mask("Piotr Wiśniewski, tel. 600 100 200")
    assert session.file("a")["rev"] == revision


def test_pieces_of_a_value_typed_slowly_hide_nothing_later(session: Session) -> None:
    text = "Klient Jan Kowalski, Warszawa, ul. Lipowa 5, 00-950 Warszawa."
    for end in range(1, len(text) + 1):
        session.mask(text[:end])
    session.add("a", "notatka.txt", "Wa to skrót. Kowal kuje.")
    assert session.file("a")["preview"] == "Wa to skrót. Kowal kuje."


def test_a_word_no_longer_hidden_is_readable_and_its_old_label_still_restores(session: Session) -> None:
    session.add("a", "notatka.txt", "Projekt Zetka rusza.")
    session.terms("Zetka")
    label = LABEL.search(session.mask("Zetka rusza."))[0]
    assert "Zetka" not in session.file("a")["preview"]
    session.terms()
    assert session.mask("Zetka rusza.") == "Zetka rusza."
    assert session.file("a")["preview"] == "Projekt Zetka rusza."
    assert session.restore(label) == "Zetka"
    session.terms("Zetka")
    assert session.mask("Zetka rusza.") == f"{label} rusza."


@pytest.mark.parametrize(
    "name",
    [
        "Umowa Jan Kowalski 50810112354.txt",
        "Umowa_Jan_Kowalski_50810112354.txt",
        "umowa-jan-kowalski.txt",
        "Kowalski.txt",
        "jan.kowalski@example.com.txt",
    ],
)
def test_the_file_name_is_masked(session: Session, name: str) -> None:
    session.add("a", name, "Zleceniobiorca: Jan Kowalski, PESEL 50810112354, jan.kowalski@example.com.")
    out = session.file("a")["out"]
    assert "kowalski" not in out.lower() and "50810112354" not in out, out
    assert out.endswith(".txt") and "OSOBA_1" in out or "EMAIL_1" in out, out
    assert not re.search(r'[<>:"/\\|?*]', out), out


def test_a_plain_file_name_is_still_told_from_the_original(session: Session) -> None:
    session.add("a", "umowa.txt", "Jan Kowalski")
    assert session.file("a")["out"] == "umowa-zamaskowany.txt"


def test_words_over_the_limit_are_reported(session: Session) -> None:
    session.terms(*(f"słowo{number}" for number in range(session.glue.MAX_TERMS + 1)))
    assert len(session.state["terms"]) == session.glue.MAX_TERMS
    assert session.state["dropped"] == 1
