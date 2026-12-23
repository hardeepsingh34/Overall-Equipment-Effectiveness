import pytest
from pydantic import ValidationError

from app.models import Dashboard
from app.schemas.layout import Layout
from app.services.auth_service import AuthService
from app.services.default_layouts import machine_layout, overview_layout

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def layout(*components):
    return {"columns": 24, "rows": 14, "components": [
        {"id": f"c{n}", "type": kind, "x": 0, "y": 0, "w": 4, "h": 2, "props": props}
        for n, (kind, props) in enumerate(components)]}


def test_default_layouts_are_valid():
    for default in (machine_layout(), overview_layout([1, 2, 3, 4, 5])):
        Layout.model_validate(default)


@pytest.mark.parametrize("change", [
    {"x": 21}, {"w": 0}, {"type": "script"}, {"props": {}}, {"props": {"field": "password"}},
    {"props": {"field": "oee", "style": {"text": "url(x)"}}}, {"props": {"field": "oee", "html": "x"}},
    {"type": "line", "props": {"field": "run_sec"}}, {"type": "pie", "props": {}},
    {"type": "reasons", "props": {"kind": "time"}}, {"type": "reasons", "props": {"kind": "4m"}},
    {"type": "tag", "props": {"address": "DB1.DBW0", "data_type": "REAL"}}])
def test_bad_layouts_are_refused(change):
    bad = layout(("value", {"field": "oee"}))
    bad["components"][0].update(change)
    with pytest.raises(ValidationError):
        Layout.model_validate(bad)


def test_charts_are_accepted():
    Layout.model_validate(layout(("line", {"field": "oee", "colour": "#257de0"}), ("pie", {"kind": "time"}),
                                 ("pie", {"kind": "category"}), ("reasons", {"kind": "loss"})))


def test_layout_is_tidied():
    result = Layout.model_validate(layout(
        ("tag", {"address": " db5.dbd4 ", "data_type": "REAL"}),
        ("value", {"field": "oee", "colours": {"limits": [[0.8, "#ffff00"], [0.5, "red"]], "above": "green"}}))).as_json()
    assert result["components"][0]["props"]["address"] == "DB5.DBD4"
    assert result["components"][1]["props"]["colours"]["limits"] == [[0.5, "red"], [0.8, "#ffff00"]]


@pytest.fixture
def admin(client, session):
    AuthService(session).create_admin("admin", "a password")
    session.add(Dashboard(slug="1", name="LED 1"))
    session.commit()
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    return client


def shown(client):
    return client.get("/api/displays/1").json()


@pytest.mark.database
def test_draft_publish_and_restore(admin):
    api, original = "/api/displays/1", shown(admin)
    editor = admin.get(f"{api}/editor").json()
    assert editor["layout"] == editor["default_layout"] and not editor["has_draft"]
    assert admin.post(f"{api}/publish", json={"base": editor["base"]}).status_code == 409  # nothing to publish

    first = layout(("text", {"text": "One"}))
    saved = admin.put(f"{api}/draft", json={"layout": first, "base": editor["base"]}).json()
    assert saved["has_draft"] and shown(admin) == original  # the LED does not change yet
    # A second window that still has the old layout cannot overwrite this one.
    stale = admin.put(f"{api}/draft", json={"layout": layout(), "base": editor["base"]})
    assert stale.status_code == 409 and "another window" in stale.json()["detail"]
    assert admin.post(f"{api}/publish", json={"base": editor["base"]}).status_code == 409

    published = admin.post(f"{api}/publish", json={"base": saved["base"]}).json()
    assert not published["has_draft"] and shown(admin)["layout"] == first
    assert [(v["version"], v["status"], v["created_by"]) for v in published["versions"]] == [(1, "published", "admin")]

    second = admin.put(f"{api}/draft", json={"layout": layout(), "base": published["base"]}).json()
    assert admin.delete(f"{api}/draft").json()["layout"] == first
    second = admin.put(f"{api}/draft", json={"layout": layout(), "base": published["base"]}).json()
    after = admin.post(f"{api}/publish", json={"base": second["base"]}).json()
    assert [(v["version"], v["status"]) for v in after["versions"]] == [(2, "published"), (1, "archived")]
    assert admin.get(f"{api}/versions/1").json() == first
    assert admin.get(f"{api}/versions/9").status_code == 404


@pytest.mark.database
def test_old_versions_are_limited(admin):
    base = admin.get("/api/displays/1/editor").json()["base"]
    for n in range(24):
        saved = admin.put("/api/displays/1/draft", json={"layout": layout(("text", {"text": str(n)})), "base": base}).json()
        done = admin.post("/api/displays/1/publish", json={"base": saved["base"]}).json()
        base = done["base"]
    assert done["versions"][0]["version"] == 24 and 20 <= len(done["versions"]) <= 22


@pytest.mark.database
def test_images(admin):
    assert admin.post("/api/images?name=x", content=b"<svg onload=alert(1)>").status_code == 400
    assert admin.post("/api/images?name=x", content=PNG + b"0" * 2_000_000).status_code == 400
    image = admin.post("/api/images?name=logo.png", content=PNG).json()["id"]
    spare = admin.post("/api/images?name=spare.png", content=PNG).json()["id"]
    base = admin.get("/api/displays/1/editor").json()["base"]
    admin.put("/api/displays/1/draft", json={"layout": layout(("image", {"image": image})), "base": base})
    assert admin.delete(f"/api/images/{image}").status_code == 409
    assert admin.delete(f"/api/images/{spare}").status_code == 204
    admin.cookies.clear()
    picture = admin.get(f"/api/images/{image}")
    assert picture.content == PNG and picture.headers["content-type"] == "image/png"
    assert admin.post("/api/images", content=PNG).status_code == 401
    assert admin.get("/api/displays/1/editor").status_code == 401
    assert admin.put("/api/displays/1/draft", json={"layout": layout(), "base": base}).status_code == 401
