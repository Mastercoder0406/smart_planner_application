import json, os
from flask import Flask
from mobile_api import init_mobile, simplify_coords

ROOT = os.path.dirname(os.path.dirname(__file__))

def _client():
    app = Flask(__name__, template_folder=os.path.join(ROOT, "templates"), static_folder=os.path.join(ROOT, "static"))
    init_mobile(app)
    return app.test_client()

def test_app_page_and_health():
    c = _client()
    r = c.get("/m"); assert r.status_code == 200 and b'rel="manifest"' in r.data and b"pwa/app.js" in r.data
    assert c.get("/health").get_json() == {"status": "ok"}

def test_manifest_is_installable():
    m = json.loads(_client().get("/manifest.webmanifest").data)
    assert m["display"] == "standalone" and m["start_url"] == "/m"
    sizes = {i["sizes"] for i in m["icons"]}; assert {"192x192", "512x512"} <= sizes
    assert any(i["purpose"] == "maskable" for i in m["icons"])
    for i in m["icons"]: assert os.path.exists(os.path.join(ROOT, i["src"].lstrip("/")))

def test_service_worker_headers():
    r = _client().get("/sw.js")
    assert r.status_code == 200 and "javascript" in r.mimetype
    assert r.headers["Service-Worker-Allowed"] == "/" and r.headers["Cache-Control"] == "no-cache"

def test_every_precached_file_exists():
    import re
    sw = open(os.path.join(ROOT, "static/pwa/sw.js"), encoding="utf-8").read()
    for path in re.findall(r"'(/static/[^']+)'", sw): assert os.path.exists(os.path.join(ROOT, path.lstrip("/"))), path

def test_simplify_keeps_endpoints_and_shrinks():
    line = [(18.9400 + i * 1e-5, 72.8300 + i * 1e-6) for i in range(200)]   # almost straight
    out = simplify_coords(line)
    assert out[0] == line[0] and out[-1] == line[-1] and len(out) < 10
