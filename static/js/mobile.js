/* SmartPlanner mobile layer: runs after main.js and reuses its globals (map, setStartPoint, zoomAllRoutes, routeLayers, REGION). */
(() => {
'use strict';
const $ = id => document.getElementById(id);
const mq = window.matchMedia('(max-width: 820px)');
const sb = $('sidebar'), ov = $('search-overlay'), calc = $('calculate-routes'), panel = $('route-details-panel');
const sheetOpen = () => mq.matches && !sb.classList.contains('collapsed');

// 1. PWA: register the service worker (needs HTTPS)
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

// 2. Phone layout: sheet starts closed so the map is visible; close button + bottom bar
const close = document.createElement('button');
close.className = 'sheet-close'; close.textContent = 'Hide panel';
close.onclick = () => sb.classList.add('collapsed');
sb.prepend(close);
const bar = document.createElement('div'); bar.id = 'mbar';
bar.innerHTML = '<button id="mbar-menu" aria-label="Open options and route details">Options</button><button id="mbar-calc">Calculate Routes</button>';
document.body.append(bar);
$('mbar-menu').onclick = () => sb.classList.remove('collapsed');
$('mbar-calc').onclick = () => calc.click();
if (mq.matches) sb.classList.add('collapsed');
const syncBtn = () => { const b = $('mbar-calc'); b.textContent = calc.textContent.trim().replace(/\s+/g, ' '); b.disabled = calc.disabled; };
new MutationObserver(syncBtn).observe(calc, { childList: true, characterData: true, subtree: true, attributes: true });

// 3. Dynamic centering: fit routes into the part of the map NOT covered by the search card or the open sheet
const fit = map.fitBounds.bind(map);
map.fitBounds = (b, o = {}) => {
  if (!mq.matches) return fit(b, o);
  const { padding, ...rest } = o, p = Array.isArray(padding) ? padding : [40, 40];
  const top = ov.getBoundingClientRect().bottom, bottom = sheetOpen() ? sb.offsetHeight : 76;
  return fit(b, { ...rest, paddingTopLeft: [p[0], p[1] + top], paddingBottomRight: [p[0], p[1] + bottom] });
};
const hasRoutes = () => typeof routeLayers !== 'undefined' && Object.values(routeLayers).some(Boolean);
new MutationObserver(() => {
  document.body.classList.toggle('sheet-open', sheetOpen());
  setTimeout(() => { map.invalidateSize(); if (mq.matches && hasRoutes()) zoomAllRoutes(); }, 340);   // re-centre after the sheet moves
}).observe(sb, { attributes: true, attributeFilter: ['class'] });
document.body.classList.toggle('sheet-open', sheetOpen());

// 4. When routes appear, open the sheet on the route details
new MutationObserver(() => {
  if (!mq.matches || panel.style.display === 'none') return;
  sb.classList.remove('collapsed');
  setTimeout(() => sb.scrollTo({ top: Math.max(panel.offsetTop - 50, 0), behavior: 'smooth' }), 360);
}).observe(panel, { attributes: true, attributeFilter: ['style'] });

// 5. "Use my location" button on the From card (refuses starts outside the mapped area)
const loc = document.createElement('button');
loc.className = 'search-clear-btn'; loc.id = 'locate-btn'; loc.title = 'Use my location'; loc.setAttribute('aria-label', 'Use my location');
loc.style.opacity = '1';
loc.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg>';
$('start-card').insertBefore(loc, $('clear-start'));
loc.onclick = () => {
  if (!navigator.geolocation) return alert('This device cannot share its location.');
  navigator.geolocation.getCurrentPosition(pos => {
    const ll = L.latLng(pos.coords.latitude, pos.coords.longitude);
    if (map.distance(ll, L.latLng(REGION.center)) > (REGION.dist || 1800) * 1.5)
      return alert('You are outside the mapped area (' + REGION.name + '). Choose a start inside it, or use the IEEE case study button.');
    setStartPoint(ll, 'My location'); $('start-search').value = 'My location'; map.setView(ll, 17);
  }, e => alert(e.code === 1 ? 'Location is turned off for this app. Allow it in your browser or phone settings.' : 'Could not get your location. Tap the map instead.'),
  { enableHighAccuracy: true, timeout: 15000 });
};
})();
