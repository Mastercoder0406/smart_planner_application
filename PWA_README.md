# SmartPlanner mobile (PWA) - update 2

The phone app is now your ORIGINAL map page (/map) with a phone layout added. Desktop (>820 px wide) is unchanged.

## 0. Delete these old files from update 1 (no longer used)
- templates/mobile.html
- static/pwa/app.js, static/pwa/app.css, static/pwa/vendor/   (whole folder)

## 1. Make the server use YOUR graph (fixes the railway-crossing routes)
Render downloaded fresh OpenStreetMap data, which can differ from what you tested with. Save your graph once, on your laptop:

    PowerShell:  $env:SAVE_GRAPH="1"; python app.py
    cmd.exe:     set SAVE_GRAPH=1 && python app.py

Wait for "Graph snapshot saved to cache/graph_snapshot.pkl", stop the server, check a route looks right locally, then:

    git add cache/graph_snapshot.pkl
    git add .
    git commit -m "Phone layout + graph snapshot"
    git push

Render redeploys and loads that exact graph (starts in seconds, no OSM or elevation download).
To force a rebuild later: set REBUILD_GRAPH=1 (then SAVE_GRAPH=1 again on the laptop).
If the Python or library versions on your laptop differ from requirements.txt, the snapshot is ignored and the app rebuilds; the logs say "Loaded saved graph snapshot" when it works.

## 2. Render settings
- Remove ELEVATION_OFFLINE (not needed once the snapshot loads).
- Optional: TZ = Asia/Kolkata (the app now sets this itself).

## 3. On the phone
- Panel starts closed so the map is visible. "Options" opens it, "Calculate Routes" is always one tap away.
- The "target" icon in the From box uses your GPS (refuses places outside South Mumbai).
- Pins: drag a pin to move it, the X buttons in the From/To boxes remove them, "Clear routes" / "New trip" in the panel.
- Long-press the map to report an obstacle.
- When routes appear the panel opens on Route Details (scrollable) and the map re-centres on the visible area.

## Known limits
Offline: only pages and map tiles you already viewed. Free Render sleeps after ~15 min idle and resets obstacle reports on restart.
