// Service Worker: legt beim ersten Besuch ALLE Dateien der App (inkl. Pyodide und Schriften) in den
// Cache und beantwortet danach jede Anfrage daraus – die App läuft komplett offline.
// Die Dateiliste und der Versionsstempel kommen aus precache-manifest.js (erzeugt von
// tools/build_web.py). Ändert sich der Stempel, wird ein neuer Cache aufgebaut und beim nächsten
// Start der App verwendet; alte Caches werden gelöscht.
importScripts('./precache-manifest.js');

const { version, files } = self.__PRECACHE;
const CACHE = `subnetz-trainer-${version}`;

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    // cache: 'reload' umgeht den HTTP-Cache des Browsers, damit wirklich die neue Version landet
    await cache.addAll(files.map((f) => new Request(f, { cache: 'reload' })));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith('subnetz-trainer-') && key !== CACHE) await caches.delete(key);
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
  if (event.data === 'skipWaiting') self.skipWaiting();
});
