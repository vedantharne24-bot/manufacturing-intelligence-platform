"""Train, tune, evaluate and register every model.   python -m ml.training.train [model_id ...]

Protocol (leakage controls):
 1. Split by group into train / validation / test (about 64 / 16 / 20 %). Test is untouched until step 5.
 2. All preprocessing lives inside the sklearn Pipeline, so it is fitted on training folds only.
 3. Screen candidates by grouped CV on train, then tune the best three with Optuna (same CV).
 4. Choose the winner by cross-validated RMSE on train (ties broken by validation RMSE).
 5. Refit on train + validation and score the test set once.
"""
import json
import platform
import sys
import time
import warnings
from datetime import datetime, timezone

import joblib
import numpy as np
import optuna
import sklearn
from catboost import CatBoostRegressor
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, KFold, ShuffleSplit, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVR
from xgboost import XGBRegressor

from ml.data_ingestion.builders import BUILDERS
from ml.data_ingestion.catalog import DATASETS
from ml.explainability.explain import explain_dataset
from ml.paths import MODELS, PROCESSED, REGISTRY
from ml.training.specs import SPECS, ModelSpec

warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)
SEED = 42
SCALED = {"linear", "ridge", "svr"}
LABELS = {"linear": "Linear Regression", "ridge": "Ridge Regression", "svr": "Support Vector Regression", "random_forest": "Random Forest",
          "extra_trees": "Extra Trees", "gradient_boosting": "Gradient Boosting", "xgboost": "XGBoost", "catboost": "CatBoost"}
DEFAULTS = {"linear": {}, "ridge": {"alpha": 1.0}, "svr": {"C": 1.0, "epsilon": 0.1, "gamma": "scale"}, "random_forest": {"n_estimators": 250},
            "extra_trees": {"n_estimators": 250}, "gradient_boosting": {}, "xgboost": {"n_estimators": 250, "learning_rate": .07, "max_depth": 4},
            "catboost": {"iterations": 300, "depth": 4, "learning_rate": .07}}


def estimator(name, p):
    if name == "linear": return LinearRegression()
    if name == "ridge": return Ridge(**p)
    if name == "svr": return TransformedTargetRegressor(SVR(**p), transformer=StandardScaler())
    if name == "random_forest": return RandomForestRegressor(random_state=SEED, n_jobs=4, **p)
    if name == "extra_trees": return ExtraTreesRegressor(random_state=SEED, n_jobs=4, **p)
    if name == "gradient_boosting": return GradientBoostingRegressor(random_state=SEED, **p)
    if name == "xgboost": return XGBRegressor(random_state=SEED, n_jobs=4, **p)
    if name == "catboost": return CatBoostRegressor(random_seed=SEED, verbose=0, allow_writing_files=False, thread_count=4, **p)
    raise KeyError(name)


def space(t, name):
    if name == "ridge": return {"alpha": t.suggest_float("alpha", 1e-3, 100, log=True)}
    if name == "svr":
        return {"C": t.suggest_float("C", .1, 100, log=True), "epsilon": t.suggest_float("epsilon", 1e-3, .3, log=True), "gamma": t.suggest_float("gamma", 1e-2, 2, log=True)}
    if name in ("random_forest", "extra_trees"):
        return {"n_estimators": t.suggest_int("n_estimators", 100, 300, step=50), "max_depth": t.suggest_int("max_depth", 3, 16),
                "min_samples_leaf": t.suggest_int("min_samples_leaf", 1, 8), "max_features": t.suggest_float("max_features", .4, 1.0)}
    if name == "gradient_boosting":
        return {"n_estimators": t.suggest_int("n_estimators", 60, 400, step=20), "max_depth": t.suggest_int("max_depth", 2, 5),
                "learning_rate": t.suggest_float("learning_rate", .02, .2, log=True), "subsample": t.suggest_float("subsample", .6, 1), "min_samples_leaf": t.suggest_int("min_samples_leaf", 1, 8)}
    if name == "xgboost":
        return {"n_estimators": t.suggest_int("n_estimators", 60, 400, step=20), "max_depth": t.suggest_int("max_depth", 2, 7), "learning_rate": t.suggest_float("learning_rate", .02, .2, log=True),
                "subsample": t.suggest_float("subsample", .6, 1), "colsample_bytree": t.suggest_float("colsample_bytree", .6, 1), "reg_lambda": t.suggest_float("reg_lambda", .1, 10, log=True)}
    if name == "catboost":
        return {"iterations": t.suggest_int("iterations", 100, 500, step=50), "depth": t.suggest_int("depth", 2, 6), "learning_rate": t.suggest_float("learning_rate", .02, .2, log=True), "l2_leaf_reg": t.suggest_float("l2_leaf_reg", 1, 10)}
    return {}


