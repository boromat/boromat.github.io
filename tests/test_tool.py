"""The PolAnon tool page in a real browser: text, files, hiding by hand, and that nothing leaves.

    pytest tests --browser chromium --browser firefox --browser webkit

All data is invented.
"""

import hashlib
import html
import json
import zipfile
from pathlib import Path

import pytest
from conftest import ROOT, SECRETS, add_files, masked_text, open_tool
from playwright.sync_api import Page, expect

PAGES = ["/polanon/", "/en/polanon/", "/demo/", "/en/demo/"]


def unpacked(path: Path) -> str:
    """Everything a downloaded file holds, as text: every member of an Office file, or the file."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            parts = [archive.read(n).decode("utf-8", "replace") for n in archive.namelist()]
        # XML writes "<OSOBA_1>" as "&lt;OSOBA_1&gt;".
        return html.unescape("\n".join(parts))
    return path.read_bytes().decode("utf-8", "replace")


def download(page: Page, name: str, folder: Path) -> Path:
    """Press Download on a file's row and save what the tool hands over."""
    row = page.locator("#try-file-list li", has_text=Path(name).stem)
    with page.expect_download() as caught:
        row.locator("button[data-download]").click()
    target = folder / caught.value.suggested_filename
    caught.value.save_as(target)
    return target


# ---------- Text ----------


def test_example_is_masked_and_restored(page: Page, site: str) -> None:
    open_tool(page, site)
    masked = masked_text(page)
    assert "<OSOBA_1:dopełniacz>" in masked and "<PESEL_1>" in masked and "<IBAN_1>" in masked
    assert "Kowalskiego" not in masked and "50810112354" not in masked
    expect(page.locator("#try-table tbody tr")).to_have_count(4)
    expect(page.locator("#try-restored")).to_contain_text("Jana Kowalskiego")
    expect(page.locator("#try-count")).to_have_text("Zamaskowano: 4")


def test_every_example_masks_something(page: Page, site: str) -> None:
    open_tool(page, site)
    chips = page.locator(".chips button")
    expect(chips).to_have_count(4)
    for index in range(4):
        chips.nth(index).click()
        expect(chips.nth(index)).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#try-table tbody tr").nth(2)).to_be_visible()
        assert "<" in masked_text(page)
        assert page.input_value("#try-answer").strip(), "an example comes with a mock answer"


def test_own_text_and_a_pasted_answer(page: Page, site: str) -> None:
    open_tool(page, site)
    page.fill("#try-input", "Odpisz Janowi Kowalskiemu, tel. 600 100 200.")
    expect(page.locator("#try-masked")).to_have_text("Odpisz <OSOBA_1:celownik>, tel. <TELEFON_1>.")
    # Own text has no mock answer: the field waits for the real one.
    expect(page.locator("#try-answer")).to_have_value("")
    page.fill("#try-answer", "Szanowny Panie <OSOBA_1:wołacz>, oddzwonię pod <TELEFON_1>.")
    expect(page.locator("#try-restored")).to_have_text(
        "Szanowny Panie Janie Kowalski, oddzwonię pod 600 100 200."
    )
    expect(page.locator("#try-restored mark")).to_have_count(2)


def test_clear_empties_the_tool(page: Page, site: str) -> None:
    open_tool(page, site)
    page.click("#try-clear")
    expect(page.locator("#try-masked")).to_have_text("")
    expect(page.locator("#try-table")).to_be_hidden()
    expect(page.locator("#try-copy")).to_be_disabled()


def test_text_typed_as_markup_stays_text(page: Page, site: str) -> None:
    open_tool(page, site)
    page.fill("#try-input", '<img src=x onerror="document.title=1"> <b>Jan Kowalski</b>')
    expect(page.locator("#try-masked")).to_contain_text("<img src=x")
    assert page.locator("#try-masked img, #try-masked b").count() == 0
    assert page.title() != "1"


def test_the_page_matches_the_library(page: Page, site: str) -> None:
    """The browser runs the same polanon as PyPI has: one text, one result."""
    polanon = pytest.importorskip("polanon")
    info = json.loads((ROOT / "assets/pyodide/polanon.json").read_text(encoding="utf-8"))
    if polanon.__version__ != info["version"]:
        pytest.skip(f"polanon {polanon.__version__} is installed, the page has {info['version']}")
    anonymizer = polanon.Anonymizer(polanon.default_guards(with_ner=False))
    open_tool(page, site)
    for text in json.loads((ROOT / "tests/data_texts.json").read_text(encoding="utf-8")):
        want = anonymizer.anonymize_sync(text).anonymized
        page.click("#try-clear")  # a new session numbers from one, as the library does here
        page.fill("#try-input", text)
        expect(page.locator("#try-masked")).to_have_text(want)


