import json, os, re
from types import SimpleNamespace
from flask import Flask
from mobile_api import init_mobile, simplify_coords

ROOT = os.path.dirname(os.path.dirname(__file__))

def _app():
    app = Flask(__name__, template_folder=os.path.join(ROOT, "templates"), static_folder=os.path.join(ROOT, "static"))
    init_mobile(app)
    return app

def test_health_and_m_redirect():
    c = _app().test_client()
    assert c.get("/health").get_json() == {"status": "ok"}
    r = c.get("/m"); assert r.status_code == 302 and r.headers["Location"].endswith("/map")

def test_manifest_is_installable():
    m = json.loads(_app().test_client().get("/manifest.webmanifest").data)
    assert m["display"] == "standalone" and m["start_url"] == "/map"
    assert {"192x192", "512x512"} <= {i["sizes"] for i in m["icons"]} and any(i["purpose"] == "maskable" for i in m["icons"])
    for i in m["icons"]: assert os.path.exists(os.path.join(ROOT, i["src"].lstrip("/")))

def test_service_worker_headers_and_precache_files_exist():
    r = _app().test_client().get("/sw.js")
    assert r.status_code == 200 and r.headers["Service-Worker-Allowed"] == "/" and r.headers["Cache-Control"] == "no-cache"
    for path in re.findall(r"'(/static/[^']+)'", r.get_data(as_text=True)): assert os.path.exists(os.path.join(ROOT, path.lstrip("/"))), path

def test_original_map_page_has_pwa_and_mobile_layer():
    app = _app()
    app.context_processor(lambda: {"current_user": SimpleNamespace(name="Atharva", is_admin=False, max_slope=4, comfort_weight=0.5, disliked_surfaces=[])})
    @app.route("/map-test")
    def t():
        from flask import render_template; return render_template("index.html")
    html = app.test_client().get("/map-test").get_data(as_text=True)
    for needle in ('rel="manifest"', "css/mobile.css", "js/mobile.js", "viewport-fit=cover", 'id="calculate-routes"', 'id="clear-start"', 'id="sidebar-toggle"'):
        assert needle in html, needle
    assert html.index("js/main.js") < html.index("js/mobile.js")      # mobile layer must load after main.js

def test_simplify_keeps_endpoints_and_shrinks():
    line = [(18.9400 + i * 1e-5, 72.8300 + i * 1e-6) for i in range(200)]
    out = simplify_coords(line); assert out[0] == line[0] and out[-1] == line[-1] and len(out) < 10
