"""Models trained from data a user uploads: read the file, describe its columns, train and evaluate.

Same protocol as ml.training.train (group-aware split, preprocessing inside the pipeline, selection by
cross-validated RMSE, one final test score, out-of-fold interval, SHAP), but only scikit-learn and a time
budget, because it runs inside a web request (Vercel stops a request after 60 s).
"""
import io
import json
import re
import time
import platform
import zipfile
from datetime import datetime, timezone
from types import SimpleNamespace
from xml.etree import ElementTree

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, OneToOneFeatureMixin, TransformerMixin
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, KFold, ShuffleSplit, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.explainability.explain import explain_dataset

SEED = 42
MAX_ROWS = 20000           # sampled above this so training fits the request time limit
MIN_ROWS = 20
MAX_LEVELS = 60            # a text column with more distinct values is an identifier, not a category
BUDGET_S = 30              # tuning stops once this much time has gone
FORMATS = ".csv .tsv .txt .xlsx .xlsm .json .pdf .docx"
TIME_HEADER = re.compile(r"\((s|sec|min|h|hr)\)\s*$|\b(cycle|machining|processing|process|lead|run)[ _]?time\b|\btime[ _](per\b|s\b|min\b)|\bduration\b|_s$", re.I)
LABELS = {"linear": "Linear Regression", "ridge": "Ridge Regression", "random_forest": "Random Forest", "extra_trees": "Extra Trees",
          "gradient_boosting": "Gradient Boosting", "hist_gradient_boosting": "Histogram Gradient Boosting",
          "power_law": "Power-law regression (log-log ridge)"}
SCALED = {"linear", "ridge", "power_law"}
GRID = {"ridge": [{"alpha": .1}, {"alpha": 10.0}],
        "power_law": [{"alpha": .03}, {"alpha": 3.0}],
        "random_forest": [{"n_estimators": 200, "min_samples_leaf": 3}, {"n_estimators": 200, "max_depth": 8, "max_features": .7}],
        "extra_trees": [{"n_estimators": 200, "min_samples_leaf": 3}, {"n_estimators": 200, "max_depth": 10, "max_features": .7}],
        "gradient_boosting": [{"n_estimators": 300, "learning_rate": .05, "max_depth": 3, "subsample": .8}, {"n_estimators": 150, "max_depth": 2}],
        "hist_gradient_boosting": [{"learning_rate": .05, "max_iter": 400}, {"max_depth": 4, "min_samples_leaf": 10}]}
DEFAULTS = {"linear": {}, "ridge": {"alpha": 1.0}, "power_law": {"alpha": .3}, "random_forest": {"n_estimators": 150}, "extra_trees": {"n_estimators": 150},
            "gradient_boosting": {}, "hist_gradient_boosting": {}}


