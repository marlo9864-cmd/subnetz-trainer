// Service Worker: legt alle Dateien der App (inkl. Pyodide und Schriften) im Cache ab und beantwortet
// danach jede Anfrage daraus – die App läuft komplett offline.
//
// Updates: Dateiliste, Hash je Datei, Versionsstempel und App-Version kommen aus precache-manifest.js
// (erzeugt von tools/build_web.py). Ein neuer Service Worker übernimmt unveränderte Dateien aus dem
// alten Cache und lädt nur Dateien mit neuem Hash – ein Update ist meist nur wenige hundert KB groß.
// Danach wartet er, bis die App „Jetzt aktualisieren“ schickt (Hinweis-Banner, web/js/update.js);
// sonst gilt die neue Version beim nächsten Start. Alte Caches werden beim Aktivieren gelöscht.
importScripts('./precache-manifest.js');

// Setzt tools/build_web.py bei jedem Build: geänderte sw.js = Update, auch in Browsern, die per
// importScripts geladene Dateien beim Update-Check nicht vergleichen.
const BUILD_STAMP = 'df74da82ca59';

const PREFIX = 'subnetz-trainer-';
const { version, appVersion, pyodide, files, hashes = {} } = self.__PRECACHE;
const CACHE = `${PREFIX}${version}`;
const META = './__precache-meta.json'; // Hash-Liste der Dateien im Cache – Grundlage für das nächste Update

async function readMeta(cache) {
  try {
    const res = await cache.match(META);
    return res ? await res.json() : null;
  } catch (err) {
    return null;
  }
}

async function cachedPyodideVersion(cache) {
  // Caches vor Version 1.2.1 haben keine Hash-Liste – dann verrät build-info.js die Pyodide-Version
  try {
    const res = await cache.match('./js/build-info.js');
    const match = res ? (await res.text()).match(/pyodide:\s*"([^"]+)"/) : null;
    return match ? match[1] : '';
  } catch (err) {
    return '';
  }
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const reused = new Set();
    let hadMeta = false;
    for (const key of await caches.keys()) {
      if (!key.startsWith(PREFIX) || key === CACHE) continue;
      const old = await caches.open(key);
      const meta = await readMeta(old);
      if (meta) hadMeta = true;
      // ohne Hash-Liste (Umstieg vom früheren Verfahren): nur die Pyodide-Laufzeit übernehmen, wenn ihre
      // Version gleich ist – die Dateien ändern sich nur mit der Version
      const samePyodide = !meta && !!pyodide && (await cachedPyodideVersion(old)) === pyodide;
      for (const file of files) {
        if (reused.has(file)) continue;
        const unchanged = meta
          ? !!(meta.hashes && hashes[file] && meta.hashes[file] === hashes[file])
          : samePyodide && file.startsWith('./vendor/pyodide/');
        if (!unchanged) continue;
        const hit = await old.match(file);
        if (hit) {
          await cache.put(file, hit);
          reused.add(file);
        }
      }
    }
    // cache: 'reload' umgeht den HTTP-Cache des Browsers, damit wirklich die neue Version landet
    const missing = files.filter((file) => !reused.has(file));
    await cache.addAll(missing.map((file) => new Request(file, { cache: 'reload' })));
    await cache.put(META, new Response(JSON.stringify({ version, appVersion, hashes }), {
      headers: { 'Content-Type': 'application/json' },
    }));
    // Erste Installation oder Umstieg vom früheren Verfahren (dessen Seite lädt selbst neu): sofort
    // übernehmen. Sonst warten, bis die App „Jetzt aktualisieren“ schickt – oder alle Fenster zu sind.
    if (!self.registration.active || !hadMeta) await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(PREFIX) && key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    let hit = await cache.match(request, { ignoreSearch: true });
    if (!hit && request.mode === 'navigate') hit = await cache.match('./');
    if (hit) return hit;
    try {
      const response = await fetch(request);
      if (response.ok && url.pathname.startsWith(new URL('./', self.location.href).pathname)) {
        cache.put(request, response.clone());
      }
      return response;
    } catch (err) {
      if (request.mode === 'navigate') {
        const index = await cache.match('./');
        if (index) return index;
      }
      throw err;
    }
  })());
});

self.addEventListener('message', (event) => {
  const data = event.data;
  if (data === 'skipWaiting' || (data && data.type === 'skipWaiting')) {
    self.skipWaiting(); // „Jetzt aktualisieren“ im Hinweis-Banner
  } else if (data && data.type === 'version' && event.ports && event.ports[0]) {
    event.ports[0].postMessage({ version, appVersion }); // für „Neue Version x.y ist bereit“
  }
});
