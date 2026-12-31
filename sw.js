// Service worker narzędzia PolAnon: zapamiętuje w przeglądarce pliki narzędzia, żeby działało bez sieci.
// Obsługuje tylko pobieranie (GET) własnych plików tej strony. Niczego nie wysyła i nie widzi tekstu
// ani plików wpisanych w narzędzie: te zostają w pamięci karty.
"use strict";

var CACHE = "polanon-narzedzie-v2";

// Pliki, które nie zmieniają się pod tą samą nazwą: z pamięci, bez pytania sieci.
var FIXED = [
  /^\/assets\/pyodide\/.+\.whl$/,
  /^\/assets\/pyodide\/(pyodide\.js|pyodide\.asm\.js|pyodide\.asm\.wasm|python_stdlib\.zip|pyodide-lock\.json)$/,
  /^\/assets\/fonts\//
];
// Reszta narzędzia: najpierw sieć, a bez niej ostatnia zapamiętana wersja.
var FRESH = [
  /^\/assets\/pyodide\/(polanon|docs)\.json$/,
  /^\/demo\/(tool\.js|worker\.js|glue\.py)$/,
  /^\/(style\.css|script\.js|favicon\.ico)$/,
  /^\/assets\/(ikona\.svg|icon-192\.png|icon-512\.png|apple-touch-icon\.png)$/,
  /^\/(en\/)?(polanon|demo)\/(index\.html|app\.webmanifest)?$/
];

function matches(list, path) {
  return list.some(function (pattern) { return pattern.test(path); });
}

self.addEventListener("install", function () { self.skipWaiting(); });

self.addEventListener("activate", function (event) {
  event.waitUntil(caches.keys().then(function (names) {
    return Promise.all(names.filter(function (name) { return name !== CACHE; }).map(function (name) { return caches.delete(name); }));
  }).then(function () { return self.clients.claim(); }));
});

function keep(request, response) {
  if (response && response.ok && response.type === "basic") {
    var copy = response.clone();
    caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
  }
  return response;
}

self.addEventListener("fetch", function (event) {
  var request = event.request;
  if (request.method !== "GET") return;
  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  var key = url.origin + url.pathname;
  if (matches(FIXED, url.pathname)) {
    event.respondWith(caches.match(key).then(function (hit) {
      return hit || fetch(request).then(function (response) { return keep(key, response); });
    }));
  } else if (matches(FRESH, url.pathname)) {
    event.respondWith(fetch(request).then(function (response) { return keep(key, response); }, function () {
      return caches.match(key).then(function (hit) { return hit || Response.error(); });
    }));
  }
});

// Strona zainstalowana na ekranie głównym prosi o paczki do plików od razu, żeby działały bez sieci.
self.addEventListener("message", function (event) {
  if (!event.data || event.data.type !== "warm") return;
  var base = self.location.origin + "/assets/pyodide/";
  event.waitUntil(fetch(base + "docs.json", { cache: "no-cache" }).then(function (response) {
    keep(base + "docs.json", response.clone());
    return response.json();
  }).then(function (list) {
    return caches.open(CACHE).then(function (cache) {
      return Promise.all(list.wheels.map(function (wheel) {
        return cache.match(base + wheel.file).then(function (hit) {
          return hit || fetch(base + wheel.file).then(function (response) { return keep(base + wheel.file, response); });
        });
      }));
    });
  }).catch(function () { /* bez sieci: spróbuje przy następnym uruchomieniu */ }));
});
