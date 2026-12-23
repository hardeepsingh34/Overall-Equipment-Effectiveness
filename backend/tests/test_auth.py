import pytest

from app.core.security import LoginLimiter
from app.models import User
from app.services.auth_service import AuthService

pytestmark = pytest.mark.database
PASSWORD = "correct horse"


@pytest.fixture
def admin(session):
    return AuthService(session).create_admin("Admin", PASSWORD)


def login(client, password=PASSWORD, username="admin"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_login_and_logout(client, admin):
    assert client.get("/api/auth/me").status_code == 401
    response = login(client, username=" ADMIN ")
    assert response.json() == {"id": admin.id, "username": "admin", "role": "admin"}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_details_give_the_same_answer(client, admin):
    wrong_password, no_user = login(client, "nope"), login(client, username="ghost")
    assert wrong_password.status_code == no_user.status_code == 401
    assert wrong_password.json() == no_user.json()


def test_repeated_failures_are_blocked(client, admin):
    for _ in range(5):
        login(client, "nope")
    assert login(client).status_code == 429


def test_block_ends_after_a_while():
    now = [0]
    limiter = LoginLimiter(2, 60, lambda: now[0])
    limiter.failed(("ip", "a")), limiter.failed(("ip", "a"))
    assert limiter.is_blocked(("ip", "a")) and not limiter.is_blocked(("ip", "b"))
    now[0] = 61
    assert not limiter.is_blocked(("ip", "a"))


def test_tampered_token_is_rejected(client, admin):
    login(client)
    token = client.cookies["oee_session"]
    client.cookies.clear()
    client.cookies.set("oee_session", token[:-6] + "AAAAAA")
    assert client.get("/api/auth/me").status_code == 401


def test_changing_password_signs_out_other_devices(client, admin):
    login(client)
    old = client.cookies["oee_session"]
    change = lambda current, new: client.post(
        "/api/auth/password", json={"current_password": current, "new_password": new})
    assert change("nope", "new password").status_code == 400
    assert change(PASSWORD, "short").status_code == 422
    assert change(PASSWORD, "new password").status_code == 204
    assert client.get("/api/auth/me").status_code == 200
    client.cookies.clear()
    client.cookies.set("oee_session", old)
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.clear()
    assert login(client).status_code == 401
    assert login(client, "new password").status_code == 200


def test_status_is_for_admins_only(client, session, admin):
    assert client.get("/api/system/status").status_code == 401
    login(client)
    body = client.get("/api/system/status").json()
    assert body["schema_current"] is True and body["plc_count"] == 0
    session.get(User, admin.id).role = "operator"
    session.commit()
    assert client.get("/api/system/status").status_code == 403


def test_disabled_user_is_signed_out(client, session, admin):
    login(client)
    session.get(User, admin.id).is_active = False
    session.commit()
    assert client.get("/api/auth/me").status_code == 401
    assert login(client).status_code == 401
