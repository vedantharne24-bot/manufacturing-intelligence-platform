import io
import pytest
import trimesh
from openpyxl import load_workbook
from pypdf import PdfReader


def test_auth_required(client):
    for u in ("/api/processes", "/api/estimates", "/api/models", "/api/settings", "/api/reports/orders.csv"):
        assert client.get(u).status_code == 401


def test_roles(client, admin, viewer, body):
    assert client.get("/api/auth/me", headers=admin).json()["role"] == "admin"
    assert client.get("/api/auth/me", headers=viewer).json()["role"] == "viewer"
    assert client.post("/api/estimate", json=body("milling"), headers=viewer).status_code == 200
    assert client.post("/api/estimates", json={**body("milling"), "name": "x"}, headers=viewer).status_code == 403
    assert client.put("/api/settings", json={"tariff": 1}, headers=viewer).status_code == 403
    assert client.get("/api/users", headers=viewer).status_code == 403


def test_password_never_exposed(client, admin):
    assert "password" not in client.get("/api/users", headers=admin).text


def test_hash_is_argon2(client, admin):
    from sqlalchemy import select
    from backend.app.database.session import SessionLocal
    from backend.app.models.tables import User
    with SessionLocal() as db:
        assert all(u.password_hash.startswith("$argon2") for u in db.scalars(select(User)))


