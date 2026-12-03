# SmartPlanner mobile app (PWA)

Open `/m` on your phone. It is public (no login) and uses your existing `/get_route`, `/report_obstacle`, `/api/obstacles`, `/api/region`.

## Run it on your phone (Phase 0)
1. `pip install -r requirements.txt`
2. `HOST=0.0.0.0 python app.py`  (debug is now off by default; `FLASK_DEBUG=1` turns it on)
3. In a second terminal: `cloudflared tunnel --url http://localhost:5000` (or `ngrok http 5000`). Open the `https://...` address + `/m` on the phone.
   Android Chrome only allows GPS and installation on HTTPS, which is why the tunnel is needed.
4. Chrome menu > Add to Home screen. It launches full-screen.

## What changed in your code
- `app.py`: `/get_route` now also returns `steps` (turn-by-turn) and, when the request has `"mobile": true`, a simplified route line. Secret key now comes from the `SECRET_KEY` env var. `debug` is off by default. Three lines register the PWA routes.
- New: `instructions.py`, `mobile_api.py`, `templates/mobile.html`, `static/pwa/*`, `tests/`.
- The desktop site (`/`, `/map`, login, dashboards) is untouched.

## Test checklist (do these outdoors, on the phone)
- [ ] Demo route (CSMT to Marine Drive) shows three routes with different line styles
- [ ] "My location" works; outside South Mumbai it refuses with a clear message
- [ ] Start walking: spoken directions, banner distance counts down, vibration at turns
- [ ] Walk 40 m off the route: it re-routes (at most once every 15 s)
- [ ] Report obstacle shows a pin on the map afterwards
- [ ] Airplane mode: red banner appears, last route is still shown
- [ ] TalkBack (Android accessibility) can reach every control

## Known limits (be honest with the jury)
- Screen must stay on while navigating (PWAs cannot track in the background). The app requests a screen wake lock.
- Offline: shell, last route and previously viewed map tiles only. New routes need the server.
- Place search uses Nominatim (needs internet; fair-use limits apply).

## Before any public release
Rotate the OpenWeather key (it is in git history via `.env`), add rate limiting to `/report_obstacle`, add token auth, host somewhere with a stable HTTPS URL, and cache the built graph (it is rebuilt from OSM on every start).
