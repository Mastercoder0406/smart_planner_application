/* SmartPlanner PWA client. Talks to the existing Flask API: /get_route, /report_obstacle, /api/obstacles, /api/region. */
(() => {
'use strict';
const $ = s => document.querySelector(s);
const el = (t, a = {}, ...k) => { const e = document.createElement(t); for (const [n, v] of Object.entries(a)) n === 'class' ? e.className = v : e.setAttribute(n, v); e.append(...k); return e; };
const MODES = {
  fastest:     { name: 'Fastest',          color: '#C2410C', dash: null },
  comfortable: { name: 'Most comfortable', color: '#15803D', dash: '10 8' },
  accessible:  { name: 'Most accessible',  color: '#1D4ED8', dash: '2 9' } };
const OFF_ROUTE_M = 30, MAX_FIX_ACC_M = 50, REROUTE_GAP_MS = 15000;
const S = { region: { center: [18.942, 72.829], zoom: 14, dist: 1800 }, start: null, end: null, routes: {}, active: null, nav: null, muted: false };

const map = L.map('map', { zoomControl: false }).setView(S.region.center, S.region.zoom);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap contributors' }).addTo(map);
const pins = L.layerGroup().addTo(map), lines = L.layerGroup().addTo(map), obst = L.layerGroup().addTo(map);
let meMarker = null;

const toast = (m) => { const t = $('#toast'); t.textContent = m; t.classList.add('show'); setTimeout(() => t.classList.remove('show'), 3500); };
const say = (m, err) => { const s = $('#status'); s.textContent = m; s.className = err ? 'err' : ''; };
const dist = (a, b) => { const R = 6371000, r = Math.PI / 180, dLa = (b.lat - a.lat) * r, dLo = (b.lng - a.lng) * r;
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLo / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); };
const fmtM = m => m >= 1000 ? (m / 1000).toFixed(1) + ' km' : Math.round(m / 10) * 10 + ' m';
const inArea = p => dist({ lat: S.region.center[0], lng: S.region.center[1] }, p) <= S.region.dist * 1.5;

// ── places ──────────────────────────────────────────────
function setPoint(kind, p, label) {
  S[kind] = { lat: p.lat, lng: p.lng };
  $(kind === 'start' ? '#from' : '#to').value = label || `${p.lat.toFixed(5)}, ${p.lng.toFixed(5)}`;
  pins.clearLayers();
  [['start', 'A'], ['end', 'B']].forEach(([k, l]) => S[k] && L.marker([S[k].lat, S[k].lng], { icon: L.divIcon({ className: '', html: `<div class="pin" aria-label="${k}">${l}</div>`, iconSize: [34, 34], iconAnchor: [17, 17] }) }).addTo(pins));
}
map.on('click', e => { if (S.nav || !$('#result').hidden) return; setPoint(!S.start ? 'start' : (!S.end ? 'end' : 'start'), e.latlng); });

function bindSearch(inputId, listId, kind) {
  const inp = $(inputId), list = $(listId); let t;
  inp.addEventListener('input', () => { clearTimeout(t); S[kind] = null; t = setTimeout(async () => {
    const q = inp.value.trim(); list.replaceChildren(); if (q.length < 3) return;
    const [la, lo, d] = [S.region.center[0], S.region.center[1], 0.04];
    try {
      const r = await fetch(`https://nominatim.openstreetmap.org/search?format=jsonv2&limit=5&countrycodes=in&bounded=1&viewbox=${lo - d},${la + d},${lo + d},${la - d}&q=${encodeURIComponent(q)}`);
      (await r.json()).forEach(p => { const li = el('li', { tabindex: 0 }, p.display_name);
        const pick = () => { setPoint(kind, { lat: +p.lat, lng: +p.lon }, p.display_name.split(',').slice(0, 2).join(',')); list.replaceChildren(); map.setView([+p.lat, +p.lon], 16); };
        li.onclick = pick; li.onkeydown = e => e.key === 'Enter' && pick(); list.append(li); });
      if (!list.children.length) list.append(el('li', {}, 'No match in the mapped area. Try tapping the map.'));
    } catch { list.append(el('li', {}, 'Search needs a connection. Tap the map instead.')); }
  }, 350); });
}
bindSearch('#from', '#sug-from', 'start'); bindSearch('#to', '#sug-to', 'end');

$('#locate').onclick = () => navigator.geolocation ? navigator.geolocation.getCurrentPosition(pos => {
  const p = { lat: pos.coords.latitude, lng: pos.coords.longitude };
  if (!inArea(p)) return say('You are outside the mapped area (' + S.region.name + '). Pick a start inside it, or try the demo route.', true);
  setPoint('start', p, 'My location'); map.setView([p.lat, p.lng], 16); say('');
}, e => say(e.code === 1 ? 'Location is turned off for this app. Allow it in browser settings, or tap the map.' : 'Could not get your location. Tap the map instead.', true), { enableHighAccuracy: true, timeout: 15000 })
  : say('This device cannot share its location.', true);
$('#slope').oninput = e => $('#slope-v').textContent = e.target.value;

// ── routing ─────────────────────────────────────────────
const profile = () => ({ max_slope: +$('#slope').value, comfort_weight: 0.5, disliked_surfaces: $('#gravel').checked ? ['gravel'] : [] });
async function fetchRoute(mode, a, b) {
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 60000);
  try {
    const r = await fetch('/get_route', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: ctl.signal,
      body: JSON.stringify({ start: a, end: b, profile: profile(), route_type: mode, mobile: true }) });
    const d = await r.json(); if (!r.ok) throw new Error(d.error || 'Routing failed'); return d;
  } finally { clearTimeout(t); }
}
function clearRoutes() { lines.clearLayers(); S.routes = {}; S.active = null; $('#result').hidden = true; $('#plan').hidden = false; }