# ------------------------------------------------------------------ reading files
def read_table(name: str, data: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Returns the table and notes on how it was read. Raises ValueError when no table is found."""
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    notes = []
    if ext in (".xlsx", ".xlsm"):
        sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, engine="openpyxl")
        sheets = {k: _tidy(v) for k, v in sheets.items()}
        k = max(sheets, key=lambda s: sheets[s].size) if sheets else None
        if not k or sheets[k].empty:
            raise ValueError("The workbook has no table.")
        if len(sheets) > 1:
            notes.append(f"Read sheet '{k}', the largest of {len(sheets)}.")
        df = sheets[k]
    elif ext == ".json":
        df = _json(data)
    elif ext == ".pdf":
        df, n = _pdf(data)
        notes.append(f"Table found in the PDF text: {n}. Check the preview: PDF layouts can merge or split columns.")
    elif ext == ".docx":
        df, n = _docx(data)
        notes.append(n)
    elif ext in (".csv", ".tsv", ".txt", ""):
        df = _text(_decode(data))
    else:
        raise ValueError(f"Unsupported file type '{ext}'. Use one of: {FORMATS}.")
    df = _tidy(df)
    if df.shape[1] < 2 or len(df) < 2:
        raise ValueError("No table with at least two columns and two rows was found in the file.")
    return df, notes


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("The text encoding of the file is not recognised.")


def _text(s: str) -> pd.DataFrame:
    import csv
    sample = s[:20000]
    try:
        sep = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        sep = None
    if sep:
        return pd.read_csv(io.StringIO(s), sep=sep, engine="python", skip_blank_lines=True)
    return pd.read_csv(io.StringIO(s), sep=r"\s{2,}|\t|\s+", engine="python")


def _json(data: bytes) -> pd.DataFrame:
    try:
        o = json.loads(_decode(data))
    except json.JSONDecodeError:
        return pd.read_json(io.BytesIO(data), lines=True)          # JSON Lines
    if isinstance(o, dict):
        lists = {k: v for k, v in o.items() if isinstance(v, list) and v and isinstance(v[0], dict)}
        if lists:                                                     # {"data": [{...}, ...]}
            o = max(lists.values(), key=len)
        elif "columns" in o and "data" in o:                          # pandas split orientation
            return pd.DataFrame(o["data"], columns=o["columns"])
        else:                                                         # {"col": [values]}
            return pd.DataFrame(o)
    if isinstance(o, list) and o and isinstance(o[0], list):
        return pd.DataFrame(o[1:], columns=o[0])
    return pd.json_normalize(o)


_SPLIT = [re.compile(r"\t+|\s{2,}|\s*\|\s*"), re.compile(r"\s*[;,]\s*"), re.compile(r"\s+")]
_NUM = re.compile(r"^[-+]?(\d[\d,]*\.?\d*|\.\d+)([eE][-+]?\d+)?%?$")


def _isnum(t: str) -> bool:
    return bool(_NUM.match(t.strip()))


def _rows_to_table(lines: list[str]) -> tuple[pd.DataFrame | None, int]:
    """Best run of lines that split into the same number of cells, mostly numeric, with a header line above it."""
    best, score = None, 0
    for sp in _SPLIT:
        cells = [[c for c in sp.split(l.strip()) if c != ""] for l in lines]
        i = 0
        while i < len(cells):
            k = len(cells[i])
            if k < 2 or sum(map(_isnum, cells[i])) < k / 2:
                i += 1
                continue
            j = i
            while j < len(cells) and (len(cells[j]) == k or not cells[j]):
                j += 1
            body = [c for c in cells[i:j] if c]
            # header: nearest earlier non-empty line with k cells (or k cells after joining words) that is mostly text
            head = None
            for h in range(i - 1, max(-1, i - 4), -1):
                if cells[h] and len(cells[h]) == k and sum(map(_isnum, cells[h])) < k / 2:
                    head = cells[h]
                    break
            # a repeated header on a later page is dropped; anything else in the run must be data
            body = [r for r in body if r != head]
            s = len(body) * k
            if len(body) >= 2 and s > score:
                score, best = s, pd.DataFrame(body, columns=head or [f"column_{c + 1}" for c in range(k)])
            i = j
    return best, score


def _pdf(data: bytes) -> tuple[pd.DataFrame, str]:
    from pypdf import PdfReader
    try:
        r = PdfReader(io.BytesIO(data))
    except Exception:
        raise ValueError("The PDF cannot be opened.")
    if r.is_encrypted:
        raise ValueError("The PDF is password protected.")
    best, score, how = None, 0, ""
    for mode in ("layout", "plain"):
        try:
            text = "\n".join((p.extract_text(extraction_mode=mode) or "") for p in r.pages[:60])
        except Exception:
            continue
        df, s = _rows_to_table(text.splitlines())
        if s > score:
            best, score, how = df, s, f"{len(df)} rows x {df.shape[1]} columns, {mode} text extraction"
    if best is None:
        raise ValueError("No table of numbers was found in the PDF text. Scanned PDFs (images) are not supported; export the table as CSV or Excel instead.")
    return best, how


def _docx(data: bytes) -> tuple[pd.DataFrame, str]:
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml")
    except Exception:
        raise ValueError("The Word file cannot be opened.")
    tables = []
    for t in ElementTree.fromstring(xml).iter(W + "tbl"):
        rows = [["".join(x.text or "" for x in c.iter(W + "t")).strip() for c in tr.findall(W + "tc")] for tr in t.findall(W + "tr")]
        rows = [r for r in rows if any(r)]
        if len(rows) >= 3:
            k = max(map(len, rows))
            tables.append([r + [""] * (k - len(r)) for r in rows])
    if not tables:
        raise ValueError("The Word file has no table with a header and at least two rows.")
    t = max(tables, key=lambda x: len(x) * len(x[0]))
    return pd.DataFrame(t[1:], columns=t[0]), f"Read the largest of {len(tables)} table(s) in the Word file."


def _tidy(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = _unique([str(c).strip() or f"column_{i + 1}" for i, c in enumerate(df.columns)])
    df = df.replace(r"^\s*$", np.nan, regex=True).dropna(axis=1, how="all").dropna(axis=0, how="all")
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            s = df[c].astype(str).str.strip().str.replace(r"(?<=\d),(?=\d{3}\b)", "", regex=True).str.rstrip("%")
            v = pd.to_numeric(s.where(df[c].notna()), errors="coerce")
            if v.notna().sum() >= .9 * df[c].notna().sum() > 0:
                df[c] = v
            else:
                df[c] = df[c].where(df[c].isna(), df[c].astype(str).str.strip())
    return df.reset_index(drop=True)


def _unique(names):
    seen, out = {}, []
    for n in names:
        seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    return out


def key_of(label: str) -> str:
    k = re.sub(r"[^0-9a-zA-Z]+", "_", label).strip("_").lower()[:48] or "column"
    return ("c_" + k) if k[0].isdigit() else k


def column_issue(s: pd.Series, name: str = "") -> str | None:
    """Why a column cannot be a model input, or None if it can. Shared by the upload preview and training."""
    n = len(s)
    nn = int(s.notna().sum())
    if nn == 0:
        return "it is empty"
    if nn < .4 * n:
        return f"it is mostly empty ({100 - 100 * nn / n:.0f} % missing)"
    u = int(s.nunique())
    if u <= 1:
        return "it has the same value in every row"
    if pd.api.types.is_numeric_dtype(s):
        v = s.dropna().values.astype(float)
        step = np.diff(v)
        if u == nn and nn > 2 and np.allclose(v, np.round(v)) and (np.all(step > 0) or np.all(step < 0)) and np.median(np.abs(step)) == 1:
            return "it is a row number"          # whole numbers counting up (or down) in file order, gaps allowed
        k = key_of(name)
        if (k == "id" or k.endswith("_id") or k.startswith("id_")) and u > .9 * nn and np.allclose(v, np.round(v)):
            return "it is an identifier (a different number in almost every row)"
        return None
    if u > .9 * nn and u > 20:
        try:
            if pd.to_datetime(s.dropna().astype(str), errors="coerce", format="mixed").notna().mean() > .9:
                return "it holds dates or times, not a measured setting"
        except (TypeError, ValueError):
            pass
        return "it is an identifier or free text (a different value in almost every row)"
    return None


def profile(df: pd.DataFrame) -> dict:
    """Columns as the training form needs them; suggests a target and roles."""
    cols = []
    keys = _unique([key_of(c) for c in df.columns])
    for c, k in zip(df.columns, keys):
        s = df[c]
        num = pd.api.types.is_numeric_dtype(s)
        u = int(s.nunique())
        why = column_issue(s, c)
        role = "ignore" if why else "feature"
        cols.append({"name": c, "key": k, "kind": "number" if num else "text", "missing": int(s.isna().sum()), "unique": u,
                     "min": float(s.min()) if num and s.notna().any() else None, "max": float(s.max()) if num and s.notna().any() else None,
                     "sample": [None if pd.isna(v) else (float(v) if num else str(v)) for v in s.head(3)], "role": role, "reason": why})
    numeric = [c for c in cols if c["kind"] == "number" and c["role"] != "ignore" and c["unique"] > 2]
    # Prefer a time column: a time model is what lets a new process be estimated. Otherwise the last numeric column.
    timed = [c for c in numeric if TIME_HEADER.search(c["name"])]
    target = (timed[0] if timed else numeric[-1])["name"] if numeric else None
    for c in cols:
        if c["name"] == target:
            c["role"] = "target"
    head = df.head(12)
    return {"rows": len(df), "columns": cols, "suggested_target": target,
            "preview": {"columns": list(df.columns), "rows": head.astype(object).where(head.notna(), None).values.tolist()}}


# ------------------------------------------------------------------ training
def _estimator(name, p):
    if name == "linear": return LinearRegression()
    if name == "ridge": return Ridge(**p)
    if name == "power_law": return TransformedTargetRegressor(Ridge(**p), func=np.log, inverse_func=_exp, check_inverse=False)
    if name == "random_forest": return RandomForestRegressor(random_state=SEED, n_jobs=2, **p)
    if name == "extra_trees": return ExtraTreesRegressor(random_state=SEED, n_jobs=2, **p)
    if name == "gradient_boosting": return GradientBoostingRegressor(random_state=SEED, **p)
    if name == "hist_gradient_boosting": return HistGradientBoostingRegressor(random_state=SEED, **p)
    raise KeyError(name)


class LogInputs(OneToOneFeatureMixin, TransformerMixin, BaseEstimator):
    """Logarithm of each numeric input, shifted where a column reaches zero or below (learned on the training rows)."""

    def fit(self, X, y=None):
        X = np.asarray(X, float)
        lo, hi = np.nanmin(X, axis=0), np.nanmax(X, axis=0)
        self.shift_ = np.where(lo > 0, 0.0, -lo + np.maximum(.01 * (hi - lo), 1e-6))
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        return np.log(np.clip(np.asarray(X, float) + self.shift_, 1e-12, None))


def _exp(z):
    return np.exp(np.clip(z, -50, 50))


def _pipeline(num, cat, name, p):
    # Missing numbers are filled with the training median, inside the pipeline so each fold learns its own;
    # rare text values are pooled into one "infrequent" level so many-valued categories stay usable.
    # The power-law candidate fits log(target) on log(inputs): the shape of Kienzle force and Taylor tool-life relations.
    steps = [("fill", SimpleImputer(strategy="median", keep_empty_features=True))] + ([("log", LogInputs())] if name == "power_law" else [])
    numeric = Pipeline(steps + [("scale", StandardScaler() if name in SCALED else "passthrough")])
    text = OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=MAX_LEVELS, sparse_output=False)
    pre = ColumnTransformer([("num", numeric, list(num)), ("cat", text, list(cat))], verbose_feature_names_out=False)
    return Pipeline([("pre", pre), ("model", _estimator(name, p))])


def _metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    mse = mean_squared_error(y, p)
    out = {"n": len(y), "r2": r2_score(y, p) if len(y) > 1 else None, "mae": mean_absolute_error(y, p), "mse": mse, "rmse": mse ** .5}
    out["mape_pct"] = float(np.mean(np.abs((y - p) / y)) * 100) if np.min(np.abs(y)) > .05 * np.mean(np.abs(y)) else None
    return {k: (None if v is None else float(v)) for k, v in out.items()}


def train(df: pd.DataFrame, *, model_id: str, process: str, process_name: str, target: str, features: list[str], group: str | None,
          target_label: str, unit: str, source_name: str, description: str = "", trained_by: str = "",
          kind: str = "other", to_base: float | None = None) -> tuple[dict, bytes, bytes]:
    """Returns (model card, joblib bundle bytes, gzipped modelling table)."""
    t0 = time.time()
    cols = set(df.columns)
    if target not in cols:
        raise ValueError(f"Column '{target}' is not in the file.")
    features = [f for f in dict.fromkeys(features) if f != target and f != group]
    if not features:
        raise ValueError("Choose at least one input column.")
    if missing := [f for f in features if f not in cols]:
        raise ValueError("Columns not in the file: " + ", ".join(missing))
    if group and group not in cols:
        raise ValueError(f"Group column '{group}' is not in the file.")
    if not pd.api.types.is_numeric_dtype(df[target]):
        raise ValueError(f"'{target}' must hold numbers to be predicted. It contains text.")

    notes = []
    # Adapt to the data: leave out columns that cannot inform a model, and say why.
    labelled = df[df[target].notna()]
    dropped = {f: why for f in features if (why := column_issue(labelled[f], f))}
    if dropped:
        notes.append("Left out: " + "; ".join(f"'{f}' because {w}" for f, w in dropped.items()) + ".")
    features = [f for f in features if f not in dropped]
    if not features:
        raise ValueError("None of the chosen columns can be used as an input: " + "; ".join(f"'{f}' because {w}" for f, w in dropped.items()) + ". Choose measured settings or conditions.")

    # Work on safe keys; keep the original headers as labels.
    keys = dict(zip(df.columns, _unique([key_of(c) for c in df.columns])))
    d = df[[*features, target, *([group] if group else [])]].rename(columns=keys)
    num = {keys[f]: f for f in features if pd.api.types.is_numeric_dtype(df[f])}
    cat = {keys[f]: f for f in features if keys[f] not in num}
    for c in cat:
        d[c] = d[c].astype(object).where(d[c].notna(), "missing").astype(str)
        if d[c].nunique() > MAX_LEVELS:
            notes.append(f"'{cat[c]}' has {d[c].nunique()} different values; the {MAX_LEVELS - 1} most common are used and the rest are pooled as one group.")
    tk, gk = keys[target], (keys[group] if group else None)
    feats = [*num, *cat]
    raw_n = len(d)
    d = d.dropna(subset=[tk]).reset_index(drop=True)        # rows without the answer cannot be learned from; gaps in inputs are filled
    gaps = int(d[list(num)].isna().sum().sum()) if num else 0
    if gaps:
        notes.append(f"{gaps} missing input values were filled with the column median learned from the training rows.")
    if len(d) > MAX_ROWS:
        d = d.sample(MAX_ROWS, random_state=SEED).reset_index(drop=True)
        notes.append(f"A random sample of {MAX_ROWS} rows was used to keep training within the time limit.")
    if len(d) < MIN_ROWS:
        raise ValueError(f"Only {len(d)} rows have a value for '{target}'. At least {MIN_ROWS} are needed.")
    if d[tk].nunique() < 3:
        raise ValueError(f"'{target}' takes fewer than three different values, so there is nothing to learn.")
    if gk:
        d[gk] = d[gk].astype(str)
        if d[gk].nunique() < 5:
            notes.append(f"The group column has only {d[gk].nunique()} groups, too few to separate; rows were split at random instead.")
            gk = None
    dup = int(d[feats + [tk]].duplicated().sum())

    X, y = d[feats], d[tk]
    g = d[gk] if gk else None
    S = GroupShuffleSplit if gk else ShuffleSplit
    dev, te = next(S(1, test_size=.2, random_state=SEED).split(d, groups=g))
    tr_, va_ = next(S(1, test_size=.2, random_state=SEED + 1).split(d.iloc[dev], groups=g.iloc[dev] if gk else None))
    tr, va = dev[tr_], dev[va_]
    k = 3 if len(tr) > 5000 else 5
    n_splits = min(k, g.iloc[tr].nunique()) if gk else k
    cv = GroupKFold(n_splits) if gk else KFold(n_splits, shuffle=True, random_state=SEED)
    folds = list(cv.split(X.iloc[tr], y.iloc[tr], g.iloc[tr] if gk else None))

    def cv_rmse(name, p):
        e = []
        for a, b in folds:
            m = _pipeline(num, cat, name, p).fit(X.iloc[tr].iloc[a], y.iloc[tr].iloc[a])
            e.append(mean_squared_error(y.iloc[tr].iloc[b], m.predict(X.iloc[tr].iloc[b])) ** .5)
        return float(np.mean(e)), float(np.std(e))

    n = len(tr)
    gb = "gradient_boosting" if n < 5000 else "hist_gradient_boosting"
    cands = (["linear"] if n < 120 else []) + ["ridge", "random_forest", "extra_trees", gb] + (["power_law"] if num and y.min() > 0 else [])
    screen = {c: cv_rmse(c, DEFAULTS[c]) for c in cands}
    best = {c: DEFAULTS[c] for c in cands}
    tuned = []
    for c in [c for c in sorted(cands, key=lambda c: screen[c][0]) if c in GRID][:2]:
        for p in GRID[c]:
            if time.time() - t0 > BUDGET_S:
                break
            r = cv_rmse(c, p)
            if r[0] < screen[c][0]:
                screen[c], best[c] = r, p
            if c not in tuned:
                tuned.append(c)
    comparison = []
    for c in cands:
        s = time.time()
        m = _pipeline(num, cat, c, best[c]).fit(X.iloc[tr], y.iloc[tr])
        comparison.append({"algorithm": c, "label": LABELS[c], "tuned": c in tuned, "cv_rmse": screen[c][0], "cv_rmse_std": screen[c][1], "fit_seconds": round(time.time() - s, 3),
                           "train": _metrics(y.iloc[tr], m.predict(X.iloc[tr])), "validation": _metrics(y.iloc[va], m.predict(X.iloc[va])), "params": best[c]})
    comparison.sort(key=lambda r: (r["cv_rmse"], r["validation"]["rmse"]))
    win = comparison[0]["algorithm"]
    devi = np.concatenate([tr, va])
    final = _pipeline(num, cat, win, best[win]).fit(X.iloc[devi], y.iloc[devi])
    pred = final.predict(X.iloc[te])
    test = _metrics(y.iloc[te], pred)
    base = _metrics(y.iloc[te], DummyRegressor().fit(X.iloc[devi], y.iloc[devi]).predict(X.iloc[te]))
    dcv = GroupKFold(min(k, g.iloc[devi].nunique())) if gk else KFold(k, shuffle=True, random_state=SEED)
    oof = cross_val_predict(_pipeline(num, cat, win, best[win]), X.iloc[devi], y.iloc[devi], cv=dcv, groups=g.iloc[devi] if gk else None)
    ares = np.sort(np.abs(y.iloc[devi].values - oof))
    half = float(ares[min(len(ares) - 1, int(np.ceil(.9 * (len(ares) + 1))) - 1)])
    cover = float(np.mean(np.abs(y.iloc[te].values - pred) <= half))
    rng, yt, r2s = np.random.RandomState(SEED), y.iloc[te].values, []
    for _ in range(1000):
        i = rng.randint(0, len(te), len(te))
        if np.ptp(yt[i]) > 0:
            r2s.append(r2_score(yt[i], pred[i]))
    r2_ci = [float(np.percentile(r2s, 2.5)), float(np.percentile(r2s, 97.5))] if r2s else [float("nan")] * 2
    r2 = test["r2"] if test["r2"] is not None else -1
    if r2 < .4: status = "weak"
    elif len(te) < 30: status = "small_sample"
    elif r2 >= .7 and r2_ci[0] >= .5: status = "validated_holdout"
    else: status = "moderate"
    if r2 >= .99:
        notes.append("Test R² is almost 1: the target may be a direct formula of the inputs, or an input may contain the answer. Check the columns.")

    spec = SimpleNamespace(num=num, cat=cat)
    exp = explain_dataset(final, X.iloc[devi], X.sample(min(150, len(X)), random_state=SEED), spec, SEED)
    now = datetime.now(timezone.utc)
    q1, q3 = y.quantile(.25), y.quantile(.75)
    sample = np.random.RandomState(SEED).permutation(len(te))[:600]
    card = {
        "id": model_id, "process": process, "process_name": process_name, "target": tk, "target_label": target_label or target, "unit": unit, "kind": kind if kind in ("time", "power", "energy") else "quality", "to_base": to_base,
        "note": " ".join([description, *notes]).strip(), "custom": True, "trained_by": trained_by, "source_file": source_name,
        "status": status, "version": now.strftime("%Y%m%d.%H%M%S"), "trained_at": now.isoformat(), "algorithm": win, "algorithm_label": LABELS[win], "hyperparameters": best[win],
        "dataset": model_id, "dataset_name": f"Uploaded file: {source_name}", "dataset_url": "", "license": "Supplied by the user",
        "limitations": ["Trained only on the uploaded file; its quality, units and coverage were not independently checked.",
                        "For a new process, a processing-time model drives its time and cost estimates; for an existing process, the engineering equations stay in charge.", *notes],
        "features": {**num, **cat}, "numeric": list(num), "categorical": list(cat),
        "integer_features": [c for c in num if X[c].notna().any() and np.allclose(X[c].dropna().values, np.round(X[c].dropna().values))],
        "ranges": {c: {"min": float(X[c].iloc[devi].min()), "max": float(X[c].iloc[devi].max()), "median": float(X[c].iloc[devi].median())} for c in num},
        "levels": {c: sorted(X[c].iloc[devi].astype(str).value_counts().index[:200]) for c in cat},
        "planning": None, "materials": [], "material_scope": "",
        "preprocessing": {"numeric": ("log, then StandardScaler; target modelled as log" if win == "power_law" else "StandardScaler" if win in SCALED else "passthrough") + (", median fill for gaps" if gaps else ""), "categorical": "OneHotEncoder(handle_unknown=ignore)" if cat else "none"},
        "n_rows": len(d), "n_dropped_missing": raw_n - len(d), "n_duplicates": dup, "n_train": len(tr), "n_validation": len(va), "n_test": len(te),
        "n_groups": int(g.nunique()) if gk else None,
        "split_method": f"Grouped shuffle split by '{group}'" if gk else "Random shuffle split (no group column)",
        "cv_method": f"{n_splits}-fold {'GroupKFold' if gk else 'KFold (shuffled)'} on the training set; winner = lowest CV RMSE",
        "metrics": {"train": comparison[0]["train"], "validation": comparison[0]["validation"], "test": test, "baseline_test": base}, "test_r2_ci": r2_ci,
        "cv_rmse": comparison[0]["cv_rmse"], "cv_rmse_std": comparison[0]["cv_rmse_std"], "comparison": comparison,
        "interval": {"level": .9, "half_width": half, "test_coverage": cover, "method": "absolute out-of-fold residual quantile (development set)"},
        "target_stats": {"min": float(y.min()), "max": float(y.max()), "mean": float(y.mean()), "std": float(y.std()),
                         "outliers_3iqr": int(((y < q1 - 3 * (q3 - q1)) | (y > q3 + 3 * (q3 - q1))).sum())},
        "test_predictions": [{"actual": float(y.iloc[te].values[i]), "predicted": float(pred[i])} for i in sample],
        "explain": exp, "training_seconds": round(time.time() - t0, 1),
        "environment": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
    }
    buf = io.BytesIO()
    joblib.dump({"pipeline": final, "background": X.iloc[devi].sample(min(60, len(devi)), random_state=SEED), "features": feats, "version": card["version"]}, buf, compress=3)
    mark = np.array(["train"] * len(d), dtype=object)
    mark[va], mark[te] = "validation", "test"
    table = d.assign(_split=mark).to_csv(index=False, compression=None).encode()
    import gzip
    return _clean(card), buf.getvalue(), gzip.compress(table)


def _clean(o):
    """JSON cannot hold NaN or infinity."""
    if isinstance(o, dict): return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list): return [_clean(v) for v in o]
    if isinstance(o, (float, np.floating)): return float(o) if np.isfinite(o) else None
    if isinstance(o, np.integer): return int(o)
    return o
