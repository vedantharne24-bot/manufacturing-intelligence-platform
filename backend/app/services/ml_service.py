"""Loads registered model cards and pipelines; predicts with interval, out-of-range flags and SHAP."""
import json
import threading
from functools import lru_cache
import joblib
import pandas as pd
from ml.explainability.explain import shap_values
from ml.paths import DOCS, MODELS

_lock = threading.Lock()


class ModelUnavailable(RuntimeError):
    pass


def _db():
    from ..database.session import SessionLocal
    return SessionLocal()


def trained_cards() -> list[dict]:
    """Cards of models trained in the app from uploaded files (kept in the database)."""
    from sqlalchemy import select
    from ..models.tables import TrainedModel
    try:
        with _db() as db:
            return [c for (c,) in db.execute(select(TrainedModel.card).order_by(TrainedModel.created_at))]
    except Exception:              # table not migrated yet: the built-in models still work
        return []


def list_cards() -> list[dict]:
    return [card(p.stem) for p in sorted(MODELS.glob("*.json"))] + trained_cards()


def _read(path, mtime):
    return json.loads(path.read_text(encoding="utf-8"))


_read = lru_cache(64)(_read)


def card(model_id: str) -> dict:
    if not model_id.replace("_", "").isalnum():
        raise ModelUnavailable("Unknown model.")
    p = MODELS / f"{model_id}.json"
    if not p.exists():
        from ..models.tables import TrainedModel
        with _db() as db:
            t = db.get(TrainedModel, model_id)
            if not t:
                raise ModelUnavailable(f"No trained model named '{model_id}'.")
            return t.card
    return _read(p, p.stat().st_mtime)


def _single_thread(b):
    """Predictions are one row at a time: worker threads would cost far more than they save."""
    m = b["pipeline"].named_steps.get("model")
    if m is not None and getattr(m, "n_jobs", None) not in (None, 1):
        m.set_params(n_jobs=1)
    return b


@lru_cache(32)
def _load(path, mtime):
    return _single_thread(joblib.load(path))


@lru_cache(16)
def _load_db(model_id, version):
    import io
    from ..models.tables import TrainedModel
    with _db() as db:
        t = db.get(TrainedModel, model_id)
        if not t:
            raise ModelUnavailable(f"No trained model named '{model_id}'.")
        return _single_thread(joblib.load(io.BytesIO(t.bundle)))


def bundle(model_id, version=None):
    p = MODELS / f"{model_id}.joblib"
    if not p.exists() and not (MODELS / f"{model_id}.json").exists():
        with _lock:
            return _load_db(model_id, version or card(model_id)["version"])
    if not p.exists():
        raise ModelUnavailable(f"The model file for '{model_id}' is missing. Run: python -m ml.training.train {model_id}")
    with _lock:
        return _load(str(p), p.stat().st_mtime)


def catalog() -> dict:
    p = DOCS / "catalog.json"
    if not p.exists():
        return {"datasets": [], "rejected": [], "search_log": {}}
    return _read(p, p.stat().st_mtime)


def _row(c, b, features):
    missing = [f for f in b["features"] if features.get(f) in (None, "")]
    if missing:
        raise ValueError("Missing features: " + ", ".join(missing))
    row = {}
    for f in b["features"]:
        if f in c["numeric"]:
            try:
                row[f] = float(features[f])
            except (TypeError, ValueError):
                raise ValueError(f"{f} must be a number.")
        else:
            row[f] = str(features[f])
    return row


def predict_many(model_id: str, rows: list[dict], c: dict | None = None) -> list[dict]:
    """Predictions for many inputs in one call (the optimiser's population). No SHAP."""
    c = c or card(model_id)
    b = bundle(model_id, c["version"])
    rows = [_row(c, b, r) for r in rows]
    ys = b["pipeline"].predict(pd.DataFrame(rows, columns=b["features"])) if rows else []
    h, nonneg = c["interval"]["half_width"], c.get("kind") in ("time", "power", "energy")
    out = []
    for row, y in zip(rows, ys):
        y = float(y)
        ood = []
        for f, r in c["ranges"].items():
            span = r["max"] - r["min"]
            if row[f] < r["min"] - .02 * span - 1e-9 or row[f] > r["max"] + .02 * span + 1e-9:
                ood.append({"feature": f, "label": c["features"][f], "value": row[f], "min": r["min"], "max": r["max"]})
        for f, lv in c["levels"].items():
            if row[f] not in lv:
                ood.append({"feature": f, "label": c["features"][f], "value": row[f], "allowed": lv})
        low = max(y - h, 0.0) if nonneg and y >= 0 else y - h     # durations, power and energy cannot be negative
        out.append({"model_id": model_id, "prediction": y, "unit": c["unit"], "target": c["target_label"], "low": low, "high": y + h, "interval_level": c["interval"]["level"],
                    "in_domain": not ood, "out_of_domain": ood, "status": c["status"], "algorithm": c["algorithm_label"], "test_r2": c["metrics"]["test"]["r2"], "version": c["version"], "note": c["note"]})
    return out


def predict(model_id: str, features: dict, explain: bool = False, c: dict | None = None) -> dict:
    c = c or card(model_id)
    out = predict_many(model_id, [features], c)[0]
    if explain:
        b = bundle(model_id, c["version"])
        row = _row(c, b, features)
        X = pd.DataFrame([row], columns=b["features"])
        v, feats, base, method = shap_values(b["pipeline"], b["background"], X, c["numeric"], c["categorical"])
        out["shap"] = {"base": base, "method": method, "contributions": sorted(
            ({"feature": f, "label": c["features"][f], "value": row[f], "shap": float(s)} for f, s in zip(feats, v[0])), key=lambda d: -abs(d["shap"]))}
    return out


def planning_predictions(process: str, inputs: dict, derived: dict, material_class: str | None = None) -> list[dict]:
    """Predictions for every registered model whose inputs are known at quoting time."""
    out = []
    for c in list_cards():
        plan = c.get("planning")
        if not plan and c.get("custom") and c["process"] == process:
            from ..processes.registry import PROCESSES
            if process not in PROCESSES:          # a data-driven process: its form fields are the model's own features
                plan = {f: f for f in c["features"]}
        if c["process"] != process or not plan:
            continue
        feats = {}
        for f, src in plan.items():
            if isinstance(src, (list, tuple)):
                v = inputs.get(src[0])
                feats[f] = None if v is None else v * src[1]
            elif src.startswith("@"):
                feats[f] = derived.get(src[1:])
            elif src.startswith("="):
                feats[f] = float(src[1:])
            else:
                feats[f] = inputs.get(src)
        try:
            pr = predict(c["id"], feats)
            if c.get("materials") and material_class not in c["materials"]:
                pr["in_domain"] = False
                pr["out_of_domain"].append({"feature": "material", "label": "Material", "value": material_class, "allowed": [c["material_scope"]]})
            out.append({**pr, "features": feats, "limitations": c["limitations"], "kind": c["kind"]})
        except (ValueError, ModelUnavailable) as e:
            out.append({"model_id": c["id"], "target": c["target_label"], "error": str(e)})
    return out