# ---------- Files ----------


@pytest.mark.parametrize(
    ("name", "saved_as"),
    [
        ("umowa.docx", "umowa-zamaskowany.docx"),
        ("klienci.xlsx", "klienci-zamaskowany.xlsx"),
        ("pismo.pdf", "pismo-zamaskowany.txt"),
        ("lista.csv", "lista-zamaskowany.csv"),
        ("dane.json", "dane-zamaskowany.json"),
        ("notatka.txt", "notatka-zamaskowany.txt"),
    ],
)
def test_a_file_is_masked_and_downloaded(
    page: Page, site: str, samples: Path, tmp_path: Path, name: str, saved_as: str
) -> None:
    open_tool(page, site)
    add_files(page, samples / name)
    row = page.locator("#try-file-list li", has_text=saved_as)
    expect(row).to_have_attribute("data-state", "done")
    expect(row).to_contain_text("zamaskowano")
    saved = download(page, name, tmp_path)
    assert saved.name == saved_as
    text = unpacked(saved)
    assert "<OSOBA_1" in text
    assert not [secret for secret in SECRETS if secret in text]
    # The preview on the page shows the same masked text and none of the values either.
    preview = page.locator("#try-previews details").first
    preview.locator("summary").click()
    shown = preview.inner_text()
    assert "<OSOBA_1" in shown and not [secret for secret in SECRETS if secret in shown]


def test_word_keeps_its_formatting_and_excel_its_formulas(
    page: Page, site: str, samples: Path, tmp_path: Path
) -> None:
    from docx import Document
    from openpyxl import load_workbook

    open_tool(page, site)
    add_files(page, samples / "umowa.docx", samples / "klienci.xlsx")
    document = Document(str(download(page, "umowa.docx", tmp_path)))
    assert document.paragraphs[0].style.name == "Heading 1"
    runs = document.paragraphs[1].runs
    assert runs[1].text == "<OSOBA_1>" and runs[1].bold
    assert document.tables[0].cell(0, 1).text == "<EMAIL_1>"
    sheet = load_workbook(str(download(page, "klienci.xlsx", tmp_path))).active
    assert sheet["A2"].value == "<OSOBA_1>" and sheet["C2"].value == 1200.5
    assert sheet["D2"].value == "=C2*2"


def test_one_person_has_one_label_in_text_and_files(page: Page, site: str, samples: Path) -> None:
    open_tool(page, site)
    add_files(page, samples / "umowa.docx", samples / "lista.csv")
    page.fill("#try-input", "Zadzwoń do Jana Kowalskiego pod 600 100 200.")
    expect(page.locator("#try-masked")).to_have_text(
        "Zadzwoń do <OSOBA_1:dopełniacz> pod <TELEFON_1>."
    )
    people = page.locator("#try-table tbody tr", has_text="Jan Kowalski")
    expect(people).to_have_count(1)
    # Removing the files leaves the text masked, with the same labels.
    page.locator("#try-file-list button[data-remove]").first.click()
    page.locator("#try-file-list button[data-remove]").first.click()
    expect(page.locator("#try-file-list")).to_be_hidden()
    expect(page.locator("#try-masked")).to_have_text(
        "Zadzwoń do <OSOBA_1:dopełniacz> pod <TELEFON_1>."
    )
    expect(page.locator("#try-table tbody tr")).to_have_count(2)


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("skan.jpg", "To skan albo zdjęcie"),
        ("stary.doc", "Tego rodzaju pliku narzędzie nie czyta"),
        ("zepsuty.docx", "uszkodzony albo chroniony hasłem"),
        ("wielki.txt", "więcej niż 25 MB"),
    ],
)
def test_a_file_the_tool_cannot_read_says_why(
    page: Page, site: str, samples: Path, name: str, message: str
) -> None:
    open_tool(page, site)
    add_files(page, samples / name)
    row = page.locator("#try-file-list li", has_text=name)
    expect(row).to_have_attribute("data-state", "error")
    expect(row).to_contain_text(message)
    expect(row.locator("button[data-download]")).to_have_count(0)
    # The text beside it is still masked, and can be taken.
    expect(page.locator("#try-copy")).to_be_enabled()
    expect(page.locator("#try-count")).to_have_text("Zamaskowano: 4")
    assert "<OSOBA_1" in masked_text(page)


