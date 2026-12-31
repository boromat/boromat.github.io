// Narzędzie PolAnon: część na stronie. Maskowanie działa w demo/worker.js (w tle), ten plik rysuje
// narzędzie i wyniki. Wpisany tekst i dodane pliki trafiają tylko do workera w tej samej karcie,
// nigdzie dalej: ten plik niczego nie wysyła, nie zapisuje na dysku i nie używa ciasteczek.
(function () {
  "use strict";

  var root = document.getElementById("tool");
  if (!root) return;
  var me = document.currentScript;
  var EN = (document.documentElement.lang || "").toLowerCase().indexOf("en") === 0;

  var MAX_FILES = 10;
  var MAX_FILE_BYTES = 25 * 1024 * 1024;
  var ACCEPT = ".docx,.xlsx,.xlsm,.pdf,.csv,.tsv,.txt,.md,.json";

  var T = EN ? {
    loading: "Loading PolAnon into your browser…",
    starting: "Starting PolAnon…",
    ready: "PolAnon {v} is running in your browser",
    failed: "The tool could not start in this browser. Try a current Chrome, Edge, Firefox or Safari.",
    paused: "Data saver is on, so the tool waits for you.",
    start: "Start the tool (about 10 MB)",
    private: "Runs on this device · connections to other servers: {n}",
    step1: "Your text and files",
    examples: "Examples",
    exampleNames: { invoice: "Invoice", complaint: "Complaint", recruitment: "Recruitment", contract: "Contract" },
    clear: "Clear",
    inputHint: "Type or paste your own text. The result changes as you type. Clear starts over: it removes the text, files, hidden words and labels.",
    drop: "Drop files here or choose them from your disk",
    dropHint: "Word, Excel, PDF with text, CSV, TXT, JSON · up to 10 files, 25 MB each",
    filesLabel: "Add files",
    fileList: "Your files",
    masking: "masking…",
    maskFailed: "This text could not be masked. Change it and try again.",
    changed: "the masked file has changed, download it again",
    suffix: "masked",
    tooManyTerms: "Up to 200 words can be hidden, so the last one was not added. Remove one to add another.",
    fileDone: "masked: {n}",
    fileNone: "no personal data found",
    asText: "saved as text",
    download: "Download",
    downloadOf: "Download the masked {name}",
    remove: "Remove",
    removeOf: "Remove {name}",
    errors: {
      unsupported: "This kind of file is not read here. Save it as Word, Excel, PDF, CSV or TXT.",
      ocr_unavailable: "This is a scan or a photo. The browser tool reads only files with text.",
      unreadable: "The file is damaged or protected with a password. Save it again without a password.",
      unpacks_too_large: "The file is too large once unpacked. Split it into smaller files.",
      image_too_large: "This is a picture. The browser tool reads only files with text.",
      failed: "This file could not be masked.",
      too_big: "The file is larger than 25 MB.",
      too_many: "Up to 10 files at once. Remove one to add another."
    },
    step2: "Paste this into your AI chat",
    waiting: "The result appears once PolAnon has loaded.",
    none: "No personal data found in this text.",
    count: "Masked: {n}",
    copy: "Copy",
    copyWhat: " the text for the AI",
    copied: "Copied",
    copiedAll: "Copied the text for the AI.",
    copyFailed: "Couldn’t copy. The text is selected, press Ctrl+C.",
    preview: "{name}: what the AI gets",
    previewCut: "The beginning of the file. The downloaded file is whole.",
    hideTitle: "Something left? Hide it yourself",
    hideLabel: "Word or phrase to hide",
    hidePlaceholder: "e.g. a surname the tool missed",
    hide: "Hide this too",
    hideHint: "Select a piece of the text above or type it here. Each grammatical form is hidden separately.",
    hidden: "Hidden by you",
    unhide: "Stop hiding {term}",
    tableTitle: "Table of labels",
    tableWhere: "· stays in your browser and is gone when you close the tab",
    token: "Label",
    value: "Real value",
    step3: "Paste the AI’s answer and get your data back",
    answerPlaceholder: "Paste the answer from your AI chat here.",
    answerMock: "This is a mock answer, because the tool connects to no AI. Copy the text from step 2 into your AI chat and paste its answer here: the labels turn back into the real data.",
    answerHint: "Paste the answer from your AI chat. Labels from the table turn back into the real data, and <OSOBA_1:celownik> comes back declined.",
    youSee: "You see",
    copyRestored: " the answer with the real data",
    rest: "Other data: {list}."
  } : {
    loading: "Ładowanie PolAnon w przeglądarce…",
    starting: "Uruchamianie PolAnon…",
    ready: "PolAnon {v} działa w Twojej przeglądarce",
    failed: "Narzędzie nie uruchomiło się w tej przeglądarce. Spróbuj w aktualnym Chrome, Edge, Firefox albo Safari.",
    paused: "Masz włączone oszczędzanie danych, więc narzędzie czeka na Ciebie.",
    start: "Uruchom narzędzie (ok. 10 MB)",
    private: "Działa na tym urządzeniu · połączenia z innymi serwerami: {n}",
    step1: "Twój tekst i pliki",
    examples: "Przykłady",
    exampleNames: { faktura: "Faktura", reklamacja: "Reklamacja", rekrutacja: "Rekrutacja", umowa: "Umowa" },
    clear: "Wyczyść",
    inputHint: "Wpisz albo wklej własny tekst. Wynik zmienia się na bieżąco. „Wyczyść” zaczyna od nowa: usuwa tekst, pliki, ukryte słowa i etykiety.",
    drop: "Upuść tu pliki albo wybierz je z dysku",
    dropHint: "Word, Excel, PDF z tekstem, CSV, TXT, JSON · do 10 plików po 25 MB",
    filesLabel: "Dodaj pliki",
    fileList: "Twoje pliki",
    masking: "maskuję…",
    maskFailed: "Tego tekstu nie udało się zamaskować. Zmień go i spróbuj ponownie.",
    changed: "zamaskowany plik się zmienił, pobierz go jeszcze raz",
    suffix: "zamaskowany",
    tooManyTerms: "Można ukryć najwyżej 200 słów, więc ostatnie nie zostało dodane. Usuń któreś, żeby dodać następne.",
    fileDone: "zamaskowano: {n}",
    fileNone: "nie znaleziono danych osobowych",
    asText: "zapisany jako tekst",
    download: "Pobierz",
    downloadOf: "Pobierz zamaskowany plik {name}",
    remove: "Usuń",
    removeOf: "Usuń plik {name}",
    errors: {
      unsupported: "Tego rodzaju pliku narzędzie nie czyta. Zapisz go jako Word, Excel, PDF, CSV albo TXT.",
      ocr_unavailable: "To skan albo zdjęcie. Narzędzie w przeglądarce czyta tylko pliki z tekstem.",
      unreadable: "Plik jest uszkodzony albo chroniony hasłem. Zapisz go ponownie bez hasła.",
      unpacks_too_large: "Po rozpakowaniu plik jest za duży. Podziel go na mniejsze.",
      image_too_large: "To obraz. Narzędzie w przeglądarce czyta tylko pliki z tekstem.",
      failed: "Tego pliku nie udało się zamaskować.",
      too_big: "Plik ma więcej niż 25 MB.",
      too_many: "Najwyżej 10 plików naraz. Usuń któryś, żeby dodać następny."
    },
    step2: "To wklejasz do czatu z AI",
    waiting: "Wynik pojawi się, gdy PolAnon się załaduje.",
    none: "W tym tekście nie ma danych osobowych.",
    count: "Zamaskowano: {n}",
    copy: "Kopiuj",
    copyWhat: " tekst dla AI",
    copied: "Skopiowano",
    copiedAll: "Skopiowano tekst dla AI.",
    copyFailed: "Nie udało się skopiować. Tekst jest zaznaczony, naciśnij Ctrl+C.",
    preview: "{name}: co dostanie AI",
    previewCut: "Początek pliku. Pobrany plik jest cały.",
    hideTitle: "Coś zostało? Ukryj to sam",
    hideLabel: "Słowo albo fragment do ukrycia",
    hidePlaceholder: "np. nazwisko, którego narzędzie nie złapało",
    hide: "Ukryj też to",
    hideHint: "Zaznacz fragment w tekście powyżej albo wpisz go tutaj. Każdą odmianę słowa ukrywa się osobno.",
    hidden: "Ukryte przez Ciebie",
    unhide: "Przestań ukrywać: {term}",
    tableTitle: "Tabela etykiet",
    tableWhere: "· zostaje w Twojej przeglądarce i znika po zamknięciu karty",
    token: "Etykieta",
    value: "Prawdziwa wartość",
    step3: "Wklej odpowiedź AI i odzyskaj dane",
    answerPlaceholder: "Wklej tutaj odpowiedź ze swojego czatu z AI.",
    answerMock: "To udawana odpowiedź, bo narzędzie nie łączy się z żadnym AI. Skopiuj tekst z kroku 2 do swojego czatu z AI i wklej tu jego odpowiedź: etykiety wrócą jako prawdziwe dane.",
    answerHint: "Wklej odpowiedź ze swojego czatu z AI. Etykiety z tabeli wrócą jako prawdziwe dane, a <OSOBA_1:celownik> wróci odmienione.",
    youSee: "Ty widzisz",
    copyRestored: " odpowiedź z prawdziwymi danymi",
    rest: "Pozostałe dane: {list}."
  };

  // Przykłady: dane są fikcyjne, a numery mają poprawne sumy kontrolne.
  var EXAMPLES = EN ? {
    invoice: "Please correct the invoice for Jan Kowalski, PESEL 50810112354, account PL61 1090 1014 0000 0712 1981 2874. Send the confirmation to jan.kowalski@example.com.",
    complaint: "Please draft a reply to this complaint. Customer: Jan Kowalski, PESEL 50810112354, phone 123 456 789, email jan.kowalski@example.com. Refund to account PL61 1090 1014 0000 0712 1981 2874. Seller: Przykład Handel Sp. z o.o.",
    recruitment: "Candidate Anna Nowak (anna.nowak@example.com, phone 600 700 800) lives at ul. Zwycięstwa 12, 44-100 Gliwice. Please review her CV and book an interview with Piotr Wiśniewski.",
    contract: "The contract is signed by Przykład Handel Sp. z o.o., NIP 526-000-12-46, REGON 123456785, KRS 0000123456, represented by its CEO Tomasz Zieliński, ID card ABA 300000."
  } : {
    faktura: "Proszę o korektę faktury dla Jana Kowalskiego, PESEL 50810112354, konto PL61 1090 1014 0000 0712 1981 2874. Potwierdzenie proszę wysłać na jan.kowalski@example.com.",
    reklamacja: "Proszę przygotować odpowiedź na reklamację. Klient: Jan Kowalski, PESEL 50810112354, tel. 123 456 789, e-mail jan.kowalski@example.com. Zwrot na konto PL61 1090 1014 0000 0712 1981 2874. Sprzedawca: Przykład Handel Sp. z o.o.",
    rekrutacja: "Kandydatka Anna Nowak (anna.nowak@example.com, tel. 600 700 800) mieszka przy ul. Zwycięstwa 12, 44-100 Gliwice. Proszę ocenić jej CV i umówić rozmowę z Piotrem Wiśniewskim.",
    umowa: "Umowę zawiera Przykład Handel Sp. z o.o., NIP 526-000-12-46, REGON 123456785, KRS 0000123456, reprezentowana przez prezesa Tomasza Zielińskiego, nr dowodu ABA 300000."
  };

  // Udawana odpowiedź AI do przykładów, złożona z etykiet, które naprawdę wyszły z maskowania.
  // {t:celownik} to etykieta z przypadkiem: PolAnon odda imię i nazwisko odmienione.
  var ANSWER = EN ? [
    ["OSOBA", 1, "The reply to {t} is ready."],
    ["FIRMA", 1, "I will send the invoice for {t} today."],
    ["PESEL", 1, "PESEL {t} has a valid checksum."],
    ["NIP", 1, "Tax ID {t} is valid."],
    ["IBAN", 1, "The refund goes to account {t}."],
    ["EMAIL", 1, "I will send the confirmation to {t}."],
    ["TELEFON", 1, "If anything is unclear, I will call {t}."],
    ["ADRES", 1, "The parcel goes to {t}."],
    ["OSOBA", 2, "A copy goes to {t}."]
  ] : [
    ["OSOBA", 1, "Odpowiedź dla {t:dopełniacz} jest gotowa."],
    ["FIRMA", 1, "Fakturę dla {t} wyślę jeszcze dziś."],
    ["PESEL", 1, "PESEL {t} ma poprawną sumę kontrolną."],
    ["NIP", 1, "NIP {t} jest poprawny."],
    ["IBAN", 1, "Zwrot trafi na konto {t}."],
    ["EMAIL", 1, "Potwierdzenie wyślę na adres {t}."],
    ["TELEFON", 1, "W razie pytań zadzwonię pod numer {t}."],
    ["ADRES", 1, "Przesyłkę nadam na adres {t}."],
    ["OSOBA", 2, "Kopię przekażę {t:celownik}."]
  ];

  // ---------- Budowa narzędzia (zawsze przez textContent: żaden tekst nie staje się HTML-em) ----------
  function h(tag, attrs, children) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") el.textContent = attrs[key];
      else if (key === "hidden") el.hidden = !!attrs[key];
      else el.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) {
      el.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return el;
  }

  // Wstawia wartości do szablonu dosłownie: „$&” w nazwie pliku to nie polecenie dla replace().
  function fmt(template, values) {
    return template.replace(/\{(\w+)\}/g, function (whole, key) {
      return Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : whole;
    });
  }

  function sr(text) { return h("span", { "class": "sr-only", text: text }); }

  function title(number, content) {
    return h("h2", { "class": "panel-title" }, [h("span", { "class": "n", "aria-hidden": "true", text: String(number) }), content]);
  }

  var firstExample = Object.keys(EXAMPLES)[0];
  var state = h("p", { "class": "try-state", id: "try-state", role: "status", "data-state": "loading" }, [
    h("span", { "class": "dot", "aria-hidden": "true" }), h("span", { id: "try-state-text", text: T.loading })
  ]);
  var stateText = state.lastChild;
  var startBtn = h("button", { "class": "btn btn-small", id: "try-start", type: "button", hidden: true, text: T.start });
  var privateNote = h("p", { "class": "try-private", id: "try-private", text: fmt(T.private, { n: 0 }) });

  var input = h("textarea", { "class": "try-input", id: "try-input", rows: "4", spellcheck: "false", autocomplete: "off", "aria-describedby": "try-input-hint" });
  input.value = EXAMPLES[firstExample];
  var chips = Object.keys(EXAMPLES).map(function (key) {
    return h("button", { type: "button", "data-example": key, "aria-pressed": key === firstExample ? "true" : "false", text: T.exampleNames[key] });
  });
  var clearBtn = h("button", { type: "button", "class": "copy", id: "try-clear", text: T.clear });
  var fileInput = h("input", { type: "file", id: "try-files", "class": "sr-only", multiple: "", accept: ACCEPT, "aria-describedby": "try-drop-hint" });
  var drop = h("label", { "class": "tool-drop", id: "try-drop", "for": "try-files" }, [
    h("strong", { text: T.drop }), h("span", { id: "try-drop-hint", text: T.dropHint })
  ]);
  var fileList = h("ul", { "class": "tool-files", id: "try-file-list", "aria-label": T.fileList, hidden: true });
  var fileNote = h("p", { "class": "panel-note tool-error", id: "try-file-note", role: "alert", hidden: true });

  var count = h("span", { "class": "count", id: "try-count" });
  var copyBtn = h("button", { type: "button", "class": "copy", id: "try-copy" }, [T.copy, sr(T.copyWhat)]);
  var maskedOut = h("div", { "class": "try-text", id: "try-masked", text: T.waiting });
  var noneNote = h("p", { "class": "panel-note", id: "try-none", hidden: true, text: T.none });
  var previews = h("div", { "class": "tool-previews", id: "try-previews" });
  var outputs = h("div", { id: "try-outputs" }, [maskedOut, noneNote, previews]);
  var termInput = h("input", { type: "text", "class": "tool-term", id: "try-term", autocomplete: "off", spellcheck: "false", maxlength: "200", placeholder: T.hidePlaceholder, "aria-describedby": "try-hide-hint" });
  var hideBtn = h("button", { type: "submit", "class": "btn btn-small", id: "try-hide", text: T.hide });
  var hideNote = h("p", { "class": "panel-note tool-error", id: "try-hide-note", role: "alert", hidden: true });
  var hideForm = h("form", { "class": "tool-hide", id: "try-hide-form" }, [
    h("label", { "class": "try-subtitle", "for": "try-term", text: T.hideTitle }),
    h("div", { "class": "tool-hide-row" }, [termInput, hideBtn]),
    h("p", { "class": "panel-note", id: "try-hide-hint", text: T.hideHint }),
    hideNote
  ]);
  var termsTitle = h("h3", { "class": "try-subtitle", id: "try-terms-title", hidden: true, text: T.hidden });
  var termList = h("ul", { "class": "tool-terms", id: "try-terms", "aria-labelledby": "try-terms-title", hidden: true });
  var tableTitle = h("h3", { "class": "try-subtitle", id: "try-table-title", hidden: true }, [T.tableTitle + " ", h("span", { text: T.tableWhere })]);
  var tbody = h("tbody");
  var table = h("table", { "class": "tokens", id: "try-table", "aria-labelledby": "try-table-title", hidden: true }, [
    h("thead", {}, [h("tr", {}, [h("th", { scope: "col", text: T.token }), h("th", { scope: "col", text: T.value })])]), tbody
  ]);

  var answer = h("textarea", { "class": "try-input", id: "try-answer", rows: "3", spellcheck: "false", autocomplete: "off", placeholder: T.answerPlaceholder, "aria-describedby": "try-answer-hint" });
  var answerHint = h("p", { "class": "panel-note", id: "try-answer-hint", text: T.answerMock });
  var restoredOut = h("div", { "class": "try-text", id: "try-restored" });
  var copyRestoredBtn = h("button", { type: "button", "class": "copy", id: "try-copy-restored", disabled: "" }, [T.copy, sr(T.copyRestored)]);
  var live = h("p", { "class": "sr-only", id: "try-live", "aria-live": "polite" });

  root.textContent = "";
  [
    h("div", { "class": "try-top" }, [state, startBtn]),
    privateNote,
    h("div", { "class": "panel" }, [
      h("div", { "class": "panel-head" }, [
        title(1, h("label", { "for": "try-input", text: T.step1 })),
        h("div", { "class": "chips", role: "group", "aria-label": T.examples }, chips),
        clearBtn
      ]),
      input,
      h("p", { "class": "panel-note", id: "try-input-hint", text: T.inputHint }),
      fileInput, drop, fileNote, fileList
    ]),
    h("div", { "class": "panel" }, [
      h("div", { "class": "panel-head" }, [title(2, T.step2), count, copyBtn]),
      outputs, hideForm, termsTitle, termList, tableTitle, table
    ]),
    h("div", { "class": "panel" }, [
      h("div", { "class": "panel-head" }, [title(3, h("label", { "for": "try-answer", text: T.step3 }))]),
      answer, answerHint,
      h("div", { "class": "panel-head tool-subhead" }, [h("h3", { "class": "try-subtitle", text: T.youSee }), copyRestoredBtn]),
      restoredOut
    ]),
    live
  ].forEach(function (el) { root.appendChild(el); });

  // ---------- Stan ----------
  var worker = null, isReady = false, jobId = 0, lastRestore = 0, lastTerms = 0;
  // Wynik jest aktualny dopiero, gdy nic nie czeka: ani zmiana do wysłania, ani zadanie w workerze.
  var textDirty = true, termsDirty = false, maskFailed = false, inFlight = {};
  var terms = [];
  var mapping = {}, maskedText = "", restoredText = "", restoredFresh = false, exampleMode = true, answerTouched = false;
  var files = [];        // { id, name, pending, error, out, count, preview, cut, rev, saved }
  var downloads = {};    // id zadania -> { file, name, rev } do zapisania
  var workerForeign = 0, fileSeq = 0;
  var maskTimer = null, restoreTimer = null, announceTimer = null;

  function setState(name, text) {
    state.setAttribute("data-state", name);
    stateText.textContent = text;
  }

  function say(text) {
    clearTimeout(announceTimer);
    announceTimer = setTimeout(function () { live.textContent = text; }, 700);
  }

  // Ile razy strona i worker połączyły się z innym serwerem niż ta strona. To pomiar z przeglądarki,
  // nie obietnica: reguła CSP strony takie połączenia blokuje, więc ma tu zostać zero.
  function drawPrivate() {
    var own = 0;
    try {
      own = performance.getEntriesByType("resource").filter(function (entry) {
        return new URL(entry.name, location.href).origin !== location.origin;
      }).length;
    } catch (e) { own = 0; }
    privateNote.textContent = fmt(T.private, { n: own + workerForeign });
    privateNote.setAttribute("data-foreign", String(own + workerForeign));
  }

  // ---------- Rysowanie ----------
  // Etykieta w zamaskowanym tekście: <OSOBA_1>, a dla imienia w innym przypadku <OSOBA_1:dopełniacz>.
  // Tabela zna samą etykietę, bez przypadku.
  var TOKEN = /(<[A-Z_]+_\d+)(?::[a-ząćęłńóśźż]+){0,2}>/g;

  function drawTokens(el, text) {
    el.textContent = "";
    var last = 0, m;
    TOKEN.lastIndex = 0;
    while ((m = TOKEN.exec(text))) {
      if (!Object.prototype.hasOwnProperty.call(mapping, m[1] + ">")) continue;
      el.appendChild(document.createTextNode(text.slice(last, m.index)));
      el.appendChild(h("code", { "class": "tok", text: m[0] }));
      last = m.index + m[0].length;
    }
    el.appendChild(document.createTextNode(text.slice(last)));
  }

  function isBusy() {
    return textDirty || termsDirty || Object.keys(inFlight).length > 0 || files.some(function (file) { return file.pending; });
  }

  // Dopóki trwa maskowanie, nie da się zabrać starego wyniku ani wkleić do niego odpowiedzi.
  function drawBusy() {
    var busy = isBusy();
    root.setAttribute("aria-busy", busy ? "true" : "false");
    copyBtn.disabled = busy || !maskedText;
    copyRestoredBtn.disabled = busy || !restoredFresh || !restoredText;
    answer.readOnly = busy;
    Array.prototype.forEach.call(fileList.querySelectorAll("button[data-download]"), function (button) { button.disabled = busy; });
    var shown = Object.keys(mapping).length;
    count.textContent = busy && isReady ? T.masking : shown ? fmt(T.count, { n: shown }) : "";
  }

  function drawMasked() {
    if (maskFailed) maskedOut.textContent = T.maskFailed;
    else drawTokens(maskedOut, maskedText);
    var tokens = Object.keys(mapping);
    tbody.textContent = "";
    tokens.forEach(function (token) {
      tbody.appendChild(h("tr", {}, [
        h("td", {}, [h("code", { "class": "tok", text: token })]),
        h("td", { text: mapping[token] })
      ]));
    });
    table.hidden = tokens.length === 0;
    tableTitle.hidden = tokens.length === 0;
    noneNote.hidden = maskFailed || tokens.length > 0 || !input.value.trim();
    drawPreviews();
  }

  function drawPreviews() {
    var open = {};
    Array.prototype.forEach.call(previews.children, function (el) { open[el.getAttribute("data-file")] = el.open; });
    previews.textContent = "";
    files.forEach(function (file) {
      if (file.pending || file.error || !file.preview) return;
      var text = h("div", { "class": "try-text" });
      drawTokens(text, file.preview);
      var details = h("details", { "class": "tool-preview", "data-file": file.id }, [
        h("summary", { text: fmt(T.preview, { name: file.out }) }), text
      ]);
      if (file.cut) details.appendChild(h("p", { "class": "panel-note", text: T.previewCut }));
      details.open = !!open[file.id];
      previews.appendChild(details);
    });
  }

  function drawFiles() {
    fileList.textContent = "";
    files.forEach(function (file) {
      var status = h("span", { "class": "tool-file-status" });
      var actions = h("span", { "class": "tool-file-actions" });
      if (file.pending) {
        status.textContent = T.masking;
      } else if (file.error) {
        status.textContent = T.errors[file.error] || T.errors.failed;
        status.className += " tool-error";
      } else {
        status.textContent = file.count ? fmt(T.fileDone, { n: file.count }) : T.fileNone;
        if (/\.pdf$/i.test(file.name)) status.textContent += " · " + T.asText;
        if (file.saved && file.saved !== file.rev) status.appendChild(h("strong", { "class": "tool-error", text: " · " + T.changed }));
        actions.appendChild(h("button", { type: "button", "class": "copy", "data-download": file.id, "aria-label": fmt(T.downloadOf, { name: file.out }), text: T.download }));
      }
      actions.appendChild(h("button", { type: "button", "class": "copy", "data-remove": file.id, "aria-label": fmt(T.removeOf, { name: file.out || file.name }), text: T.remove }));
      fileList.appendChild(h("li", { "data-file": file.id, "data-state": file.pending ? "pending" : file.error ? "error" : "done" }, [
        h("span", { "class": "tool-file-name", text: file.out || file.name }), status, actions
      ]));
    });
    fileList.hidden = files.length === 0;
    drawBusy();
  }

  function drawTerms() {
    termList.textContent = "";
    terms.forEach(function (term) {
      termList.appendChild(h("li", {}, [
        h("span", { text: term }),
        h("button", { type: "button", "data-term": term, "aria-label": fmt(T.unhide, { term: term }), text: "×" })
      ]));
    });
    termList.hidden = terms.length === 0;
    termsTitle.hidden = terms.length === 0;
  }

  function drawRestored(segments) {
    restoredOut.textContent = "";
    restoredText = "";
    segments.forEach(function (s) {
      restoredText += s[0];
      if (s[1]) restoredOut.appendChild(h("mark", { title: s[1], text: s[0] }));
      else restoredOut.appendChild(document.createTextNode(s[0]));
    });
    restoredFresh = true;
    drawBusy();
  }

  function buildAnswer() {
    // Numery etykiet zależą od tego, co było wcześniej, więc liczy się kolejność w tym tekście.
    var used = {}, parts = [], all = [], byLabel = {}, m;
    TOKEN.lastIndex = 0;
    while ((m = TOKEN.exec(maskedText))) {
      var name = m[1] + ">", label = name.replace(/^<|_\d+>$/g, "");
      if (all.indexOf(name) !== -1) continue;
      all.push(name);
      (byLabel[label] = byLabel[label] || []).push(name);
    }
    ANSWER.forEach(function (row) {
      var token = (byLabel[row[0]] || [])[row[1] - 1];
      if (!token) return;
      used[token] = true;
      parts.push(row[2].replace(/\{t(:[^}]+)?\}/, function (whole, form) { return token.slice(0, -1) + (form || "") + ">"; }));
    });
    var rest = all.filter(function (t) { return !used[t]; });
    if (rest.length) parts.push(fmt(T.rest, { list: rest.join(", ") }));
    return parts.join(" ");
  }

  // ---------- Rozmowa z workerem ----------
  function send(job, transfer) {
    jobId += 1;
    job.id = jobId;
    if (job.type !== "restore" && job.type !== "getFile") inFlight[jobId] = true;
    worker.postMessage(job, transfer || []);
    return jobId;
  }

  // Wysyła to, co się zmieniło, gdy worker skończy poprzednie: z wielu zmian liczy się ostatnia.
  function pump() {
    if (isReady && !maskTimer && !Object.keys(inFlight).length) {
      if (termsDirty) {
        termsDirty = false;
        lastTerms = send({ type: "terms", terms: terms });
      } else if (textDirty) {
        textDirty = false;
        send({ type: "mask", text: input.value });
      }
    }
    drawBusy();
  }

  function requestMask(delay) {
    textDirty = true;
    clearTimeout(maskTimer);
    maskTimer = delay ? setTimeout(function () { maskTimer = null; pump(); }, delay) : null;
    pump();
  }

  function requestRestore() {
    if (!isReady) return;
    lastRestore = send({ type: "restore", text: answer.value });
  }

  function applyFiles(list) {
    var known = {};
    list.forEach(function (entry) { known[entry.id] = entry; });
    files.forEach(function (file) {
      var entry = known[file.id];
      if (!entry) return;
      file.pending = false;
      file.error = entry.error;
      file.out = entry.out;
      file.count = entry.count;
      file.preview = entry.preview;
      file.cut = entry.cut;
      file.rev = entry.rev;
    });
    drawFiles();
  }

  function save(name, bytes) {
    var url = URL.createObjectURL(new Blob([bytes]));
    var link = h("a", { href: url, download: name });
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 30000);
  }

  function onMessage(event) {
    var msg = event.data || {};
    if (msg.type === "progress") { setState("loading", T.starting); return; }
    if (msg.type === "failed") { fail(); return; }
    if (msg.type === "ready") {
      isReady = true;
      setState("ready", fmt(T.ready, { v: msg.version }));
      drawPrivate();
      files.forEach(sendFile);
      requestMask();
      return;
    }
    if (msg.type !== "result") return;
    workerForeign = msg.foreign || 0;
    drawPrivate();
    delete inFlight[msg.id];
    if (msg.kind === "addFile" || msg.kind === "removeFile" || msg.kind === "terms" || msg.kind === "clear") {
      if (msg.error) {
        // Po nieudanej zmianie słów kopie wszystkich wysłanych plików mogą być nieaktualne.
        files.forEach(function (file) {
          if (file.job === msg.id || (msg.kind === "terms" && file.job && !inFlight[file.job])) { file.pending = false; file.error = "failed"; }
        });
        drawFiles();
      } else {
        if (msg.id === lastTerms && !termsDirty) {
          terms = msg.data.terms;
          drawTerms();
          hideNote.textContent = msg.data.dropped ? T.tooManyTerms : "";
          hideNote.hidden = !msg.data.dropped;
        }
        applyFiles(msg.data.files);
      }
      // Tekst maskuje się po każdej z tych zmian; trwające pisanie i tak wyśle go za chwilę.
      textDirty = true;
      pump();
      return;
    }
    if (msg.kind === "getFile") {
      var wanted = downloads[msg.id];
      delete downloads[msg.id];
      if (!msg.error && wanted) {
        save(wanted.name, msg.data.bytes);
        wanted.file.saved = wanted.rev;
        drawFiles();
      }
      return;
    }
    if (msg.kind === "mask") {
      // Wynik sprzed ostatniej zmiany nie trafia na stronę.
      if (textDirty || termsDirty || Object.keys(inFlight).length) { pump(); return; }
      maskFailed = !!msg.error;
      maskedText = msg.error ? "" : msg.data.masked;
      mapping = msg.error ? {} : msg.data.mapping;
      if (!msg.error) applyFiles(msg.data.files);
      drawMasked();
      restoredFresh = false;
      drawBusy();
      say(maskFailed ? T.maskFailed : fmt(T.count, { n: Object.keys(mapping).length }));
      if (!answerTouched) {
        answer.value = exampleMode ? buildAnswer() : "";
        answerHint.textContent = exampleMode ? T.answerMock : T.answerHint;
      }
      requestRestore();
    } else if (msg.kind === "restore" && msg.id === lastRestore && !msg.error) {
      drawRestored(msg.data);
    }
  }

  function fail() {
    isReady = false;
    setState("failed", T.failed);
    if (worker) worker.terminate();
    worker = null;
  }

  function start() {
    startBtn.hidden = true;
    setState("loading", T.loading);
    try {
      worker = new Worker(new URL("worker.js", me.src));
    } catch (e) {
      fail();
      return;
    }
    worker.onmessage = onMessage;
    worker.onerror = function (e) { e.preventDefault(); fail(); };
  }

  // ---------- Pliki ----------
  function sendFile(file) {
    if (!file.bytes) return;
    var bytes = file.bytes;
    file.bytes = null;
    file.job = send({ type: "addFile", fid: file.id, name: file.name, suffix: T.suffix, bytes: bytes }, [bytes]);
  }

  function addFiles(list) {
    fileNote.hidden = true;
    Array.prototype.slice.call(list).forEach(function (picked) {
      if (files.length >= MAX_FILES) {
        fileNote.textContent = T.errors.too_many;
        fileNote.hidden = false;
        return;
      }
      fileSeq += 1;
      var file = { id: "f" + fileSeq, name: picked.name, pending: true, error: "", out: "", count: 0, preview: "", cut: false, rev: 0, saved: 0, bytes: null, job: 0 };
      files.push(file);
      if (picked.size > MAX_FILE_BYTES) {
        file.pending = false;
        file.error = "too_big";
        return;
      }
      picked.arrayBuffer().then(function (bytes) {
        if (files.indexOf(file) === -1) return;
        file.bytes = bytes;
        if (isReady) sendFile(file);
        drawBusy();
      }, function () {
        file.pending = false;
        file.error = "unreadable";
        drawFiles();
      });
    });
    drawFiles();
  }

  function removeFile(id) {
    var file = files.filter(function (f) { return f.id === id; })[0];
    if (!file) return;
    files.splice(files.indexOf(file), 1);
    drawFiles();
    drawPreviews();
    if (isReady && file.job) send({ type: "removeFile", fid: id });
    drawBusy();
  }

  fileInput.addEventListener("change", function () {
    addFiles(fileInput.files);
    fileInput.value = "";
  });

  ["dragenter", "dragover"].forEach(function (name) {
    drop.addEventListener(name, function (e) { e.preventDefault(); drop.classList.add("is-over"); });
  });
  ["dragleave", "drop"].forEach(function (name) {
    drop.addEventListener(name, function (e) { e.preventDefault(); drop.classList.remove("is-over"); });
  });
  drop.addEventListener("drop", function (e) {
    if (e.dataTransfer && e.dataTransfer.files) addFiles(e.dataTransfer.files);
  });

  fileList.addEventListener("click", function (e) {
    var button = e.target.closest && e.target.closest("button");
    if (!button) return;
    if (button.hasAttribute("data-remove")) {
      removeFile(button.getAttribute("data-remove"));
    } else if (button.hasAttribute("data-download") && isReady) {
      var id = button.getAttribute("data-download");
      var file = files.filter(function (f) { return f.id === id; })[0];
      if (file) downloads[send({ type: "getFile", fid: id })] = { file: file, name: file.out, rev: file.rev };
    }
  });

  // ---------- Ręczne ukrywanie ----------
  function setTerms(list) {
    terms = list;
    termsDirty = true;
    drawTerms();
    files.forEach(function (file) { if (!file.error) file.pending = true; });
    drawFiles();
    pump();
  }

  hideForm.addEventListener("submit", function (e) {
    e.preventDefault();
    var term = termInput.value.replace(/\s+/g, " ").trim();
    if (term.length < 2 || /<[A-Z_]+_\d+/.test(term)) return;
    termInput.value = "";
    setTerms(terms.indexOf(term) === -1 ? terms.concat(term) : terms);
  });

  termList.addEventListener("click", function (e) {
    var button = e.target.closest && e.target.closest("button[data-term]");
    if (!button) return;
    var gone = button.getAttribute("data-term");
    setTerms(terms.filter(function (term) { return term !== gone; }));
  });

  // Zaznaczenie w zamaskowanym tekście albo w podglądzie pliku trafia do pola „Ukryj też to”.
  document.addEventListener("selectionchange", function () {
    var sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.anchorNode || !outputs.contains(sel.anchorNode) || !outputs.contains(sel.focusNode)) return;
    var text = sel.toString().replace(/\s+/g, " ").trim();
    if (text.length >= 2 && text.length <= 200 && text.indexOf("<") === -1) termInput.value = text;
  });

  // ---------- Tekst ----------
  input.addEventListener("input", function () {
    chips.forEach(function (c) { c.setAttribute("aria-pressed", "false"); });
    exampleMode = false;
    requestMask(250);
  });

  answer.addEventListener("input", function () {
    answerTouched = true;
    answerHint.textContent = T.answerHint;
    restoredFresh = false;
    drawBusy();
    clearTimeout(restoreTimer);
    restoreTimer = setTimeout(requestRestore, 120);
  });

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      input.value = EXAMPLES[chip.getAttribute("data-example")] || "";
      chips.forEach(function (c) { c.setAttribute("aria-pressed", c === chip ? "true" : "false"); });
      exampleMode = true;
      answerTouched = false;
      requestMask();
    });
  });

  clearBtn.addEventListener("click", function () {
    input.value = "";
    chips.forEach(function (c) { c.setAttribute("aria-pressed", "false"); });
    exampleMode = false;
    answerTouched = false;
    // Nowa sesja: numery etykiet zaczynają się od początku, więc nic ze starej nie może zostać.
    answer.value = "";
    files = [];
    terms = [];
    termsDirty = false;
    lastTerms = 0;
    fileNote.hidden = true;
    hideNote.hidden = true;
    drawFiles();
    drawTerms();
    if (isReady) send({ type: "clear" });
    requestMask();
    input.focus();
  });

  function copyFrom(button, getText, box) {
    button.addEventListener("click", function () {
      var label = Array.prototype.slice.call(button.childNodes);
      var fallback = function () {
        var range = document.createRange();
        range.selectNodeContents(box);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        say(T.copyFailed);
      };
      if (!navigator.clipboard || !navigator.clipboard.writeText) { fallback(); return; }
      navigator.clipboard.writeText(getText()).then(function () {
        button.textContent = T.copied;
        say(T.copiedAll);
        setTimeout(function () {
          button.textContent = "";
          label.forEach(function (node) { button.appendChild(node); });
        }, 1600);
      }, fallback);
    });
  }
  copyFrom(copyBtn, function () { return maskedText; }, maskedOut);
  copyFrom(copyRestoredBtn, function () { return restoredText; }, restoredOut);

  startBtn.addEventListener("click", start);

  // ---------- Start ----------
  drawBusy();
  var saveData = navigator.connection && navigator.connection.saveData;
  if (!window.Worker || typeof WebAssembly !== "object") {
    fail();
  } else if (saveData) {
    setState("paused", T.paused);
    startBtn.hidden = false;
  } else {
    start();
  }

  // Praca bez sieci: service worker z tej samej strony zapamiętuje pliki narzędzia w przeglądarce.
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
    navigator.serviceWorker.register(new URL("../sw.js", me.src)).then(function () {
      // Zainstalowane na ekranie głównym: paczki do plików pobierają się od razu, do pracy bez sieci.
      if (!window.matchMedia("(display-mode: standalone)").matches) return;
      navigator.serviceWorker.ready.then(function (registration) {
        if (registration.active) registration.active.postMessage({ type: "warm" });
      });
    }).catch(function () { /* narzędzie działa i bez niego */ });
  }
})();
