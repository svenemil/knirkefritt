// Knirkefritt service worker: appskallet lagres for rask start og offline-bruk.
// API-kall går alltid til nettet; appen viser selv siste lagrede status ved feil.
const CACHE = 'knirkefritt-v0.5.3';

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['./', './index.html'])));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((navn) => Promise.all(navn.filter((n) => n !== CACHE).map((n) => caches.delete(n)))),
  );
  self.clients.claim();
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.includes('/api/')) return;

  // Stale-while-revalidate: vis lagret versjon straks, oppdater i bakgrunnen.
  e.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const lagret = await cache.match(e.request, { ignoreSearch: true });
      const nett = fetch(e.request)
        .then((svar) => {
          if (svar.ok) cache.put(e.request, svar.clone());
          return svar;
        })
        .catch(() => lagret || cache.match('./index.html'));
      return lagret || nett;
    }),
  );
});
