"""The site served from this checkout, and invented files to feed the PolAnon tool."""

import functools
import http.server
import json
import sys
import threading
from pathlib import Path

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demo"))

#: Invented values the sample files hold; none of them may survive masking.
SECRETS = ["Kowalski", "50810112354", "jan.kowalski@example.com", "600 100 200", "1090 1014"]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture(scope="session")
def site() -> str:
    """The address of the site, served from the checkout as GitHub Pages serves it."""
    handler = functools.partial(_Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture(scope="session")
def samples(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder of invented documents, one of each kind the tool takes, and some it refuses."""
    from docx import Document
    from glue import _pdf_with_text
    from openpyxl import Workbook

    folder = tmp_path_factory.mktemp("pliki")
    document = Document()
    document.add_heading("Umowa zlecenia", 1)
    paragraph = document.add_paragraph("Zleceniobiorca: ")
    paragraph.add_run("Jan Kowalski").bold = True
    paragraph.add_run(", PESEL 50810112354, zam. ul. Lipowa 5, 00-950 Warszawa.")
    document.add_paragraph("Przelew dla Jana Kowalskiego na konto PL61 1090 1014 0000 0712 1981 2874.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "E-mail"
    table.cell(0, 1).text = "jan.kowalski@example.com"
    document.save(str(folder / "umowa.docx"))

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Klient", "E-mail", "Kwota"])
    sheet.append(["Jan Kowalski", "jan.kowalski@example.com", 1200.5])
    sheet["D2"] = "=C2*2"
    workbook.save(str(folder / "klienci.xlsx"))

    _pdf_with_text(folder / "pismo.pdf", "Jan Kowalski, PESEL 50810112354, jan.kowalski@example.com")
    (folder / "lista.csv").write_text("klient,telefon\nJan Kowalski,600 100 200\n", encoding="utf-8")
    (folder / "dane.json").write_text(
        json.dumps({"klient": "Jan Kowalski", "email": "jan.kowalski@example.com"}), encoding="utf-8"
    )
    (folder / "notatka.txt").write_text("Odpisz Janowi Kowalskiemu, tel. 600 100 200.", encoding="utf-8")

    (folder / "skan.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"\0" * 64)
    (folder / "stary.doc").write_bytes(b"\xd0\xcf\x11\xe0" + b"\0" * 64)
    (folder / "zepsuty.docx").write_bytes(b"PK\x03\x04 this is no archive")
    (folder / "wielki.txt").write_bytes(b"a" * (25 * 1024 * 1024 + 1))
    return folder


def open_tool(page, site: str, path: str = "/polanon/") -> None:
    """Open a page with the tool and wait until PolAnon runs in it and has masked the example.

    The waits read the page through locators: the page's own security rule forbids evaluating a
    string as a script, which is how a browser would otherwise be polled.
    """
    page.goto(site + path)
    page.wait_for_selector('#try-state[data-state="ready"]', timeout=120_000)
    expect(page.locator("#try-masked code.tok").first).to_be_visible(timeout=60_000)


def add_files(page, *paths: Path) -> None:
    """Add files through the tool's file field and wait until none of them is still being masked."""
    rows = page.locator("#try-file-list li")
    before = rows.count()
    page.set_input_files("#try-files", [str(path) for path in paths])
    expect(rows).to_have_count(before + len(paths))
    expect(page.locator('#try-file-list li[data-state="pending"]')).to_have_count(0, timeout=120_000)


def masked_text(page) -> str:
    return page.inner_text("#try-masked")
