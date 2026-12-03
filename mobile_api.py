"""mobile_api.py - everything the installable PWA needs from Flask, kept out of app.py.
Routes: /m (app), /manifest.webmanifest, /sw.js (root scope), /health.  Call init_mobile(app) once."""
import os
from flask import Blueprint, render_template, send_from_directory, jsonify, make_response

bp = Blueprint("mobile", __name__)
PWA_DIR = os.path.join(os.path.dirname(__file__), "static", "pwa")


def simplify_coords(coords, tol_deg=2e-5):
    """Douglas-Peucker, ~2 m tolerance: smaller payload on slow mobile networks. Falls back to the input on any error."""
    try:
        from shapely.geometry import LineString
        if len(coords) < 3:
            return coords
        line = LineString([(lng, lat) for lat, lng in coords]).simplify(tol_deg, preserve_topology=False)
        return [(lat, lng) for lng, lat in line.coords]
    except Exception:
        return coords


@bp.route("/m")
def mobile_app():
    return render_template("mobile.html")          # public on purpose: /get_route and /report_obstacle need no login


@bp.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(PWA_DIR, "manifest.webmanifest", mimetype="application/manifest+json")


@bp.route("/sw.js")
def service_worker():
    r = make_response(send_from_directory(PWA_DIR, "sw.js", mimetype="application/javascript"))
    r.headers["Cache-Control"] = "no-cache"         # browser re-checks the worker on every launch
    r.headers["Service-Worker-Allowed"] = "/"
    return r


@bp.route("/health")
def health():
    return jsonify({"status": "ok"})


def init_mobile(app):
    app.register_blueprint(bp)
    try:                                            # gzip JSON/JS/CSS if flask-compress is installed
        from flask_compress import Compress
        Compress(app)
    except ImportError:
        pass
