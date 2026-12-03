import json
import pytest
from ml.paths import MODELS, PROCESSED
from ml.training.specs import SPECS
from backend.app.services import ml_service as ml


@pytest.mark.parametrize("s", SPECS, ids=lambda s: s.id)
def test_card_and_prediction(s):
    c = ml.card(s.id)
    for k in ("train", "validation", "test"):
        assert {"r2", "mae", "mse", "rmse", "mape_pct"} <= set(c["metrics"][k])
    f = {k: r["median"] for k, r in c["ranges"].items()} | {k: v[0] for k, v in c["levels"].items()}
    p = ml.predict(s.id, f, True)
    assert p["low"] <= p["prediction"] <= p["high"] and p["in_domain"]
    total = p["shap"]["base"] + sum(x["shap"] for x in p["shap"]["contributions"])
    assert total == pytest.approx(p["prediction"], rel=.02, abs=.02 * max(1, c["target_stats"]["std"]))


@pytest.mark.parametrize("s", SPECS, ids=lambda s: s.id)
def test_no_group_leakage(s):
    import pandas as pd
    d = pd.read_csv(PROCESSED / f"{s.id}.csv")
    assert set(d._split) == {"train", "validation", "test"}
    if s.group:
        assert d.groupby(s.group)._split.nunique().max() == 1


@pytest.mark.parametrize("s", SPECS, ids=lambda s: s.id)
def test_reported_test_r2_is_reproducible(s):
    import pandas as pd
    from sklearn.metrics import r2_score
    c, b = ml.card(s.id), ml.bundle(s.id)
    d = pd.read_csv(PROCESSED / f"{s.id}.csv"); d = d[d._split == "test"]
    for k in c["categorical"]: d[k] = d[k].fillna("none").astype(str)
    assert r2_score(d[s.target], b["pipeline"].predict(d[b["features"]])) == pytest.approx(c["metrics"]["test"]["r2"], abs=.02)


def test_weak_never_labelled_validated():
    for c in ml.list_cards():
        if c["metrics"]["test"]["r2"] < .4: assert c["status"] == "weak"
        if c["n_test"] < 30: assert c["status"] != "validated_holdout"


def test_out_of_domain_flag():
    c = ml.card("turning_force"); f = {k: r["max"] * 10 + 1 for k, r in c["ranges"].items()}
    assert not ml.predict("turning_force", f)["in_domain"]


def test_missing_features_and_model(tmp_path, monkeypatch):
    with pytest.raises(ValueError): ml.predict("turning_force", {})
    with pytest.raises(ValueError): ml.predict("turning_force", {k: "x" for k in ml.card("turning_force")["ranges"]})
    with pytest.raises(ml.ModelUnavailable): ml.card("nope")
    with pytest.raises(ml.ModelUnavailable): ml.card("../../secret")
    (tmp_path / "turning_force.json").write_text(json.dumps(ml.card("turning_force")), encoding="utf8")
    monkeypatch.setattr(ml, "MODELS", tmp_path)
    with pytest.raises(ml.ModelUnavailable): ml.bundle("turning_force")


def test_wrong_material_flagged(client, admin, body, ref):
    al = next(m for m in ref["materials"] if m["material_class"] == "aluminium")
    d = client.post("/api/estimate", json={**body("conventional_turning"), "material_id": al["id"]}, headers=admin).json()
    assert d["ml"] and all(not m["in_domain"] and any(o["feature"] == "material" for o in m["out_of_domain"]) for m in d["ml"])


def test_processes_without_data_say_so(client, admin):
    ps = {p["id"]: p for p in client.get("/api/processes", headers=admin).json()}
    for k in ("drilling", "compression_moulding", "mixing_blending"):
        assert ps[k]["model_status"] == "insufficient_data" and ps[k]["search_note"]
