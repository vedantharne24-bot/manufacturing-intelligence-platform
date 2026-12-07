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


def slotting_csv():
    import importlib.util
    from pathlib import Path
    f = Path(__file__).resolve().parents[2] / "data" / "samples" / "slotting" / "make_slotting_dataset.py"
    spec = importlib.util.spec_from_file_location("slotting_gen", f)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.make().to_csv(index=False).encode()


SLOT_X = ["Machine", "Material", "Coolant", "Tool diameter (mm)", "Flutes", "Slot length (mm)", "Slot depth (mm)", "Cutting speed (m/min)", "Feed per tooth (mm)", "Tool wear VB (mm)"]


def procs_now(client, h):
    return {p["id"]: p for p in client.get("/api/processes", headers=h).json()}


def test_new_process_in_estimator(client, admin, ref):
    f = {"file": ("slotting.csv", slotting_csv(), "text/csv")}
    base = {"features": SLOT_X, "group": "Batch"}
    train = lambda **c: client.post("/api/training/train", files=f, data={"config": json.dumps({**base, **c})}, headers=admin)

    # without a time model the process is listed but cannot be estimated
    ra = train(new_process="Slotting", target="Surface roughness Ra (um)", target_label="Surface roughness Ra", unit="um")
    assert ra.status_code == 201, ra.text
    assert train(new_process="Slotting", target="Machining time (s)", kind="time", unit="parsec").status_code == 422
    procs = {p["id"]: p for p in client.get("/api/processes", headers=admin).json()}
    assert procs["slotting"]["data_driven"] and not procs["welding"]["data_driven"]
    mat, mac = ref["materials"][0], ref["machines"][0]
    keys = {x["key"]: x for x in procs["slotting"]["fields"]}
    inputs = {k: x["default"] for k, x in keys.items() if x["default"] is not None}
    job = {"process": "slotting", "material_id": mat["id"], "machine_id": mac["id"], "inputs": inputs}
    r = client.post("/api/estimate", json=job, headers=admin)
    assert r.status_code == 422 and "processing time" in r.text

    # choosing the now-existing process by id, with a time model in minutes and a power model
    t = train(process="slotting", target="Machining time (s)", target_label="Machining time", unit="min", kind="time")
    assert t.status_code == 201 and t.json()["kind"] == "time" and t.json()["to_base"] == 60
    p = train(process="slotting", target="Spindle power (kW)", target_label="Spindle power", unit="kW", kind="power")
    assert p.status_code == 201 and p.json()["process_name"] == "Slotting"
    r = client.post("/api/estimate", json=job, headers=admin)
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["process_name"] == "Slotting" and e["feasible"]
    pred = client.post(f"/api/models/{t.json()['id']}/predict", json={"features": {k: inputs[k] for k in t.json()["features"]}}, headers=admin).json()["prediction"]
    assert abs(e["process_seconds"] - pred * 60) < 1e-6               # minutes were treated as minutes
    pw = next(m for m in e["metrics"] if m["label"] == "Power while processing")["value"]
    assert abs(e["energy"]["active_power_kw"] - pw) < 1e-6
    assert e["cost"]["total"] > 0 and e["time"]["batch_completion_s"] > e["process_seconds"]
    assert {m.get("model_id") for m in e["ml"]} >= {ra.json()["id"], t.json()["id"]} and all("error" not in m for m in e["ml"])
    for path in ("/api/estimate/curve", "/api/estimate/sensitivity", "/api/estimate/machines"):
        assert client.post(path, json=job, headers=admin).status_code == 200, path
    same = [m for m in ref["machines"] if m["process"] == mac["process"]]          # compared with machines of the chosen kind
    assert len(client.post("/api/estimate/machines", json=job, headers=admin).json()) == len(same)
    assert client.post("/api/estimates", json={**job, "name": "slot test"}, headers=admin).status_code == 201
    assert client.post("/api/assistant", json={"question": "Explain the slotting model"}, headers=admin).status_code == 200
    flutes = next(x for x in procs_now(client, admin)["slotting"]["fields"] if x["key"] == "flutes")
    assert flutes["type"] == "integer" and flutes["optimizable"] and flutes["soft_range"] == [2, 4]
    o = client.post("/api/optimize", json={"estimate": job, "objective": "time",
                    "variables": {"cutting_speed_m_min": [1, 10000], "feed_per_tooth_mm": [.001, 5], "flutes": [2, 4]}}, headers=admin)
    assert o.status_code == 200, o.text
    o = o.json()
    rng = {x["key"]: x["soft_range"] for x in procs_now(client, admin)["slotting"]["fields"] if x["soft_range"]}
    for v in o["variables"]:                                    # bounds were cut back to the training data
        assert rng[v["key"]][0] - 1e-9 <= v["low"] <= v["suggested"] <= v["high"] <= rng[v["key"]][1] + 1e-9
    assert float(o["inputs"]["flutes"]).is_integer()
    assert o["feasible"] and o["suggested"]["time"] <= o["current"]["time"] + 1e-9 and "uploaded data" in o["uncertainty"]
    bad_range = client.post("/api/optimize", json={"estimate": job, "variables": {"cutting_speed_m_min": [5000, 9000]}}, headers=admin)
    assert bad_range.status_code == 422 and "trained on" in bad_range.text
    assert client.post("/api/machines", json={**{k: v for k, v in mac.items() if k not in ("id", "is_template")}, "name": "Slotter 1", "process": "slotting"}, headers=admin).status_code == 201
    assert [m["machine"] for m in client.post("/api/estimate/machines", json=job, headers=admin).json()] == ["Slotter 1"]   # once it has its own machine
    bad = client.post("/api/estimate", json={**job, "inputs": {**inputs, "stock_mass_kg": inputs["part_mass_kg"] / 2}}, headers=admin).json()
    assert not bad["feasible"]
    for m in (ra, t, p):
        client.delete(f"/api/training/models/{m.json()['id']}", headers=admin)
    assert "slotting" not in {p["id"] for p in client.get("/api/processes", headers=admin).json()}


