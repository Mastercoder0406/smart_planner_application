"""Register / login: every wrong input must produce a clear, visible message (page AND JSON). Runs the REAL app."""
import os, sys, uuid, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_app_integration as T

def setUpModule():
    if T.A is None: T.setUpModule()

def _c(): return T.A.app.test_client()
def _email(): return f"user{uuid.uuid4().hex[:8]}@example.com"
def _page(r): return html.unescape(r.get_data(as_text=True))
GOOD = {"name": "Atharva", "password": "longenough1", "max_slope": "6", "comfort_weight": "0.5", "route_type": "balanced"}

def test_register_page_and_login_page_load():
    assert _c().get("/register").status_code == 200 and _c().get("/login").status_code == 200

def test_register_bad_email_shows_message_and_keeps_typed_values():
    r = _c().post("/register", data={**GOOD, "email": "not-an-email", "name": "Keep Me"})
    assert r.status_code == 400
    p = _page(r); assert "doesn't look like a valid email" in p and 'value="Keep Me"' in p and 'value="not-an-email"' in p

def test_register_short_password_and_missing_name():
    r = _c().post("/register", data={**GOOD, "email": _email(), "password": "short", "name": ""})
    p = _page(r); assert r.status_code == 400 and "at least 8 characters" in p and "enter your full name" in p

def test_register_out_of_range_numbers_are_a_message_not_a_500():
    r = _c().post("/register", data={**GOOD, "email": _email(), "max_slope": "abc", "comfort_weight": "7"})
    p = _page(r); assert r.status_code == 400 and "Max slope must be a number" in p and "between 0 and 1" in p

def test_register_success_redirects_to_login_with_notice_then_login_works():
    em = _email(); c = _c()
    r = c.post("/register", data={**GOOD, "email": em, "disliked_surfaces": ["gravel"]})
    assert r.status_code == 302 and "registered=1" in r.headers["Location"]
    assert "Account created. Please log in." in _page(c.get(r.headers["Location"]))
    r = c.post("/login", data={"email": em.upper(), "password": GOOD["password"]})            # email is case-insensitive
    assert r.status_code == 302 and r.headers["Location"].endswith("/map")
    assert c.get("/api/me").get_json()["email"] == em

def test_register_duplicate_email_message():
    em = _email(); c = _c(); c.post("/register", data={**GOOD, "email": em})
    r = c.post("/register", data={**GOOD, "email": em.upper()})
    assert r.status_code == 400 and "already registered" in _page(r)

def test_login_unregistered_email_says_so():
    r = _c().post("/login", data={"email": _email(), "password": "whatever123"})
    p = _page(r); assert r.status_code == 401 and "No account found with this email" in p and 'href="/register"' in p

def test_login_wrong_password_says_so():
    em = _email(); c = _c(); c.post("/register", data={**GOOD, "email": em})
    r = c.post("/login", data={"email": em, "password": "wrong-password"})
    assert r.status_code == 401 and "Incorrect password" in _page(r)

def test_login_bad_format_and_empty_fields():
    r = _c().post("/login", data={"email": "abc", "password": ""})
    p = _page(r); assert r.status_code == 400 and "valid email" in p and "enter your password" in p

def test_json_clients_get_field_specific_errors():
    r = _c().post("/login", json={"email": _email(), "password": "x"})
    j = r.get_json(); assert r.status_code == 401 and "No account found" in j["error"] and "email" in j["errors"]
    r = _c().post("/register", json={**GOOD, "email": "bad"}); assert r.status_code == 400 and "email" in r.get_json()["errors"]

def test_map_requires_login_and_login_page_explains():
    r = _c().get("/map"); assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert "Please log in to continue." in _page(_c().get(r.headers["Location"]))

def test_logout_shows_notice():
    em = _email(); c = _c(); c.post("/register", data={**GOOD, "email": em}); c.post("/login", data={"email": em, "password": GOOD["password"]})
    r = c.get("/logout"); assert "loggedout=1" in r.headers["Location"]
    assert "You have been logged out." in _page(c.get(r.headers["Location"]))

def test_password_never_written_to_logs(capsys):
    _c().post("/register", data={**GOOD, "email": _email(), "password": "SuperSecret-12345"})
    assert "SuperSecret-12345" not in capsys.readouterr().out

def test_dashboard_and_profile_sql_work_on_this_database():
    c = _c()
    r = c.post("/create_profile", json={"profile_name": "Wheelchair", "max_slope": 4, "disliked_surfaces": ["gravel"], "comfort_weight": 0.7})
    assert r.status_code in (200, 201), r.get_data(as_text=True)
    j = c.get("/get_profiles").get_json(); lst = j.get("profiles", j) if isinstance(j, dict) else j
    assert any(p["profile_name"] == "Wheelchair" for p in lst), j
    s = c.get("/api/dashboard_stats"); assert s.status_code == 200, s.get_data(as_text=True)
    assert c.get("/api/recent_routes").status_code == 200
