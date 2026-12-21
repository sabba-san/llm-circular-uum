"""Unit and Starlette TestClient tests for inclusive auth, CSRF, rate limiting, and user sync."""

from starlette.testclient import TestClient

import web_app
from src.auth import hash_password, verify_password


def _isolated_users_db(monkeypatch, tmp_path):
    db_file = str(tmp_path / "test_users.db")
    monkeypatch.setenv("USERS_DB_PATH", db_file)
    web_app._auth_rate_limiter.reset()
    return db_file


def test_scrypt_password_hashing_salts_and_verification():
    h1 = hash_password("correct-horse-battery-staple")
    h2 = hash_password("correct-horse-battery-staple")
    assert h1.startswith("scrypt$")
    assert h1 != h2
    assert verify_password("correct-horse-battery-staple", h1) is True
    assert verify_password("wrong-password-1234", h1) is False
    assert verify_password("", h1) is False


def test_guest_auth_me_returns_200_never_401(monkeypatch, tmp_path):
    """Bombadil safeguard: GET /api/auth/me must return HTTP 200 for guests (zero console errors)."""
    _isolated_users_db(monkeypatch, tmp_path)
    client = TestClient(web_app.app)

    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    data = resp.json()
    assert data["authenticated"] is False
    assert data["user"] is None
    assert len(data["csrf_token"]) >= 16

    state_resp = client.get("/api/user/state")
    assert state_resp.status_code == 401


def test_register_rejects_admin_role_and_short_passwords(monkeypatch, tmp_path):
    _isolated_users_db(monkeypatch, tmp_path)
    client = TestClient(web_app.app)
    csrf = client.get("/api/auth/me").json()["csrf_token"]

    admin_resp = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Test User",
            "email": "admin-try@uum.edu.my",
            "role": "admin",
            "password": "valid-long-password-123",
        },
    )
    assert admin_resp.status_code == 400
    assert admin_resp.json()["field"] == "role"

    short_resp = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Test User",
            "email": "short@uum.edu.my",
            "role": "student",
            "password": "short",
        },
    )
    assert short_resp.status_code == 400
    assert short_resp.json()["field"] == "password"


def test_csrf_enforced_on_all_mutating_auth_and_sync_routes(monkeypatch, tmp_path):
    _isolated_users_db(monkeypatch, tmp_path)
    client = TestClient(web_app.app)
    client.get("/api/auth/me")

    for method, url, payload in (
        ("POST", "/api/auth/register", {"full_name": "A", "email": "a@uum.edu.my", "password": "long-password-1234"}),
        ("POST", "/api/auth/login", {"email": "a@uum.edu.my", "password": "long-password-1234"}),
        ("POST", "/api/auth/logout", {}),
        ("PUT", "/api/user/sync", {"threads": []}),
    ):
        resp = client.request(method, url, json=payload)
        assert resp.status_code == 403, f"Expected 403 on {method} {url} without CSRF"