def pipeline(spec: ModelSpec, name, params):
    pre = ColumnTransformer([("num", StandardScaler() if name in SCALED else "passthrough", list(spec.num)),
                             ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), list(spec.cat))], verbose_feature_names_out=False)
    return Pipeline([("pre", pre), ("model", estimator(name, params))])


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    mse = mean_squared_error(y, p)
    out = {"n": len(y), "r2": r2_score(y, p), "mae": mean_absolute_error(y, p), "mse": mse, "rmse": mse ** .5}
    # MAPE only where the target stays well away from zero.
    out["mape_pct"] = float(np.mean(np.abs((y - p) / y)) * 100) if np.min(np.abs(y)) > .05 * np.mean(np.abs(y)) else None
    return {k: (None if v is None else float(v)) for k, v in out.items()}


def split(df, spec):
    """Grouped shuffle split; for sets with few groups the proportions are approximate."""
    g = df[spec.group] if spec.group else None
    S = GroupShuffleSplit if spec.group else ShuffleSplit
    dev, test = next(S(1, test_size=.2, random_state=SEED).split(df, groups=g))
    gd = g.iloc[dev] if spec.group else None
    tr, va = next(S(1, test_size=.2, random_state=SEED + 1).split(df.iloc[dev], groups=gd))
    return dev[tr], dev[va], test


