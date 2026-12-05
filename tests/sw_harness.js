// Runs static/pwa/sw.js with a fake browser + fake network and prints what the user would see in each situation.
const fs = require('fs'), vm = require('vm');
const code = fs.readFileSync(__dirname + '/../static/pwa/sw.js', 'utf8');
const store = { '/static/pwa/waking.html': new Response('WAKING'), '/map': new Response('CACHED-MAP') };
const cacheApi = { open: async () => ({ match: async k => { const v = store[typeof k === 'string' ? k : new URL(k.url).pathname]; return v && v.clone(); }, put: async () => {}, addAll: async () => {}, keys: async () => [] }),
                   match: async k => store[typeof k === 'string' ? k : new URL(k.url).pathname]?.clone(), keys: async () => [], delete: async () => true };
let handler, net;
const ctx = { self: { addEventListener: (t, f) => { if (t === 'fetch') handler = f; }, location: { origin: 'https://app.test' }, skipWaiting() {}, clients: { claim() {} } },
              caches: cacheApi, fetch: (...a) => net(...a), Response, URL, Promise, setTimeout, console, location: { origin: 'https://app.test' } };
ctx.self.caches = cacheApi; vm.createContext(ctx); vm.runInContext(code, ctx);
async function visit(path, network, waitMs) {
  net = network; let out;
  const req = { method: 'GET', mode: 'navigate', url: 'https://app.test' + path };
  handler({ request: req, respondWith: p => { out = p; } });
  const timer = new Promise(r => setTimeout(() => r('NO ANSWER'), waitMs));
  const r = await Promise.race([out.then(async x => (x.status === 0 ? 'ERROR' : await x.text())), timer]); return r;
}
(async () => {
  const res = {};
  res.normal   = await visit('/map', async () => new Response('REAL-PAGE', { status: 200 }), 500);
  res.asleep503 = await visit('/map', async () => new Response('Render spinner', { status: 503 }), 500);
  res.asleep502 = await visit('/login', async () => new Response('bad gateway', { status: 502 }), 500);
  res.slow     = await visit('/map', () => new Promise(() => {}), 9500);          // server never answers: must give up after 8 s
  res.offlineCached = await visit('/map', async () => { throw new TypeError('offline'); }, 500);
  res.offlineNoCache = await visit('/login', async () => { throw new TypeError('offline'); }, 500);
  console.log(JSON.stringify(res));
})();