def test_at_most_ten_files(page: Page, site: str, samples: Path, tmp_path: Path) -> None:
    open_tool(page, site)
    many = []
    for number in range(11):
        path = tmp_path / f"notatka-{number}.txt"
        path.write_text(f"Notatka {number} dla Jana Kowalskiego.", encoding="utf-8")
        many.append(path)
    page.set_input_files("#try-files", [str(path) for path in many])
    expect(page.locator("#try-file-list li")).to_have_count(10)
    expect(page.locator("#try-file-note")).to_contain_text("Najwyżej 10 plików")


# ---------- One session ----------


def test_the_answer_goes_to_the_right_person_after_a_file(
    page: Page, site: str, tmp_path: Path
) -> None:
    note = tmp_path / "notatka.txt"
    note.write_text("Klientka Anna Nowak czeka.", encoding="utf-8")
    open_tool(page, site)
    page.fill("#try-input", "Klient Jan Kowalski prosi o zwrot.")
    expect(page.locator("#try-masked")).to_have_text("Klient <OSOBA_1> prosi o zwrot.")
    add_files(page, note)
    page.fill("#try-answer", "Zwrot dla <OSOBA_1> zatwierdzony.")
    expect(page.locator("#try-restored")).to_have_text("Zwrot dla Jan Kowalski zatwierdzony.")


def test_nothing_stale_can_be_taken_while_masking(page: Page, site: str, tmp_path: Path) -> None:
    note = tmp_path / "duza.txt"
    note.write_text("Klientka Anna Nowak czeka na Zetkę. " * 4000, encoding="utf-8")
    open_tool(page, site)
    add_files(page, note)
    expect(page.locator("#try-copy")).to_be_enabled()
    states = """() => [
        document.querySelector('#try-copy').disabled,
        document.querySelector('#try-copy-restored').disabled,
        document.querySelector('#try-answer').readOnly,
        document.querySelector('button[data-download]') === null
            || document.querySelector('button[data-download]').disabled,
        document.querySelector('#tool').getAttribute('aria-busy') === 'true',
    ]"""
    # Read in the same task as the change, so no result can have come in between.
    typed = page.evaluate(
        """() => {
            const field = document.querySelector('#try-input');
            field.value = 'Pisze Piotr Wiśniewski.';
            field.dispatchEvent(new Event('input', { bubbles: true }));
            return (%s)();
        }"""
        % states
    )
    assert typed == [True] * 5
    expect(page.locator("#try-copy")).to_be_enabled(timeout=60_000)
    expect(page.locator("#try-masked")).to_have_text("Pisze <OSOBA_3>.")
    page.fill("#try-term", "Zetkę")
    hidden = page.evaluate(
        "() => { document.querySelector('#try-hide').click(); return (%s)(); }" % states
    )
    assert hidden == [True] * 5
    expect(page.locator("#try-copy")).to_be_enabled(timeout=60_000)
    assert "Zetkę" not in unpacked(download(page, "duza", tmp_path))


def test_a_file_that_changed_after_its_download_says_so(
    page: Page, site: str, tmp_path: Path
) -> None:
    note = tmp_path / "notatka.txt"
    note.write_text("Dzwonił Brzoza w sprawie umowy.", encoding="utf-8")
    open_tool(page, site)
    add_files(page, note)
    row = page.locator("#try-file-list li")
    assert "Brzoza" in unpacked(download(page, "notatka", tmp_path))
    expect(row).not_to_contain_text("pobierz go jeszcze raz")
    page.fill("#try-input", "Odpisz: pan Ewa Brzoza.")
    expect(row).to_contain_text("pobierz go jeszcze raz")
    assert "Brzoza" not in unpacked(download(page, "notatka", tmp_path))
    expect(row).not_to_contain_text("pobierz go jeszcze raz")