def train_one(spec: ModelSpec, trials=20):
    t0 = time.time()
    df = BUILDERS[spec.builder]()
    raw_n = len(df)
    feats = list(spec.num) + list(spec.cat)
    df = df.dropna(subset=feats + [spec.target]).reset_index(drop=True)
    dup = int(df[feats + [spec.target]].duplicated().sum())
    tr, va, te = split(df, spec)
    X, y = df[feats], df[spec.target]
    g = df[spec.group] if spec.group else None
    n_splits = min(5, g.iloc[tr].nunique()) if spec.group else 5
    cv = GroupKFold(n_splits) if spec.group else KFold(5, shuffle=True, random_state=SEED)
    folds = list(cv.split(X.iloc[tr], y.iloc[tr], g.iloc[tr] if spec.group else None))

    def cv_rmse(name, params):
        e = []
        for a, b in folds:
            m = pipeline(spec, name, params).fit(X.iloc[tr].iloc[a], y.iloc[tr].iloc[a])
            e.append(mean_squared_error(y.iloc[tr].iloc[b], m.predict(X.iloc[tr].iloc[b])) ** .5)
        return float(np.mean(e)), float(np.std(e))

    n = len(tr)
    if n < 120: cands = ["linear", "ridge", "svr", "random_forest", "extra_trees", "gradient_boosting"]
    elif n < 2000: cands = ["ridge", "svr", "random_forest", "extra_trees", "gradient_boosting", "xgboost", "catboost"]
    else: cands = ["ridge", "random_forest", "extra_trees", "xgboost", "catboost"]  # SVR and sklearn GB scale poorly here
    screen = {c: cv_rmse(c, DEFAULTS[c]) for c in cands}
    best = {c: DEFAULTS[c] for c in cands}
    tuned = [c for c in sorted(cands, key=lambda c: screen[c][0]) if c != "linear"][:3]
    for c in tuned:
        st = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=SEED))
        st.optimize(lambda t: cv_rmse(c, space(t, c))[0], n_trials=trials if n < 2000 else 8)
        if st.best_value < screen[c][0]:
            best[c] = st.best_params
    comparison = []
    for c in cands:
        s = time.time()
        m = pipeline(spec, c, best[c]).fit(X.iloc[tr], y.iloc[tr])
        fit_s = time.time() - s
        r = cv_rmse(c, best[c])
        comparison.append({"algorithm": c, "label": LABELS[c], "tuned": c in tuned, "cv_rmse": r[0], "cv_rmse_std": r[1], "fit_seconds": round(fit_s, 3),
                           "train": metrics(y.iloc[tr], m.predict(X.iloc[tr])), "validation": metrics(y.iloc[va], m.predict(X.iloc[va])), "params": best[c]})
    comparison.sort(key=lambda r: (r["cv_rmse"], r["validation"]["rmse"]))
    win = comparison[0]["algorithm"]
    dev = np.concatenate([tr, va])
    final = pipeline(spec, win, best[win]).fit(X.iloc[dev], y.iloc[dev])
    pred = final.predict(X.iloc[te])
    test = metrics(y.iloc[te], pred)
    base = metrics(y.iloc[te], DummyRegressor().fit(X.iloc[dev], y.iloc[dev]).predict(X.iloc[te]))
    # 90 % half-width from out-of-fold residuals of the development set.
    dcv = GroupKFold(min(5, g.iloc[dev].nunique())) if spec.group else KFold(5, shuffle=True, random_state=SEED)
    oof = cross_val_predict(pipeline(spec, win, best[win]), X.iloc[dev], y.iloc[dev], cv=dcv, groups=g.iloc[dev] if spec.group else None)
    ares = np.sort(np.abs(y.iloc[dev].values - oof))
    half = float(ares[min(len(ares) - 1, int(np.ceil(.9 * (len(ares) + 1))) - 1)])
    cover = float(np.mean(np.abs(y.iloc[te].values - pred) <= half))
    # 95 % bootstrap interval of test R2: small test sets must not look more certain than they are.
    rng, yt, r2s = np.random.RandomState(SEED), y.iloc[te].values, []
    for _ in range(1000):
        i = rng.randint(0, len(te), len(te))
        if np.ptp(yt[i]) > 0:
            r2s.append(r2_score(yt[i], pred[i]))
    r2_ci = [float(np.percentile(r2s, 2.5)), float(np.percentile(r2s, 97.5))]
    if test["r2"] < .4: status = "weak"
    elif spec.caveat: status = spec.caveat
    elif len(te) < 30: status = "small_sample"
    elif test["r2"] >= .7 and r2_ci[0] >= .5: status = "validated_holdout"
    else: status = "moderate"
    now = datetime.now(timezone.utc)
    version = now.strftime("%Y%m%d.%H%M%S")
    exp = explain_dataset(final, X.iloc[dev], X, spec, SEED)
    ds = DATASETS[spec.dataset]
    q1, q3 = y.quantile(.25), y.quantile(.75)
    sample = np.random.RandomState(SEED).permutation(len(te))[:600]
    card = {
        "id": spec.id, "process": spec.process, "target": spec.target, "target_label": spec.target_label, "unit": spec.unit, "kind": spec.kind, "note": spec.note,
        "status": status, "version": version, "trained_at": now.isoformat(), "algorithm": win, "algorithm_label": LABELS[win], "hyperparameters": best[win],
        "dataset": spec.dataset, "dataset_name": ds["name"], "dataset_url": ds["url"], "license": ds["license"], "limitations": ds["limitations"],
        "features": {**spec.num, **spec.cat}, "numeric": list(spec.num), "categorical": list(spec.cat),
        "ranges": {c: {"min": float(X[c].iloc[dev].min()), "max": float(X[c].iloc[dev].max()), "median": float(X[c].iloc[dev].median())} for c in spec.num},
        "levels": {c: sorted(X[c].iloc[dev].astype(str).unique()) for c in spec.cat},
        "planning": spec.planning, "materials": list(spec.materials), "material_scope": spec.material_scope,
        "preprocessing": {"numeric": "StandardScaler" if win in SCALED else "passthrough", "categorical": "OneHotEncoder(handle_unknown=ignore)" if spec.cat else "none"},
        "n_rows": len(df), "n_dropped_missing": raw_n - len(df), "n_duplicates": dup, "n_train": len(tr), "n_validation": len(va), "n_test": len(te),
        "n_groups": int(g.nunique()) if spec.group else None,
        "split_method": f"Grouped shuffle split by '{spec.group}'" if spec.group else "Random shuffle split (no group identifier published)",
        "cv_method": f"{n_splits}-fold {'GroupKFold' if spec.group else 'KFold (shuffled)'} on the training set; winner = lowest CV RMSE",
        "metrics": {"train": comparison[0]["train"], "validation": comparison[0]["validation"], "test": test, "baseline_test": base}, "test_r2_ci": r2_ci,
        "cv_rmse": comparison[0]["cv_rmse"], "cv_rmse_std": comparison[0]["cv_rmse_std"], "comparison": comparison,
        "interval": {"level": .9, "half_width": half, "test_coverage": cover, "method": "absolute out-of-fold residual quantile (development set)"},
        "target_stats": {"min": float(y.min()), "max": float(y.max()), "mean": float(y.mean()), "std": float(y.std()),
                         "outliers_3iqr": int(((y < q1 - 3 * (q3 - q1)) | (y > q3 + 3 * (q3 - q1))).sum())},
        "test_predictions": [{"actual": float(y.iloc[te].values[i]), "predicted": float(pred[i])} for i in sample],
        "explain": exp, "training_seconds": round(time.time() - t0, 1),
        "environment": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
    }
    MODELS.mkdir(exist_ok=True, parents=True)
    PROCESSED.mkdir(exist_ok=True, parents=True)
    joblib.dump({"pipeline": final, "background": X.iloc[dev].sample(min(60, len(dev)), random_state=SEED), "features": feats, "version": version},
                MODELS / f"{spec.id}.joblib", compress=3)
    (MODELS / f"{spec.id}.json").write_text(json.dumps(card, indent=1), encoding="utf-8")
    mark = np.array(["train"] * len(df), dtype=object)
    mark[va] = "validation"
    mark[te] = "test"
    df.assign(_split=mark).to_csv(PROCESSED / f"{spec.id}.csv", index=False)
    log_mlflow(card)
    return card