def messy_data(n=1500, seed=4):
    """Like a real export: an ID per sample, timestamps, a constant column, a mostly empty one, many operators, gaps."""
    r = np.random.RandomState(seed)
    t = r.uniform(1, 12, n); p = r.choice([1000, 2000, 3000, 4000], n); gas = r.choice(["O2", "N2"], n)
    df = pd.DataFrame({
        "sample_id": [f"S-{r.randint(1e6, 1e7)}-{i}" for i in range(n)],
        "row": np.arange(n),
        "measured_at": pd.date_range("2025-01-01", periods=n, freq="37min").astype(str),
        "plant": "Pune",
        "operator": [f"op{k}" for k in r.randint(0, 150, n)],
        "thickness_mm": t, "power_w": p, "gas": gas,
        "humidity_pct": np.where(r.rand(n) < .8, np.nan, r.uniform(30, 70, n)),
        "speed": p / (t * 55) * np.where(gas == "O2", 1.25, 1.0) * r.normal(1, .04, n),
    })
    df.loc[r.choice(n, 60, replace=False), "thickness_mm"] = np.nan     # gaps in an input
    df.loc[r.choice(n, 40, replace=False), "gas"] = np.nan
    df.loc[r.choice(n, 25, replace=False), "speed"] = np.nan            # rows without the answer
    return df