def test_a_file_name_is_masked_in_the_list_and_the_download(
    page: Page, site: str, tmp_path: Path
) -> None:
    note = tmp_path / "Umowa Jan Kowalski 50810112354.txt"
    note.write_text("Zleceniobiorca: Jan Kowalski.", encoding="utf-8")
    open_tool(page, site)
    add_files(page, note)
    row = page.locator("#try-file-list li")
    expect(row).to_contain_text("Umowa OSOBA_1 PESEL_1-zamaskowany.txt")
    assert "Kowalski" not in page.inner_html("#try-file-list")
    saved = download(page, "Umowa", tmp_path)
    # WebKit on Linux writes the spaces of a suggested name as "_".
    assert saved.name.replace(" ", "_") == "Umowa_OSOBA_1_PESEL_1-zamaskowany.txt"


def test_a_dollar_sign_in_a_name_stays_text(page: Page, site: str, tmp_path: Path) -> None:
    note = tmp_path / "cena $& netto.txt"
    note.write_text("Jan Kowalski", encoding="utf-8")
    open_tool(page, site)
    add_files(page, note)
    expect(page.locator("#try-previews summary")).to_contain_text("cena $& netto")
    label = page.locator("#try-file-list button[data-download]").get_attribute("aria-label")
    assert label == "Pobierz zamaskowany plik cena $& netto-zamaskowany.txt"


def test_a_word_over_the_limit_is_not_dropped_silently(page: Page, site: str) -> None:
    open_tool(page, site)
    page.evaluate(
        """() => {
            for (let number = 0; number <= 200; number += 1) {
                document.querySelector('#try-term').value = 'wyraz' + number;
                document.querySelector('#try-hide').click();
            }
        }"""
    )
    expect(page.locator("#try-terms li")).to_have_count(200, timeout=60_000)
    expect(page.locator("#try-hide-note")).to_contain_text("200")


def test_clear_forgets_files_words_and_labels(page: Page, site: str, samples: Path) -> None:
    open_tool(page, site)
    add_files(page, samples / "notatka.txt")
    page.fill("#try-term", "Zetka")
    page.click("#try-hide")
    page.click("#try-clear")
    expect(page.locator("#try-file-list")).to_be_hidden()
    expect(page.locator("#try-terms")).to_be_hidden()
    expect(page.locator("#try-table")).to_be_hidden()
    page.fill("#try-input", "Pisze Anna Nowak.")
    expect(page.locator("#try-masked")).to_have_text("Pisze <OSOBA_1>.")


def test_clear_while_a_file_is_being_masked(page: Page, site: str, samples: Path) -> None:
    """The first file waits for the packages that read it; Clear pressed meanwhile still wins."""
    open_tool(page, site)
    page.fill("#try-term", "Zetka")
    page.click("#try-hide")
    page.set_input_files("#try-files", str(samples / "umowa.docx"))
    page.click("#try-clear")
    page.fill("#try-input", "Pisze Anna Nowak.")
    expect(page.locator("#try-copy")).to_be_enabled(timeout=60_000)
    expect(page.locator("#try-masked")).to_have_text("Pisze <OSOBA_1>.")
    expect(page.locator("#try-table tbody tr")).to_have_count(1)
    expect(page.locator("#try-file-list li")).to_have_count(0)
    expect(page.locator("#try-terms li")).to_have_count(0)


# ---------- Hiding by hand ----------


def test_a_word_named_by_hand_is_hidden_everywhere(page: Page, site: str, tmp_path: Path) -> None:
    note = tmp_path / "notatka.txt"
    note.write_text("Dzwonił Brzęczyszczykiewicz w sprawie umowy.", encoding="utf-8")
    open_tool(page, site)
    add_files(page, note)
    page.fill("#try-input", "Brzęczyszczykiewicz prosi o kontakt.")
    expect(page.locator("#try-masked")).to_contain_text("Brzęczyszczykiewicz")

    page.fill("#try-term", "Brzęczyszczykiewicz")
    page.click("#try-hide")
    expect(page.locator("#try-terms li")).to_have_count(1)
    expect(page.locator("#try-masked")).not_to_contain_text("Brzęczyszczykiewicz")
    expect(page.locator('#try-file-list li[data-state="done"]')).to_have_count(1)
    assert "Brzęczyszczykiewicz" not in unpacked(download(page, "notatka.txt", tmp_path))
    # The answer still gets the real word back.
    token = page.locator("#try-table tbody tr", has_text="Brzęczyszczykiewicz").locator("code").inner_text()
    page.fill("#try-answer", f"Oddzwonię do {token}.")
    expect(page.locator("#try-restored")).to_have_text("Oddzwonię do Brzęczyszczykiewicz.")

    page.locator("#try-terms button").click()
    expect(page.locator("#try-terms")).to_be_hidden()
    expect(page.locator("#try-masked")).to_contain_text("Brzęczyszczykiewicz")