def log_mlflow(card):
    try:
        import mlflow
        mlflow.set_tracking_uri(f"sqlite:///{(REGISTRY / 'mlflow.db').as_posix()}")
        mlflow.set_experiment(card["process"])
        with mlflow.start_run(run_name=f"{card['id']}:{card['version']}"):
            mlflow.set_tags({"model_id": card["id"], "dataset": card["dataset"], "status": card["status"]})
            mlflow.log_params({"algorithm": card["algorithm"], **card["hyperparameters"], "n_train": card["n_train"]})
            mlflow.log_metrics({f"{s}_{k}": v for s in ("train", "validation", "test") for k, v in card["metrics"][s].items() if v is not None})
    except Exception as e:  # tracking must never lose a trained model
        print("  mlflow logging skipped:", e)


if __name__ == "__main__":
    REGISTRY.mkdir(exist_ok=True, parents=True)
    ids = sys.argv[1:]
    for s in SPECS:
        if ids and s.id not in ids:
            continue
        c = train_one(s)
        m = c["metrics"]
        print(f"{s.id:24s} {c['algorithm']:18s} n={c['n_rows']:5d} train R2={m['train']['r2']:.3f} val={m['validation']['r2']:.3f} TEST={m['test']['r2']:.3f} "
              f"RMSE={m['test']['rmse']:.4g} base={m['baseline_test']['rmse']:.4g} cover={c['interval']['test_coverage']:.2f} {c['status']} {c['training_seconds']}s", flush=True)
