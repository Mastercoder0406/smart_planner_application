/* SmartPlanner service worker. Bump VERSION whenever a precached file changes. */
const VERSION = 'sp-v1', TILES = 'sp-tiles-v1', MAX_TILES = 400;
const SHELL = ['/m', '/static/pwa/app.css', '/static/pwa/app.js', '/static/pwa/vendor/leaflet/leaflet.css',
  '/static/pwa/vendor/leaflet/leaflet.js', '/static/pwa/vendor/leaflet/images/marker-icon.png',
  '/static/pwa/vendor/fonts/atkinson-hyperlegible-latin-400-normal.woff2',
  '/static/pwa/vendor/fonts/atkinson-hyperlegible-latin-700-normal.woff2',
  '/static/pwa/icons/icon-192.png', '/manifest.webmanifest'];

self.addEventListener('install', e => e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION && k !== TILES).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));

async function trim(cache) {
  const keys = await cache.keys();
  if (keys.length > MAX_TILES) await Promise.all(keys.slice(0, keys.length - MAX_TILES).map(k => cache.delete(k)));
}

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET') return;                       // /get_route and /report_obstacle always go to the network
  if (url.hostname.endsWith('tile.openstreetmap.org')) {  // map tiles: cache-first, so places you've viewed work offline
    e.respondWith(caches.open(TILES).then(async c => {
      const hit = await c.match(req); if (hit) return hit;
      try { const r = await fetch(req); if (r.ok) { c.put(req, r.clone()); trim(c); } return r; }
      catch { return new Response('', { status: 504 }); }
    }));
    return;
  }
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/m') {   // fresh when online, last copy when offline
    e.respondWith(fetch(req).then(r => { if (r.ok) caches.open(VERSION).then(c => c.put(req, r.clone())); return r; })
      .catch(() => caches.match(req)));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req)));    // static files: cache-first
});