def test_a_selection_in_the_result_fills_the_field(page: Page, site: str) -> None:
    open_tool(page, site)
    page.fill("#try-input", "Spotkanie w Szczebrzeszynie odwołane.")
    expect(page.locator("#try-masked")).to_contain_text("Szczebrzeszynie")
    page.evaluate(
        """() => {
            const node = document.querySelector('#try-masked').firstChild;
            const start = node.textContent.indexOf('Szczebrzeszynie');
            const range = document.createRange();
            range.setStart(node, start);
            range.setEnd(node, start + 'Szczebrzeszynie'.length);
            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
        }"""
    )
    expect(page.locator("#try-term")).to_have_value("Szczebrzeszynie")
    page.click("#try-hide")
    expect(page.locator("#try-masked")).not_to_contain_text("Szczebrzeszynie")


def test_a_label_or_one_letter_is_not_hidden(page: Page, site: str) -> None:
    open_tool(page, site)
    for term in ["a", "<OSOBA_1>"]:
        page.fill("#try-term", term)
        page.click("#try-hide")
    expect(page.locator("#try-terms li")).to_have_count(0)


# ---------- Nothing leaves ----------


def test_nothing_goes_anywhere_but_this_site(page: Page, site: str, samples: Path) -> None:
    requests, errors = [], []
    page.on("request", lambda request: requests.append(request))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_tool(page, site)
    add_files(page, samples / "umowa.docx", samples / "pismo.pdf")
    page.fill("#try-input", "Jan Kowalski, PESEL 50810112354, tel. 600 100 200.")
    expect(page.locator("#try-masked")).to_contain_text("<PESEL_1>")
    page.fill("#try-term", "Lipowa")
    page.click("#try-hide")
    expect(page.locator("#try-terms li")).to_have_count(1)

    assert requests, "the page loaded its own files"
    assert not [r.url for r in requests if not r.url.startswith(site + "/")]
    # Every request only fetches a file of the site: none carries a body or the typed values.
    assert not [r.url for r in requests if r.method != "GET" or r.post_data]
    assert not [r.url for r in requests if "Kowalski" in r.url or "50810112354" in r.url]
    assert not errors, errors
    expect(page.locator("#try-private")).to_have_attribute("data-foreign", "0")


def test_nothing_is_kept_in_the_browser(page: Page, site: str, samples: Path) -> None:
    open_tool(page, site)
    add_files(page, samples / "notatka.txt")
    page.fill("#try-input", "Jan Kowalski, PESEL 50810112354.")
    expect(page.locator("#try-masked")).to_contain_text("<PESEL_1>")
    kept = page.evaluate(
        """async () => ({
            cookies: document.cookie,
            local: localStorage.length,
            session: sessionStorage.length,
            databases: indexedDB.databases ? (await indexedDB.databases()).length : 0,
        })"""
    )
    assert kept == {"cookies": "", "local": 0, "session": 0, "databases": 0}
    assert not page.context.cookies()
    # A reload forgets the case: the example is back and the files are gone.
    page.reload()
    page.wait_for_selector('#try-state[data-state="ready"]', timeout=120_000)
    expect(page.locator("#try-file-list")).to_be_hidden()
    expect(page.locator("#try-table tbody tr", has_text="Jan Kowalski")).to_have_count(1)


def test_it_works_with_the_network_off(page: Page, site: str) -> None:
    open_tool(page, site)
    page.click("#try-clear")
    page.context.set_offline(True)
    page.fill("#try-input", "Anna Nowak, tel. 600 700 800.")
    expect(page.locator("#try-masked")).to_have_text("<OSOBA_1>, tel. <TELEFON_1>.")
    page.fill("#try-answer", "Oddzwonię do <OSOBA_1:dopełniacz>.")
    expect(page.locator("#try-restored")).to_have_text("Oddzwonię do Anny Nowak.")


