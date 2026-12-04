/* SmartPlanner service worker. Bump VERSION when this file's caching rules change. */
const VERSION = 'sp-v2', TILES = 'sp-tiles-v1', MAX_TILES = 400;
const PRECACHE = ['/static/pwa/icons/icon-192.png', '/manifest.webmanifest'];
const CDN = ['unpkg.com', 'fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', e => e.waitUntil(caches.open(VERSION).then(c => c.addAll(PRECACHE)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION && k !== TILES).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));

const storable = r => r && (r.ok || r.type === 'opaque');
async function trim(cache) {
  const keys = await cache.keys();
  if (keys.length > MAX_TILES) await Promise.all(keys.slice(0, keys.length - MAX_TILES).map(k => cache.delete(k)));
}
const staleWhileRevalidate = req => caches.open(VERSION).then(async c => {
  const hit = await c.match(req);
  const net = fetch(req).then(r => { if (storable(r)) c.put(req, r.clone()); return r; }).catch(() => hit);
  return hit || net;
});

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET') return;                        // /get_route, /report_obstacle, login: always network
  if (url.hostname.endsWith('tile.openstreetmap.org')) {   // map tiles: cache-first, so viewed areas work offline
    e.respondWith(caches.open(TILES).then(async c => {
      const hit = await c.match(req); if (hit) return hit;
      try { const r = await fetch(req); if (r.ok) { c.put(req, r.clone()); trim(c); } return r; }
      catch { return new Response('', { status: 504 }); }
    }));
    return;
  }
  if (CDN.includes(url.hostname)) { e.respondWith(staleWhileRevalidate(req)); return; }   // Leaflet + fonts
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith('/static/')) { e.respondWith(staleWhileRevalidate(req)); return; }
  if (url.pathname === '/map' || url.pathname.startsWith('/api/')) {                       // fresh online, last copy offline
    e.respondWith(fetch(req).then(r => { if (r.ok) caches.open(VERSION).then(c => c.put(req, r.clone())); return r; })
      .catch(() => caches.match(req)));
  }
});
