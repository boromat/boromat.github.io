// Narzędzie PolAnon: ta część działa w tle (Web Worker), żeby strona nie zamarzała przy ładowaniu.
// Pyodide to Python skompilowany do WebAssembly; uruchamia w nim prawdziwy pakiet polanon.
// Wszystkie pliki pochodzą z tej strony, a wpisany tekst i dodane pliki nie opuszczają przeglądarki:
// ten plik niczego nie wysyła, tylko pobiera własne pliki strony.
"use strict";

var BASE = new URL("../assets/pyodide/", self.location.href).href;
importScripts(BASE + "pyodide.js");

var quiet = function () {};
var pyodide = null;

var ready = (async function () {
  var info = await (await fetch(BASE + "polanon.json", { cache: "no-cache" })).json();
  pyodide = await loadPyodide({ indexURL: BASE, stdout: quiet, stderr: quiet });
  self.postMessage({ type: "progress", stage: "package" });
  await pyodide.loadPackage(BASE + info.wheel, { messageCallback: quiet, errorCallback: quiet });
  var glue = await (await fetch(new URL("glue.py", self.location.href), { cache: "no-cache" })).text();
  pyodide.runPython(glue);
  var api = { version: pyodide.globals.get("version")() };
  ["mask", "restore", "source_path", "add_file", "remove_file", "set_terms", "masked_path", "clear"].forEach(function (name) {
    api[name] = pyodide.globals.get(name);
  });
  return api;
})();

// Paczki do plików (Word, Excel, PDF) ładują się dopiero przy pierwszym pliku: to ok. 2,7 MB.
var docs = null;
function loadDocs() {
  if (!docs) {
    docs = (async function () {
      var list = await (await fetch(BASE + "docs.json", { cache: "no-cache" })).json();
      for (var i = 0; i < list.wheels.length; i += 1) {
        await pyodide.loadPackage(BASE + list.wheels[i].file, { messageCallback: quiet, errorCallback: quiet });
      }
    })();
    docs.catch(function () { docs = null; });
  }
  return docs;
}

// Ile razy ta część połączyła się z innym serwerem niż ta strona. Ma być zero; strona to pokazuje.
function foreign() {
  try {
    return performance.getEntriesByType("resource").filter(function (entry) {
      return new URL(entry.name, self.location.href).origin !== self.location.origin;
    }).length;
  } catch (error) {
    return 0;
  }
}

ready.then(
  function (api) { self.postMessage({ type: "ready", version: api.version }); },
  function (error) { self.postMessage({ type: "failed", message: String((error && error.message) || error) }); }
);

async function run(api, job) {
  if (job.type === "mask") return JSON.parse(api.mask(String(job.text || "")));
  if (job.type === "restore") return JSON.parse(api.restore(String(job.text || "")));
  if (job.type === "terms") return JSON.parse(api.set_terms(JSON.stringify(job.terms || [])));
  if (job.type === "removeFile") return JSON.parse(api.remove_file(String(job.fid)));
  if (job.type === "clear") return JSON.parse(api.clear());
  if (job.type === "addFile") {
    await loadDocs();
    pyodide.FS.writeFile(api.source_path(String(job.fid), String(job.name)), new Uint8Array(job.bytes));
    if (job.suffix) return JSON.parse(api.add_file(String(job.fid), String(job.name), String(job.suffix)));
    return JSON.parse(api.add_file(String(job.fid), String(job.name)));
  }
  if (job.type === "getFile") {
    var path = api.masked_path(String(job.fid));
    if (!path) throw new Error("no file");
    return { bytes: pyodide.FS.readFile(path).buffer };
  }
  throw new Error("unknown job");
}

// Zadania idą po kolei: plik czekający na paczki nie może wrócić po „clear”, które przyszło po nim.
var last = Promise.resolve();

self.onmessage = function (event) {
  var job = event.data || {};
  ready.then(function (api) {
    last = last.then(function () { return run(api, job); }).then(function (data) {
      var message = { type: "result", id: job.id, kind: job.type, data: data, foreign: foreign() };
      self.postMessage(message, data && data.bytes ? [data.bytes] : []);
    }, function () {
      // Bez treści błędu: komunikat parsera mógłby zawierać fragment dokumentu.
      self.postMessage({ type: "result", id: job.id, kind: job.type, error: true, foreign: foreign() });
    });
  }, function () { /* „failed” zostało już wysłane */ });
};
