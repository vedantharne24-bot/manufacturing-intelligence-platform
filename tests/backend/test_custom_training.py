"""Training a model from an uploaded file: every supported format, the API, and the model it registers."""
import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest

from ml.training import custom


def laser_data(n=160, seed=0):
    """A made-up laser-cutting process: cut speed depends on power, thickness and assist gas."""
    r = np.random.RandomState(seed)
    t = r.uniform(1, 12, n).round(2)
    p = r.choice([1000, 2000, 3000, 4000], n)
    gas = r.choice(["O2", "N2"], n)
    speed = (p / (t * 55)) * np.where(gas == "O2", 1.25, 1.0) * r.normal(1, .04, n)
    return pd.DataFrame({"Run": np.arange(1, n + 1), "Sheet thickness (mm)": t, "Laser power (W)": p, "Assist gas": gas,
                         "Batch": [f"B{i // 8}" for i in range(n)], "Cutting speed (m/min)": speed.round(3)})


def pdf_bytes(df):
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    b = io.BytesIO()
    rows = [["run", "thickness_mm", "power_w", "gas", "speed_m_min"]] + df.iloc[:, [0, 1, 2, 3, 5]].values.tolist()
    SimpleDocTemplate(b, pagesize=A4).build([Paragraph("Laser cutting trials", getSampleStyleSheet()["Title"]), Table(rows)])
    return b.getvalue()


def docx_bytes(df):
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    cell = lambda v: f"<w:tc><w:p><w:r><w:t>{v}</w:t></w:r></w:p></w:tc>"
    rows = "".join("<w:tr>" + "".join(cell(v) for v in r) + "</w:tr>" for r in [list(df.columns), *df.values.tolist()])
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body><w:tbl>{rows}</w:tbl></w:body></w:document>")
    return b.getvalue()


@pytest.mark.parametrize("fmt", ["csv", "semicolon", "xlsx", "json", "pdf", "docx"])
def test_read_every_format(fmt):
    df = laser_data(40)
    if fmt == "csv": name, data = "d.csv", df.to_csv(index=False).encode()
    elif fmt == "semicolon": name, data = "d.txt", df.to_csv(index=False, sep=";").encode()
    elif fmt == "xlsx":
        b = io.BytesIO(); df.to_excel(b, index=False); name, data = "d.xlsx", b.getvalue()
    elif fmt == "json": name, data = "d.json", df.to_json(orient="records").encode()
    elif fmt == "pdf": name, data = "d.pdf", pdf_bytes(df)
    else: name, data = "d.docx", docx_bytes(df)
    t, _ = custom.read_table(name, data)
    assert len(t) == 40
    assert t.shape[1] == (5 if fmt == "pdf" else 6)
    num = [c for c in t.columns if pd.api.types.is_numeric_dtype(t[c])]
    assert len(num) >= 4, (fmt, t.dtypes)
    p = custom.profile(t)
    assert p["suggested_target"] in ("Cutting speed (m/min)", "speed_m_min")
    assert next(c for c in p["columns"] if c["name"].lower() in ("run",))["role"] == "ignore"


def test_rejects_unreadable():
    with pytest.raises(ValueError):
        custom.read_table("x.pdf", b"not a pdf")
    with pytest.raises(ValueError):
        custom.read_table("x.exe", b"MZ")


def test_upload_train_predict_delete(client, admin, viewer):
    df = laser_data()
    f = {"file": ("laser.csv", df.to_csv(index=False).encode(), "text/csv")}
    r = client.post("/api/training/inspect", files=f, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["rows"] == len(df)
    assert client.post("/api/training/inspect", files=f, headers=viewer).status_code == 403

    cfg = {"new_process": "Laser Cutting", "target": "Cutting speed (m/min)", "target_label": "Cutting speed", "unit": "m/min",
           "features": ["Sheet thickness (mm)", "Laser power (W)", "Assist gas"], "group": "Batch"}
    r = client.post("/api/training/train", files=f, data={"config": json.dumps(cfg)}, headers=admin)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["process"] == "laser_cutting" and c["process_name"] == "Laser Cutting" and c["custom"]
    assert c["metrics"]["test"]["r2"] > .8
    assert c["split_method"].startswith("Grouped")
    assert set(c["features"].values()) == set(cfg["features"])

    assert c["id"] in [m["id"] for m in client.get("/api/models", headers=viewer).json()]
    assert client.get(f"/api/models/{c['id']}", headers=viewer).json()["version"] == c["version"]
    feats = {**{k: r["median"] for k, r in c["ranges"].items()}, **{k: v[0] for k, v in c["levels"].items()}}
    p = client.post(f"/api/models/{c['id']}/predict", json={"features": feats}, headers=viewer).json()
    assert p["in_domain"] and p["shap"]["contributions"]
    t = client.get(f"/api/datasets/table/{c['id']}?limit=5", headers=viewer).json()
    assert t["total"] == len(df) and "_split" in t["columns"]
    assert client.get(f"/api/reports/model/{c['id']}.pdf", headers=viewer).status_code == 200

    listed = client.get("/api/training/models", headers=viewer).json()
    assert listed[0]["id"] == c["id"] and listed[0]["process_name"] == "Laser Cutting"
    assert client.delete(f"/api/training/models/{c['id']}", headers=admin).status_code == 204
    assert client.get(f"/api/models/{c['id']}", headers=viewer).status_code == 404


def test_existing_process_and_bad_settings(client, admin):
    df = laser_data(60)
    f = {"file": ("laser.csv", df.to_csv(index=False).encode(), "text/csv")}
    bad = {"process": "", "new_process": "", "target": "Cutting speed (m/min)", "features": ["Laser power (W)"]}
    assert client.post("/api/training/train", files=f, data={"config": json.dumps(bad)}, headers=admin).status_code == 422
    text_target = {**bad, "new_process": "X", "target": "Assist gas"}
    r = client.post("/api/training/train", files=f, data={"config": json.dumps(text_target)}, headers=admin)
    assert r.status_code == 422 and "numbers" in r.json()["detail"]
    ok = {**bad, "process": "welding"}
    r = client.post("/api/training/train", files=f, data={"config": json.dumps(ok)}, headers=admin)
    assert r.status_code == 201 and r.json()["process"] == "welding"
    procs = client.get("/api/processes", headers=admin).json()
    assert r.json()["id"] in [m["id"] for m in next(p for p in procs if p["id"] == "welding")["models"]]
    client.delete(f"/api/training/models/{r.json()['id']}", headers=admin)