def test_login_and_throttle(client, admin):
    ok = client.post("/api/auth/login", data={"username": "ADMIN@example.com", "password": "correct-horse-1"})
    assert ok.status_code == 200
    codes = [client.post("/api/auth/login", data={"username": "nobody@example.com", "password": "bad"}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[-1] == 429


def test_first_account_needs_setup_code(client, admin, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from backend.app.core.config import settings
    from backend.app.database.session import Base, get_db
    from backend.app.main import app
    e = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool); Base.metadata.create_all(e)
    S = sessionmaker(e, expire_on_commit=False)

    def fresh():
        with S() as s:
            yield s
    app.dependency_overrides[get_db] = fresh
    monkeypatch.setattr(settings, "setup_code", "open-sesame-123")
    try:
        u = {"email": "first@example.com", "name": "F", "password": "0123456789"}
        assert client.post("/api/auth/register", json=u).status_code == 403
        assert client.post("/api/auth/register", json={**u, "setup_code": "wrong"}).status_code == 403
        assert client.post("/api/auth/register", json={**u, "setup_code": "open-sesame-123"}).json()["user"]["role"] == "admin"
        assert client.post("/api/auth/register", json={**u, "email": "second@example.com"}).json()["user"]["role"] == "viewer"
    finally:
        app.dependency_overrides.clear()


def test_host_database_addresses():
    from backend.app.core.config import Settings
    assert Settings(database_url="postgres://u:p@h/d").database_url == "postgresql+psycopg://u:p@h/d"
    assert Settings(database_url="postgresql://u:p@h/d").database_url == "postgresql+psycopg://u:p@h/d"


def test_friends_can_save_but_not_delete_each_others_work(client, admin, body, monkeypatch):
    from backend.app.core.config import settings
    monkeypatch.setattr(settings, "default_role", "engineer")
    H = []
    for n in ("fa", "fb"):
        r = client.post("/api/auth/register", json={"email": n + "@example.com", "name": n, "password": "0123456789"}).json()
        assert r["user"]["role"] == "engineer"; H.append({"Authorization": "Bearer " + r["access_token"]})
    i = client.post("/api/estimates", json={**body("milling"), "name": "mine"}, headers=H[0]).json()["id"]
    assert client.delete(f"/api/estimates/{i}", headers=H[1]).status_code == 403
    assert client.delete(f"/api/estimates/{i}", headers=H[0]).status_code == 204


def test_generated_keys(client, monkeypatch, caplog):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.core import keys
    from backend.app.core.config import settings
    from backend.app.database.session import Base
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    for k, v in {"secret_key": "", "setup_code": "", "environment": "production"}.items(): monkeypatch.setattr(settings, k, v)
    with sessionmaker(e)() as db:
        keys.ensure_keys(db); a = settings.secret_key, settings.setup_code
        settings.secret_key = settings.setup_code = ""
        keys.ensure_keys(db)                       # a second instance must agree
        assert (settings.secret_key, settings.setup_code) == a and len(a[0]) >= 48 and len(a[1]) == 23
    assert a[1] in caplog.text and a[0] not in caplog.text


def test_settings_api_never_exposes_signing_key(client, admin):
    assert "signing_key" not in client.get("/api/settings", headers=admin).text


def test_pasted_setup_code_is_cleaned():
    from backend.app.core.security import clean_code
    c = "1a2b3-4c5d6-7e8f9-0a1b2"
    assert clean_code(c) == clean_code("Your setup code:  " + c + chr(10)) == clean_code(c.upper() + " ") == c
    assert clean_code(" open-sesame-123 ") == "open-sesame-123"


def test_bad_token(client): assert client.get("/api/auth/me", headers={"Authorization": "Bearer abc"}).status_code == 401
def test_duplicate_email(client, admin): assert client.post("/api/auth/register", json={"email": "ADMIN@example.com", "name": "x", "password": "0123456789"}).status_code == 409
def test_short_password(client): assert client.post("/api/auth/register", json={"email": "n@example.com", "name": "x", "password": "short"}).status_code == 422


def test_admin_cannot_lock_self_out(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()["id"]
    assert client.patch(f"/api/users/{me}", json={"role": "viewer"}, headers=admin).status_code == 400


@pytest.mark.parametrize("path,new", [("materials", {"name": "Test alloy", "material_class": "steel", "density": 7800, "price": 50}), ("machines", {"name": "Test lathe", "process": "conventional_turning", "power_kw": 5})])
def test_crud(client, admin, path, new):
    r = client.post(f"/api/{path}", json=new, headers=admin); assert r.status_code == 201
    i = r.json()["id"]
    assert client.post(f"/api/{path}", json=new, headers=admin).status_code == 409
    assert client.put(f"/api/{path}/{i}", json={**new, "name": new["name"] + " 2"}, headers=admin).json()["name"].endswith("2")
    assert client.delete(f"/api/{path}/{i}", headers=admin).status_code == 204
    assert client.delete(f"/api/{path}/{i}", headers=admin).status_code == 404


def test_material_without_properties_gives_clear_error(client, admin, body):
    i = client.post("/api/materials", json={"name": "Bare steel", "material_class": "steel", "density": 7800, "price": 50}, headers=admin).json()["id"]
    r = client.post("/api/estimate", json={**body("milling"), "material_id": i}, headers=admin)
    assert r.status_code == 422 and "kc11" in r.text
    client.delete(f"/api/materials/{i}", headers=admin)


@pytest.fixture(scope="module")
def est(client, admin, body):
    return [client.post("/api/estimates", json={**body(p), "name": f"=Est {p}"}, headers=admin).json() for p in ("milling", "welding")]


def test_settings_change_cost(client, admin, body):
    a = client.post("/api/estimate", json=body("milling"), headers=admin).json()["energy"]["cost"]
    old = client.get("/api/settings", headers=admin).json()["tariff"]
    client.put("/api/settings", json={"tariff": old * 2}, headers=admin)
    assert client.post("/api/estimate", json=body("milling"), headers=admin).json()["energy"]["cost"] == pytest.approx(2 * a)
    client.put("/api/settings", json={"tariff": old}, headers=admin)


def test_estimate_persists(client, admin, est):
    g = client.get(f"/api/estimates/{est[0]['id']}", headers=admin).json()
    assert g["result"]["cost"]["total"] == est[0]["result"]["cost"]["total"]
    assert client.get("/api/estimates/99999", headers=admin).status_code == 404


def test_order_lifecycle_and_analytics(client, admin, est):
    assert client.get("/api/analytics", headers=admin).json()["orders"] == 0
    o = client.post("/api/orders", json={"title": "Bracket", "process": "milling", "quantity": 250, "estimate_id": est[0]["id"], "due_date": "2027-01-15"}, headers=admin).json()
    assert o["est_cost"] > 0 and o["est_time_s"] > 0
    assert client.post("/api/orders", json={"title": "x", "process": "welding", "quantity": 1, "estimate_id": est[0]["id"]}, headers=admin).status_code == 422
    u = client.patch(f"/api/orders/{o['id']}", json={"status": "completed", "act_time_s": o["est_time_s"] * 1.1, "act_cost": 9000, "act_kwh": 30}, headers=admin).json()
    assert u["completed_at"] and len(u["history"]) >= 5
    a = client.get("/api/analytics", headers=admin).json()
    assert a["orders"] == 1 and a["total_cost"] == 9000 and a["total_kwh"] == 30 and a["efficiency"] == pytest.approx(1 / 1.1) and a["most_expensive_process"] == "Milling"
    assert len(client.get("/api/orders?q=brack&status=completed&process=milling", headers=admin).json()) == 1
    assert client.get("/api/orders?sort=password", headers=admin).status_code == 422
    csv = client.get("/api/reports/orders.csv", headers=admin).text
    assert "Bracket" in csv
    assert client.delete(f"/api/orders/{o['id']}", headers=admin).status_code == 204


def text(b): return "".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)


def test_pdf_matches_record(client, admin, est):
    t = text(client.get(f"/api/reports/estimate/{est[0]['id']}.pdf", headers=admin).content)
    assert f"{est[0]['result']['cost']['per_component']:,.2f}" in t and "Milling" in t and "limitations" in t
    t = text(client.get(f"/api/reports/comparison.pdf?ids={est[0]['id']},{est[1]['id']}", headers=admin).content); assert "Welding" in t
    t = text(client.get("/api/reports/model/welding_arc_time.pdf", headers=admin).content); assert "RMSE" in t
    assert client.get(f"/api/reports/comparison.pdf?ids={est[0]['id']}", headers=admin).status_code == 422


def test_xlsx(client, admin, est):
    wb = load_workbook(io.BytesIO(client.get(f"/api/reports/estimate/{est[0]['id']}.xlsx", headers=admin).content))
    assert wb["Summary"]["B2"].value.startswith("'="), "formula injection must be neutralised"
    vals = [r[1].value for r in wb["Cost"].iter_rows(min_row=2, max_row=12)]
    assert sum(vals) == pytest.approx(est[0]["result"]["cost"]["total"])
    assert load_workbook(io.BytesIO(client.get("/api/reports/energy.xlsx", headers=admin).content)).sheetnames == ["Estimates", "Orders"]


@pytest.mark.parametrize("obj", ["cost", "time", "energy"])
def test_optimiser_improves_and_respects_limits(client, admin, body, obj):
    r = client.post("/api/optimize", json={"estimate": body("conventional_turning"), "objective": obj}, headers=admin).json()
    assert r["feasible"] and r["suggested"][obj] <= r["current"][obj] * 1.000001 and all(c["satisfied"] for c in r["constraints"])
    for v in r["variables"]: assert v["low"] - 1e-9 <= v["suggested"] <= v["high"] + 1e-9


def test_optimiser_roughness_constraint(client, admin, body):
    r = client.post("/api/optimize", json={"estimate": body("conventional_turning"), "objective": "time", "max_roughness_um": 1.0}, headers=admin).json()
    assert next(c for c in r["constraints"] if c["name"].startswith("Ideal"))["value"] <= 1.0001


def test_optimiser_bad_bounds(client, admin, body):
    for v in ({"feed_rate": [.3, .1]}, {"passes": [1, 3]}):
        assert client.post("/api/optimize", json={"estimate": body("conventional_turning"), "variables": v}, headers=admin).status_code == 422
    assert client.post("/api/optimize", json={"estimate": body("mixing_blending")}, headers=admin).status_code == 422


@pytest.mark.parametrize("q,i", [("Why is this expensive?", "cost"), ("which machine is cheaper?", "machine"), ("reduce processing time", "time"), ("why is electricity high", "energy"), ("what if batch quantity rises", "batch"), ("explain shap", "shap"), ("compare the last two", "compare"), ("how accurate is the model", "reliability"), ("tell me a joke", None)])
def test_assistant_grounded(client, admin, est, q, i):
    r = client.post("/api/assistant", json={"question": q, "estimate_id": est[1]["id"]}, headers=admin).json()
    assert r["intent"] == i and r["text"]
    if i == "cost": assert f"{est[1]['result']['cost']['per_component']:,.2f}" in r["text"][0]


def test_cad_planar_share():
    from backend.app.services.cad import load
    assert load("t.stl", trimesh.creation.box((1, 2, 3)).export(file_type="stl"))[1]["planar_area_share"] == pytest.approx(1)
    assert load("s.stl", trimesh.creation.icosphere(subdivisions=3).export(file_type="stl"))[1]["planar_area_share"] < .05
    cyl = load("c.stl", trimesh.creation.cylinder(radius=5, height=20, sections=96).export(file_type="stl"))[1]
    assert cyl["planar_area_share"] == pytest.approx(5 / 25, abs=.01)        # two end faces of 2 pi r (r + h)
    ann = load("a.stl", trimesh.creation.annulus(5, 10, 4).export(file_type="stl"))[1]
    assert ann["through_hole_estimate"] == 1


def test_cad_step_units(client, admin):
    """A 10 mm STEP cube must come back as 10 mm, not metres."""
    from pathlib import Path
    g = client.post("/api/cad", files={"file": ("cube.step", (Path(__file__).parents[1] / "fixtures" / "cube10.step").read_bytes())}, headers=admin)
    assert g.status_code == 201, g.text
    assert g.json()["geometry"]["bbox_mm"] == pytest.approx([10, 10, 10], rel=1e-3) and g.json()["geometry"]["volume_cm3"] == pytest.approx(1, rel=1e-3)


def test_cad_stl_box(client, admin):
    b = trimesh.creation.box((10, 20, 30)).export(file_type="stl")
    r = client.post("/api/cad", files={"file": ("box.stl", b)}, headers=admin); assert r.status_code == 201, r.text
    g = r.json()["geometry"]
    assert g["volume_cm3"] == pytest.approx(6) and g["area_cm2"] == pytest.approx(22) and g["bbox_mm"] == pytest.approx([10, 20, 30]) and g["watertight"]
    assert client.get(f"/api/cad/{r.json()['id']}/mesh", headers=admin).content
    assert client.delete(f"/api/cad/{r.json()['id']}", headers=admin).status_code == 204


@pytest.mark.parametrize("name,data", [("x.exe", b"MZ"), ("x.stl", b"hello"), ("x.step", b"not step"), ("x.stl", b"")])
def test_cad_rejects(client, admin, name, data):
    assert client.post("/api/cad", files={"file": (name, data)}, headers=admin).status_code == 422


def test_dataset_table(client, admin):
    r = client.get("/api/datasets/table/turning_force?limit=5", headers=admin).json()
    assert r["total"] > 50 and len(r["rows"]) == 5 and "_split" in r["columns"]
    assert client.get("/api/datasets/table/none", headers=admin).status_code == 404


def test_migrations_match_models(client):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from backend.app.database.session import Base, engine
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