def test_full_auth_lifecycle_sync_and_cross_user_isolation(monkeypatch, tmp_path):
    _isolated_users_db(monkeypatch, tmp_path)

    # User A registers, syncs threads/bookmarks/drafts, logs out, and logs back in
    client_a = TestClient(web_app.app)
    csrf_a = client_a.get("/api/auth/me").json()["csrf_token"]

    reg_a = client_a.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "full_name": "Dr. Ahmad Faiz",
            "email": "ahmad.faiz@uum.edu.my",
            "role": "lecturer",
            "staff_matric_no": "4821",
            "ptj_code": "RMC",
            "password": "strong-university-passphrase",
        },
    )
    assert reg_a.status_code == 201
    assert reg_a.headers.get("cache-control") == "no-store"
    set_cookie = reg_a.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    csrf_a = reg_a.json()["csrf_token"]

    me_a = client_a.get("/api/auth/me")
    assert me_a.status_code == 200
    assert me_a.json()["authenticated"] is True
    assert me_a.json()["user"]["full_name"] == "Dr. Ahmad Faiz"
    assert me_a.json()["user"]["role"] == "lecturer"
    assert "***" in me_a.json()["user"]["email_masked"]

    sync_a = client_a.put(
        "/api/user/sync",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "threads": [{"id": "th_1", "title": "RMC Grant Query", "pinned": True, "turns": [], "updatedAt": 2000000000000}],
            "saved_items": [{"doc_id": "CIRC-RMC-008", "title": "Grant Circular"}],
            "form_drafts": {
                "FORM-RMC-073": {
                    "values": {"project_title": "AI Campus Assistant"},
                    "updatedAt": 2000000000000,
                }
            },
        },
    )
    assert sync_a.status_code == 200
    assert len(sync_a.json()["threads"]) == 1
    assert len(sync_a.json()["saved_items"]) == 1
    assert sync_a.json()["form_drafts"]["FORM-RMC-073"]["values"]["project_title"] == "AI Campus Assistant"

    # User B registers in a separate client and must see ZERO of User A's data
    client_b = TestClient(web_app.app)
    csrf_b = client_b.get("/api/auth/me").json()["csrf_token"]
    reg_b = client_b.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf_b},
        json={
            "full_name": "Siti Nurhaliza",
            "email": "siti@student.uum.edu.my",
            "role": "student",
            "ptj_code": "CAS",
            "password": "another-strong-passphrase",
        },
    )
    assert reg_b.status_code == 201
    state_b = client_b.get("/api/user/state")
    assert state_b.status_code == 200
    assert state_b.json() == {"threads": [], "saved_items": [], "form_drafts": {}}

    # User A logs out -> session revoked
    out_a = client_a.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_a})
    assert out_a.status_code == 200
    assert client_a.get("/api/auth/me").json()["authenticated"] is False
    assert client_a.get("/api/user/state").status_code == 401

    # User A logs back in -> synced data restored
    csrf_a2 = client_a.get("/api/auth/me").json()["csrf_token"]
    login_a = client_a.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf_a2},
        json={
            "email": "ahmad.faiz@uum.edu.my",
            "password": "strong-university-passphrase",
            "remember_me": True,
        },
    )
    assert login_a.status_code == 200
    restored_a = client_a.get("/api/user/state").json()
    assert restored_a["threads"][0]["title"] == "RMC Grant Query"
    assert restored_a["form_drafts"]["FORM-RMC-073"]["values"]["project_title"] == "AI Campus Assistant"


def test_login_rate_limiting_returns_429(monkeypatch, tmp_path):
    _isolated_users_db(monkeypatch, tmp_path)
    client = TestClient(web_app.app)
    csrf = client.get("/api/auth/me").json()["csrf_token"]

    last_resp = None
    for _ in range(11):
        last_resp = client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": csrf},
            json={"email": "nobody@uum.edu.my", "password": "wrong-password-1234"},
        )
    assert last_resp is not None
    assert last_resp.status_code == 429
    assert last_resp.json()["code"] == "rate_login"
    assert int(last_resp.headers.get("retry-after", "0")) >= 1


def test_auth_errors_carry_a_code_the_page_translates(monkeypatch, tmp_path):
    _isolated_users_db(monkeypatch, tmp_path)
    client = TestClient(web_app.app)
    csrf = client.get("/api/auth/me").json()["csrf_token"]

    bad_login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "nobody@uum.edu.my", "password": "wrong-password-1234"},
    )
    assert bad_login.status_code == 401 and bad_login.json()["code"] == "login_invalid"

    short_pw = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Ahmad Faiz", "email": "a@uum.edu.my", "password": "short"},
    )
    assert short_pw.status_code == 400
    assert short_pw.json()["field"] == "password" and short_pw.json()["code"] == "password_short"

    no_csrf = client.post("/api/auth/login", json={"email": "a@uum.edu.my", "password": "x"})
    assert no_csrf.status_code == 403 and no_csrf.json()["code"] == "csrf"


def test_every_auth_error_code_has_english_and_malay_text():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    server = (root / "src" / "auth.py").read_text() + (root / "web_app.py").read_text()
    codes = set(re.findall(r'code="(\w+)"', server)) | set(re.findall(r'"code": "(\w+)"', server))
    i18n = (root / "static" / "i18n.js").read_text()
    assert len(codes) >= 11
    missing = sorted(c for c in codes if i18n.count(f'"std.srv.{c}":') != 2)
    assert not missing, f"auth error codes without both en and ms text in static/i18n.js: {missing}"
