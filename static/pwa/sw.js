/* SmartPlanner service worker. Bump VERSION when this file's caching rules change. */
const VERSION = 'sp-v3', TILES = 'sp-tiles-v1', MAX_TILES = 400;
const PRECACHE = ['/static/pwa/icons/icon-192.png', '/manifest.webmanifest', '/static/pwa/waking.html'];
const WAKING = '/static/pwa/waking.html', SLOW_MS = 8000;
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

// Page loads: if the free server is asleep (no answer in 8 s, or 502/503/504) show the waking page, which reloads when the server is up.
async function navigate(req, url) {
  const cache = await caches.open(VERSION);
  try {
    const r = await Promise.race([fetch(req), new Promise((_, rej) => setTimeout(() => rej(new Error('slow')), SLOW_MS))]);
    if ([502, 503, 504].includes(r.status)) throw new Error('waking');
    if (r.ok && url.pathname === '/map') cache.put(req, r.clone());
    return r;
  } catch (err) {
    if (err.message === 'slow' || err.message === 'waking') return (await cache.match(WAKING)) || fetch(req);
    return (await cache.match(req)) || (await cache.match(WAKING)) || Response.error();      // offline
  }
}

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
  if (req.mode === 'navigate') { e.respondWith(navigate(req, url)); return; }
  if (url.pathname.startsWith('/static/')) { e.respondWith(staleWhileRevalidate(req)); return; }
  if (url.pathname === '/map' || url.pathname.startsWith('/api/')) {                       // fresh online, last copy offline
    e.respondWith(fetch(req).then(r => { if (r.ok) caches.open(VERSION).then(c => c.put(req, r.clone())); return r; })
      .catch(() => caches.match(req)));
  }
});
