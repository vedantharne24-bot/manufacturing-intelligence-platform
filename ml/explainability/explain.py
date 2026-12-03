"""SHAP: exact TreeSHAP for tree ensembles, permutation SHAP otherwise."""
import numpy as np
import pandas as pd
import shap

TREE = {"RandomForestRegressor", "ExtraTreesRegressor", "GradientBoostingRegressor", "XGBRegressor", "CatBoostRegressor"}


def _collapse(values, names, num, cat):
    """Sum one-hot contributions back onto their source feature."""
    out, feats = [], []
    for f in list(num) + list(cat):
        idx = [i for i, n in enumerate(names) if n == f or (f in cat and n not in num and n.startswith(f + "_"))]
        out.append(values[:, idx].sum(axis=1))
        feats.append(f)
    return np.column_stack(out), feats


def shap_values(pipe, background: pd.DataFrame, X: pd.DataFrame, num, cat):
    """Returns (values, feature order, base value, method)."""
    model = pipe.named_steps["model"]
    if type(model).__name__ in TREE:
        pre = pipe.named_steps["pre"]
        names = list(pre.get_feature_names_out())
        ex = shap.TreeExplainer(model)
        v = np.asarray(ex.shap_values(np.asarray(pre.transform(X), float)))
        vals, feats = _collapse(v, names, num, cat)
        return vals, feats, float(np.ravel(ex.expected_value)[0]), "TreeSHAP"
    # Permutation SHAP on integer-coded inputs so categories survive masking.
    cols = list(num) + list(cat)
    levels = {c: sorted(set(background[c].astype(str)) | set(X[c].astype(str))) for c in cat}

    def enc(d):
        return np.column_stack([d[c].astype(float) if c in num else d[c].astype(str).map(levels[c].index) for c in cols]).astype(float)

    def f(a):
        return pipe.predict(pd.DataFrame({c: a[:, i] if c in num else [levels[c][int(round(k))] for k in a[:, i]] for i, c in enumerate(cols)}))

    ex = shap.explainers.Permutation(f, shap.maskers.Independent(enc(background), max_samples=60), seed=0)
    e = ex(enc(X), max_evals=8 * len(cols) + 1, silent=True)
    return e.values, cols, float(np.ravel(e.base_values)[0]), "Permutation SHAP"


def explain_dataset(pipe, dev, X, spec, seed):
    S = X.sample(min(220, len(X)), random_state=seed)
    v, feats, base, method = shap_values(pipe, dev.sample(min(60, len(dev)), random_state=seed), S, spec.num, spec.cat)
    imp = np.abs(v).mean(axis=0)
    order = np.argsort(-imp)
    labels = {**spec.num, **spec.cat}
    return {"method": method, "base_value": base, "n_samples": len(S),
            "importance": [{"feature": feats[i], "label": labels[feats[i]], "mean_abs_shap": float(imp[i])} for i in order],
            "beeswarm": {feats[i]: [{"v": (float(S[feats[i]].iloc[k]) if feats[i] in spec.num else str(S[feats[i]].iloc[k])), "s": float(v[k, i])}
                                    for k in range(len(S))] for i in order}}