def test_it_starts_again_with_the_network_off(
    page: Page, site: str, samples: Path, browser_name: str
) -> None:
    """Once visited, the tool opens and masks files without a network: the phone's home screen."""
    if browser_name != "chromium":
        pytest.skip("Playwright serves a page from a service worker's cache only in Chromium")
    open_tool(page, site)
    add_files(page, samples / "umowa.docx")
    for _ in range(60):
        if page.evaluate("navigator.serviceWorker.controller !== null"):
            break
        page.wait_for_timeout(500)
    # A second visit goes through the service worker, which keeps what it serves.
    page.reload()
    page.wait_for_selector('#try-state[data-state="ready"]', timeout=120_000)
    add_files(page, samples / "umowa.docx")
    page.wait_for_timeout(1500)

    page.context.set_offline(True)
    page.reload()
    page.wait_for_selector('#try-state[data-state="ready"]', timeout=120_000)
    add_files(page, samples / "umowa.docx")
    expect(page.locator('#try-file-list li[data-state="done"]')).to_have_count(1)
    assert "<OSOBA_1" in masked_text(page)


# ---------- The pages ----------


@pytest.mark.parametrize("path", PAGES)
def test_every_page_with_the_tool_works(page: Page, site: str, path: str) -> None:
    errors = []
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    open_tool(page, site, path)
    english = path.startswith("/en/")
    expect(page.locator("#try-state")).to_contain_text("is running" if english else "działa")
    expect(page.locator("#try-hide")).to_have_text("Hide this too" if english else "Ukryj też to")
    canonical = page.locator('link[rel="canonical"]').get_attribute("href")
    assert canonical == "https://boromat.pl" + ("/en/polanon/" if english else "/polanon/")
    assert not errors, errors


@pytest.mark.parametrize("path", ["/polanon/", "/en/polanon/"])
def test_the_page_says_what_it_is(page: Page, site: str, path: str) -> None:
    page.goto(site + path)
    blocks = page.locator('script[type="application/ld+json"]').all_inner_texts()
    graph = [node for block in blocks for node in json.loads(block)["@graph"]]
    app = next(node for node in graph if node["@type"] == "WebApplication")
    assert app["applicationCategory"] == "UtilitiesApplication" and app["offers"]["price"] == "0"
    faq = next(node for node in graph if node["@type"] == "FAQPage")
    shown = [" ".join(text.split()) for text in page.locator(".faq summary").all_inner_texts()]
    assert [" ".join(q["name"].split()) for q in faq["mainEntity"]] == shown
    assert page.locator('a[href^="mailto:"]').count() == 1
    assert "DeveloperApplication" not in page.content()
    assert page.locator('link[rel="manifest"]').get_attribute("href") == "app.webmanifest"


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_it_fits_a_phone(page: Page, site: str, samples: Path, scheme: str) -> None:
    page.set_viewport_size({"width": 375, "height": 812})
    page.emulate_media(color_scheme=scheme)
    open_tool(page, site)
    add_files(page, samples / "umowa.docx")
    page.fill("#try-term", "Lipowa")
    page.click("#try-hide")
    expect(page.locator("#try-terms li")).to_have_count(1)
    wide = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert wide <= 0, f"the page scrolls sideways by {wide}px"
    for selector in ["#try-input", "#try-drop", "#try-masked", "#try-hide", "#try-answer"]:
        box = page.locator(selector).bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= 375, selector


# ---------- The files the page serves ----------


def test_the_wheels_are_the_ones_listed() -> None:
    folder = ROOT / "assets/pyodide"
    listed = json.loads((folder / "docs.json").read_text(encoding="utf-8"))["wheels"]
    listed.append(json.loads((folder / "polanon.json").read_text(encoding="utf-8")) | {"file": None})
    for entry in listed:
        name = entry["file"] or entry["wheel"]
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == entry["sha256"], name
    assert sorted(path.name for path in folder.glob("*.whl")) == sorted(
        entry["file"] or entry["wheel"] for entry in listed
    )


def test_the_pages_load_nothing_from_elsewhere() -> None:
    for path in PAGES:
        text = (ROOT / path.strip("/") / "index.html").read_text(encoding="utf-8")
        assert "default-src 'self'" in text and "connect-src 'self'" in text, path
        for attribute in ('src="http', "src='http", 'href="http://'):
            assert attribute not in text, (path, attribute)
