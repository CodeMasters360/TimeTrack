const C = 'tt-v4', SHELL = ['./', 'index.html', 'cal1405.json', 'manifest.webmanifest', 'icon-192.png'];
self.addEventListener('install', e => e.waitUntil(
  caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(k => Promise.all(k.filter(x => x !== C).map(x => caches.delete(x))))
    .then(() => clients.claim())));
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  e.respondWith(caches.match(r, { ignoreSearch: true }).then(hit => {
    const net = fetch(r).then(x => {
      if (x.ok) { const copy = x.clone(); caches.open(C).then(c => c.put(r, copy)); }
      return x;
    }).catch(() => hit || caches.match('index.html'));
    return hit || net;
  }));
});