def test_adapts_to_whatever_columns_are_given(client, admin):
    df = messy_data()
    prof = {c["name"]: c for c in custom.profile(df)["columns"]}
    for c in ("sample_id", "row", "measured_at", "plant", "humidity_pct"):
        assert prof[c]["role"] == "ignore" and prof[c]["reason"], c
    for c in ("operator", "thickness_mm", "power_w", "gas"):
        assert prof[c]["role"] == "feature" and not prof[c]["reason"], c

    f = {"file": ("messy.csv", df.to_csv(index=False).encode(), "text/csv")}
    everything = [c for c in df.columns if c != "speed"]                  # the user ticks every column
    r = client.post("/api/training/train", files=f, data={"config": json.dumps({"new_process": "Messy cutting", "target": "speed", "features": everything})}, headers=admin)
    assert r.status_code == 201, r.text
    c = r.json()
    assert set(c["features"].values()) == {"operator", "thickness_mm", "power_w", "gas"}
    note = c["note"]
    for c_ in ("sample_id", "row", "measured_at", "plant", "humidity_pct"):
        assert f"'{c_}'" in note
    assert "pooled" in note and "filled" in note
    assert c["n_rows"] == len(df) - 25 and c["metrics"]["test"]["r2"] > .8   # only rows without the answer were dropped
    # a prediction with an operator the model never saw still works
    feats = {"operator": "someone new", "thickness_mm": 5, "power_w": 3000, "gas": "N2"}
    p = client.post(f"/api/models/{c['id']}/predict", json={"features": feats}, headers=admin).json()
    assert p["prediction"] > 0 and not p["in_domain"]
    # an identifier can still serve as the group column
    r = client.post("/api/training/train", files=f, data={"config": json.dumps({"new_process": "Messy cutting", "target": "speed", "features": everything, "group": "sample_id"})}, headers=admin)
    assert r.status_code == 201 and r.json()["split_method"].startswith("Grouped")
    only_bad = client.post("/api/training/train", files=f, data={"config": json.dumps({"new_process": "X", "target": "speed", "features": ["sample_id", "plant"]})}, headers=admin)
    assert only_bad.status_code == 422 and "None of the chosen columns" in only_bad.text
    for m in client.get("/api/training/models", headers=admin).json():
        client.delete(f"/api/training/models/{m['id']}", headers=admin)


def test_forgot_to_mark_time_then_relabel(client, admin, viewer, ref):
    csv = slotting_csv()
    assert custom.profile(pd.read_csv(io.BytesIO(csv)))["suggested_target"] == "Machining time (s)"   # the time column is suggested first
    f = {"file": ("slotting.csv", csv, "text/csv")}
    r = client.post("/api/training/train", files=f, data={"config": json.dumps({"new_process": "Broaching test", "target": "Machining time (s)", "features": SLOT_X, "group": "Batch"})}, headers=admin)
    assert r.status_code == 201 and r.json()["kind"] == "quality"                      # trained, but left as "something else"
    mid = r.json()["id"]
    p = next(p for p in client.get("/api/processes", headers=admin).json() if p["id"] == "broaching_test")
    job = {"process": "broaching_test", "material_id": ref["materials"][0]["id"], "machine_id": ref["machines"][0]["id"],
           "inputs": {x["key"]: x["default"] for x in p["fields"] if x["default"] is not None}}
    e = client.post("/api/estimate", json=job, headers=admin)
    assert e.status_code == 422 and "Machining time (s) (something else)" in e.text and "change what one of them measures" in e.text
    assert client.patch(f"/api/training/models/{mid}", json={"kind": "time", "unit": "s"}, headers=viewer).status_code == 403
    assert client.patch(f"/api/training/models/{mid}", json={"kind": "time", "unit": "kg"}, headers=admin).status_code == 422
    r = client.patch(f"/api/training/models/{mid}", json={"kind": "time", "unit": "s"}, headers=admin)
    assert r.status_code == 200 and r.json()["kind"] == "time" and r.json()["to_base"] == 1
    e = client.post("/api/estimate", json=job, headers=admin)
    assert e.status_code == 200 and e.json()["process_seconds"] > 0                    # estimable straight away, no retraining
    assert client.get("/api/training/models", headers=admin).json()[0]["kind"] == "time"
    client.patch(f"/api/training/models/{mid}", json={"kind": "other", "unit": "s"}, headers=admin)
    assert client.post("/api/estimate", json=job, headers=admin).status_code == 422     # and back again
    client.delete(f"/api/training/models/{mid}", headers=admin)