async function findRoutes(from = S.start, to = S.end, quiet) {
  if (!from || !to) return say('Choose a start and a destination first.', true);
  if (!inArea(from) || !inArea(to)) return say('Both places must be inside ' + S.region.name + '.', true);
  if (!navigator.onLine) return say('You are offline. Connect to find new routes.', true);
  const btn = $('#go'); btn.disabled = true; btn.textContent = 'Finding routes…'; say('');
  const res = await Promise.allSettled(Object.keys(MODES).map(m => fetchRoute(m, from, to)));
  btn.disabled = false; btn.textContent = 'Find routes';
  const ok = {}; Object.keys(MODES).forEach((m, i) => { if (res[i].status === 'fulfilled' && res[i].value.route?.length > 1) ok[m] = res[i].value; });
  if (!Object.keys(ok).length) { const why = res.find(r => r.status === 'rejected')?.reason?.message || ''; return say(/No path/i.test(why) ? 'No accessible route found between these places. Try a different start or destination.' : (why || 'No route found.'), true); }
  S.routes = ok; if (!quiet) { S.start = from; S.end = to; }
  show(ok.accessible ? 'accessible' : Object.keys(ok)[0]); save(); return ok;
}
$('#go').onclick = () => findRoutes();

function show(mode) {
  S.active = mode; lines.clearLayers();
  Object.entries(S.routes).forEach(([m, d]) => { const on = m === mode;
    L.polyline(d.route, { color: MODES[m].color, weight: on ? 8 : 4, opacity: on ? 1 : .45, dashArray: MODES[m].dash, lineCap: 'round' }).addTo(lines).on('click', () => show(m)); });
  const act = S.routes[mode]; map.fitBounds(L.polyline(act.route).getBounds(), { padding: [30, 260] });
  const cards = $('#cards'); cards.replaceChildren();
  Object.entries(S.routes).forEach(([m, d]) => { const st = d.stats;
    const b = el('button', { class: 'card', 'aria-pressed': m === mode }, el('span', {}, MODES[m].name),
      el('small', {}, `${Math.round(st.estimated_time)} min · ${fmtM(st.length)} · access score ${Math.round(st.accessibility_score)}/100`));
    b.onclick = () => show(m); cards.append(b); });
  const st = act.stats, bits = [`Steepest ${st.max_slope.toFixed(1)}%`, st.steps_count ? `${st.steps_count} flight(s) of steps` : 'Step-free', `Obstacle risk ${act.risk?.level || 'unknown'}`];
  if (st.unknown_slope_pct > 20) bits.push(`${Math.round(st.unknown_slope_pct)}% of slope data unknown`);
  $('#summary').textContent = bits.join('. ') + '.'; $('#summary').className = st.steps_count ? 'warn' : '';
  const ol = $('#steps'); ol.replaceChildren();
  (act.steps || []).forEach(s => { const li = el('li', {}, s.text + (s.distance_m ? ` (${fmtM(s.distance_m)})` : '')); s.warnings.forEach(w => li.append(el('small', { class: 'warn' }, w))); ol.append(li); });
  $('#plan').hidden = true; $('#result').hidden = false;
}
$('#back').onclick = clearRoutes;

