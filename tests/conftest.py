import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = ROOT / "var" / "test"
TMP.mkdir(parents=True, exist_ok=True)
for f in TMP.glob("t.db*"):
    f.unlink()
os.environ["MIP_DATABASE_URL"] = os.environ.get("MIP_TEST_DATABASE_URL", f"sqlite:///{(TMP / 't.db').as_posix()}")
os.environ["MIP_STORAGE_DIR"] = str(TMP)

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.processes.registry import PROCESSES


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin(client):
    r = client.post("/api/auth/register", json={"email": "admin@example.com", "name": "Admin", "password": "correct-horse-1"})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def viewer(client, admin):
    r = client.post("/api/auth/register", json={"email": "viewer@example.com", "name": "V", "password": "correct-horse-2"})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def ref(client, admin):
    return {"materials": client.get("/api/materials", headers=admin).json(), "machines": client.get("/api/machines", headers=admin).json()}


def defaults(pid):
    return {f.key: f.default for f in PROCESSES[pid].fields if f.default is not None}


@pytest.fixture(scope="session")
def body(ref):
    def make(pid, **over):
        p = PROCESSES[pid]
        mat = min((m for m in ref["materials"] if m["material_class"] in p.material_classes), key=lambda m: p.material_classes.index(m["material_class"]))
        mac = next(m for m in ref["machines"] if m["process"] == pid)
        return {"process": pid, "material_id": mat["id"], "machine_id": mac["id"], "inputs": {**defaults(pid), **over}}
    return make
