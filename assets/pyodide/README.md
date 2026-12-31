# Pliki narzędzia PolAnon

Te pliki pozwalają uruchomić PolAnon w przeglądarce odwiedzającego, na stronach `polanon/`, `en/polanon/`, `demo/` i `en/demo/`.
Wszystko jest serwowane z tej strony; nic nie jest pobierane z innych serwerów.

| Plik | Skąd | Licencja |
|---|---|---|
| `pyodide.js`, `pyodide.asm.js`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json` | pakiet npm `pyodide@0.27.7`, bez zmian (sprawdzony skrótem `dist.integrity` z rejestru npm). Kod źródłowy: https://github.com/pyodide/pyodide | MPL-2.0 (Pyodide), PSF (biblioteka standardowa Pythona 3.12) |
| `polanon-*.whl` | PyPI, https://pypi.org/project/polanon/ (sprawdzony skrótem SHA-256 z PyPI) | MIT |
| `polanon.json` | która wersja PolAnon jest w narzędziu | – |
| `pypdf-*.whl`, `python_docx-*.whl`, `openpyxl-*.whl`, `et_xmlfile-*.whl` | PyPI, bez zmian (sprawdzone skrótem SHA-256 z PyPI). Czytają i zapisują PDF, Word i Excel | BSD-3-Clause (pypdf), MIT (python-docx, openpyxl, et_xmlfile) |
| `lxml-*.whl`, `typing_extensions-*.whl` | wydanie Pyodide 0.27.7, bez zmian (sprawdzone skrótem z `pyodide-lock.json`). `lxml` jest tu zbudowany dla WebAssembly | BSD-3-Clause (lxml), PSF-2.0 (typing_extensions) |
| `docs.json` | lista paczek do plików z ich skrótami SHA-256; strona ładuje je dopiero przy pierwszym dodanym pliku | – |

Nowe wersje PolAnon podmienia workflow `.github/workflows/update-polanon.yml`: raz dziennie pyta PyPI
o najnowszą wersję, sprawdza skrót, testuje ją kodem narzędzia (`demo/glue.py --self-test`, tekst i pliki) na Pythonie 3.12,
takim jak w Pyodide, oraz testami strony w Chromium (`tests/`), i dopiero wtedy zapisuje ją tutaj.

Pyodide aktualizuje się ręcznie: pobierz nowy pakiet npm, podmień pięć plików powyżej i przetestuj demo.

Paczki do plików aktualizuje się ręcznie: pobierz nowe koło z PyPI, podmień plik, wpisz jego nazwę i skrót SHA-256
w `docs.json` i uruchom `pytest tests`. Test `test_the_wheels_are_the_ones_listed` nie przejdzie, gdy skrót się nie zgadza.