// ── offline: remember the last route ────────────────────
function save() { try { const r = {}; for (const [m, d] of Object.entries(S.routes)) r[m] = { route: d.route, stats: d.stats, risk: d.risk, steps: d.steps };
  localStorage.setItem('sp:last', JSON.stringify({ start: S.start, end: S.end, routes: r })); } catch {} }
function restore() { try { const d = JSON.parse(localStorage.getItem('sp:last') || 'null'); if (!d) return;
  S.start = d.start; S.end = d.end; S.routes = d.routes; setPoint('start', d.start, 'Last route start'); setPoint('end', d.end, 'Last route end'); show(Object.keys(d.routes).includes('accessible') ? 'accessible' : Object.keys(d.routes)[0]); } catch {} }
const net = () => { $('#offline').hidden = navigator.onLine; };
addEventListener('online', net); addEventListener('offline', net); net();

// ── navigation ──────────────────────────────────────────
let watchId = null, wake = null, lastReroute = 0, lastPos = null;
const speak = t => { if (S.muted || !('speechSynthesis' in window)) return; window.speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = 'en-IN'; speechSynthesis.speak(u); };
const buzz = p => navigator.vibrate && navigator.vibrate(p);
async function keepAwake() { try { wake = await navigator.wakeLock?.request('screen'); } catch {} }
document.addEventListener('visibilitychange', () => { if (S.nav && document.visibilityState === 'visible') keepAwake(); });

function distToRoute(p, pts) { const kx = Math.cos(p.lat * Math.PI / 180) * 111320, ky = 110540; let best = Infinity;
  for (let i = 0; i < pts.length - 1; i++) { const ax = (pts[i][1] - p.lng) * kx, ay = (pts[i][0] - p.lat) * ky, bx = (pts[i + 1][1] - p.lng) * kx, by = (pts[i + 1][0] - p.lat) * ky;
    const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy, t = l2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / l2)) : 0; best = Math.min(best, Math.hypot(ax + t * dx, ay + t * dy)); }
  return best; }

function startNav() {
  if (!navigator.geolocation) return toast('This device cannot share its location.');
  const d = S.routes[S.active]; if (!d?.steps?.length) return toast('No directions for this route.');
  S.nav = { steps: d.steps, i: 1, warned: -1 }; document.body.classList.add('navigating');
  ['#nav', '#report'].forEach(s => $(s).hidden = false); keepAwake(); speak(d.steps[0].text); buzz(80); renderNav(null);
  watchId = navigator.geolocation.watchPosition(onFix, e => toast(e.code === 1 ? 'Location is off. Turn it on to get directions.' : 'Waiting for a GPS signal…'), { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 });
}
function stopNav() {
  if (watchId !== null) navigator.geolocation.clearWatch(watchId); watchId = null; S.nav = null; wake?.release?.(); window.speechSynthesis?.cancel();
  document.body.classList.remove('navigating'); ['#nav', '#report'].forEach(s => $(s).hidden = true); meMarker && map.removeLayer(meMarker); meMarker = null;
}
function renderNav(d) { const n = S.nav, s = n.steps[n.i]; $('#nav-dist').textContent = d == null ? '' : fmtM(d); $('#nav-text').textContent = s.text; $('#nav-warn').textContent = s.warnings[0] || ''; }
function onFix(pos) {
  const n = S.nav; if (!n || pos.coords.accuracy > MAX_FIX_ACC_M) return;         // ignore poor GPS fixes
  const p = lastPos = { lat: pos.coords.latitude, lng: pos.coords.longitude };
  if (!meMarker) meMarker = L.marker([p.lat, p.lng], { icon: L.divIcon({ className: '', html: '<div class="me"></div>', iconSize: [18, 18], iconAnchor: [9, 9] }), keyboard: false }).addTo(map); else meMarker.setLatLng([p.lat, p.lng]);
  map.panTo([p.lat, p.lng], { animate: true });
  const step = n.steps[n.i], d = dist(p, step), last = n.i === n.steps.length - 1;
  if (d < (last ? 20 : 15)) { buzz([120, 60, 120]); if (last) { speak('You have arrived.'); toast('You have arrived'); return stopNav(); } n.i++; speak(n.steps[n.i].text + (n.steps[n.i].warnings[0] ? '. ' + n.steps[n.i].warnings[0] : '')); return renderNav(dist(p, n.steps[n.i])); }
  if (d < 45 && n.warned !== n.i) { n.warned = n.i; speak(`In ${Math.round(d / 10) * 10} metres, ${step.text}`); buzz(60); }
  renderNav(d);
  if (distToRoute(p, S.routes[S.active].route) > OFF_ROUTE_M && Date.now() - lastReroute > REROUTE_GAP_MS && navigator.onLine) reroute(p);
}
async function reroute(p) {
  lastReroute = Date.now(); toast('Off route. Finding a new route…'); speak('Finding a new route.');
  const mode = S.active; try { const d = await fetchRoute(mode, p, S.end); if (!S.nav) return; S.routes = { [mode]: d }; S.nav.steps = d.steps; S.nav.i = 1; S.nav.warned = -1; show(mode); renderNav(dist(p, d.steps[1] || d.steps[0])); speak(d.steps[0].text); save();
  } catch (e) { toast('Could not re-route: ' + e.message); }
}
$('#begin').onclick = startNav; $('#stop').onclick = stopNav;
$('#mute').onclick = e => { S.muted = !S.muted; e.target.setAttribute('aria-pressed', S.muted); e.target.textContent = S.muted ? 'Voice off' : 'Voice on'; if (S.muted) window.speechSynthesis?.cancel(); };

// ── obstacle reports ────────────────────────────────────
const dlg = $('#rep-dlg');
$('#report').onclick = () => dlg.showModal(); $('#rep-cancel').onclick = () => dlg.close();
dlg.querySelectorAll('[data-t]').forEach(b => b.onclick = async () => {
  dlg.close(); const p = lastPos || { lat: map.getCenter().lat, lng: map.getCenter().lng };
  try { const r = await fetch('/report_obstacle', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ lat: p.lat, lng: p.lng, obstacle_type: b.dataset.t, description: b.textContent }) });
    const d = await r.json(); if (!r.ok) throw new Error(d.error); toast('Reported. Thank you.'); loadObstacles(); speak('Obstacle reported.');
  } catch (e) { toast(navigator.onLine ? 'Could not send report: ' + e.message : 'You are offline. Report it when you reconnect.'); } });
async function loadObstacles() { try { const list = await (await fetch('/api/obstacles')).json(); obst.clearLayers();
  (Array.isArray(list) ? list : []).forEach(o => (o.lat != null) && L.circleMarker([o.lat, o.lng], { radius: 9, color: '#B42318', fillColor: '#FFC72C', fillOpacity: 1, weight: 3 }).addTo(obst).bindPopup(o.description || 'Obstacle')); } catch {} }

// ── boot ────────────────────────────────────────────────
(async () => {
  try { const r = await (await fetch('/api/region')).json(); S.region = { ...S.region, ...r }; map.setView(r.center, r.zoom); const cs = r.case_study;
    if (cs) { const b = $('#demo'); b.hidden = false; b.textContent = 'Try the demo: CSMT to Marine Drive'; b.onclick = () => { setPoint('start', cs.start, cs.start.name.split('(')[0].trim()); setPoint('end', cs.end, cs.end.name.split('(')[0].trim()); findRoutes(); }; } } catch {}
  loadObstacles(); if (!navigator.onLine) restore();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
})();
})();
