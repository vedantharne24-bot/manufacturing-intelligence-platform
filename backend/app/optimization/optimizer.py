"""Constrained parameter search with SciPy differential evolution over the physics model."""
import numpy as np
from scipy.optimize import differential_evolution
from ..processes.base import ProcessInputError
from ..schemas.api import OptimizeIn
from ..services.estimating import evaluate, resolve
from ..services.ml_service import planning_predictions

PENALTY = 1e6


def _m(r, label):
    return next((m["value"] for m in r.metrics if m["label"] == label), None)


def optimize(db, req: OptimizeIn) -> dict:
    est = req.estimate
    p, mat, mc, cfg = resolve(db, est)
    base_in = p.validate(est.inputs)
    fields = {f.key: f for f in p.fields if f.optimizable}
    if p.id == "welding":
        wire = base_in["process"] in ("GMAW", "FCAW", "SAW") and base_in["speed_basis"] == "deposition"
        fields.pop("travel_speed" if wire else "wire_feed_speed", None)
    if p.id == "plastic_extrusion" and base_in["output_rate"] is None:
        fields.pop("output_rate", None)
    errors, bounds, keys = {}, [], []
    chosen = req.variables or {k: (max(base_in[k] * .5, fields[k].min or 0), base_in[k] * 1.5) for k in fields if isinstance(base_in.get(k), (int, float)) and base_in[k] > 0}
    for k, (lo, hi) in chosen.items():
        f = fields.get(k)
        if not f:
            errors[k] = "This parameter is not available for optimisation in this process."
            continue
        if base_in.get(k) is None:
            errors[k] = "Give a starting value first."
            continue
        lo, hi = max(lo, f.min if f.min is not None else lo), min(hi, f.max if f.max is not None else hi)
        if f.soft_range:                                   # a model input: never search outside the data it was trained on
            lo, hi = max(lo, f.soft_range[0]), min(hi, f.soft_range[1])
        if f.exclusive_min:
            lo = max(lo, (f.min or 0) + 1e-6)
        if not lo < hi:
            errors[k] = (f"The range must overlap the data the model was trained on: {f.soft_range[0]:.4g} to {f.soft_range[1]:.4g}." if f.soft_range
                         else "Lower bound must be below upper bound.")
        else:
            keys.append(k); bounds.append((lo, hi))
    if errors:
        raise ProcessInputError(errors)
    if not keys:
        raise ProcessInputError({"variables": "Choose at least one parameter to vary." if fields else "This process has no parameter that can be optimised without a quality model. " + p.optimize_note})

    def clean(x):
        return {**base_in, **{k: int(round(v)) if fields[k].type == "integer" else float(v) for k, v in zip(keys, x)}}

    def extra(ev, r_in):
        """Quality and safety constraints beyond machine limits: (name, limit text, violation >= 0)."""
        r, out = ev["result"], []
        if lim["ra"] and (ra := _m(r, "Ideal roughness Ra")) is not None:
            out.append(("Ideal roughness Ra", f"<= {lim['ra']:.3g} um" + ("" if req.max_roughness_um else " (default: no rougher than now)"), max(0, ra / lim["ra"] - 1), ra))
        if lim["tl"] and (tl := _m(r, "Tool life (Taylor)")) is not None:
            out.append(("Tool life", f">= {lim['tl']:.3g} min" + ("" if req.min_tool_life_min else " (default)"), max(0, 1 - tl / lim["tl"]), tl))
        if lim["hi"] and (hi := _m(r, "Heat input")) is not None:
            a, b = lim["hi"]
            out.append(("Heat input", f"{a:.3g} to {b:.3g} kJ/mm" + ("" if req.heat_input_range else " (default: 20 % around now)"), max(0, a - hi, hi - b), hi))
        if p.id == "drilling":
            fr, cap = r_in["feed_rate"], .02 * r_in["hole_diameter"]
            out.append(("Feed per revolution", f"<= {cap:.3g} mm (2 % of diameter)", max(0, fr / cap - 1), fr))
        ft = _m(r, "Feed per tooth")
        if p.id == "cnc_machining" and ft is not None:
            out.append(("Feed per tooth", "<= 0.25 mm", max(0, ft - .25), ft))
        hq = _m(r, "Equivalent chip thickness")
        if p.id == "grinding" and hq is not None:
            out.append(("Equivalent chip thickness", "<= 1 um", max(0, hq - 1), hq))
        return out

    b0 = evaluate(p, mat, mc, cfg, est, base_in)["result"]
    h0, t0 = _m(b0, "Heat input"), _m(b0, "Tool life (Taylor)")
    lim = {"ra": req.max_roughness_um or _m(b0, "Ideal roughness Ra"), "tl": req.min_tool_life_min or (min(15.0, t0) if t0 else None), "hi": req.heat_input_range or ((.8 * h0, 1.2 * h0) if h0 else None)}
    val = lambda ev: {"cost": ev["cost"]["per_component"], "time": ev["time"]["per_component_s"], "energy": ev["energy"]["per_component_kwh"]}[req.objective]
    base = evaluate(p, mat, mc, cfg, est, base_in)
    scale = abs(val(base)) or 1
    cloud, n = [], [0]

    def f(x):
        n[0] += 1
        try:
            ev = evaluate(p, mat, mc, cfg, est, clean(x))
        except (ProcessInputError, ValueError, ZeroDivisionError, OverflowError):
            return PENALTY
        viol = sum(1 for c in ev["result"].checks if c["level"] == "violation")
        soft = sum(v[2] for v in extra(ev, clean(x)))
        if not viol and soft <= 1e-9 and len(cloud) < 3000:
            cloud.append((ev["time"]["per_component_s"], ev["cost"]["per_component"], ev["energy"]["per_component_kwh"]))
        return val(ev) / scale + 10 * viol + 10 * soft + (1 if viol or soft > 1e-9 else 0)

    if p.prefetch:          # model-based process: predict each generation in one batch, then evaluate the members
        def fv(xs):
            sets = [clean(x) for x in np.asarray(xs).T]
            p.prefetch(sets)
            return np.array([f(x) for x in np.asarray(xs).T])
        res = differential_evolution(fv, bounds, seed=7, maxiter=60, popsize=14, tol=1e-6, polish=False, init="sobol", vectorized=True, updating="deferred")
    else:
        res = differential_evolution(f, bounds, seed=7, maxiter=60, popsize=14, tol=1e-6, polish=False, init="sobol")
    best_in = clean(res.x)
    best = evaluate(p, mat, mc, cfg, est, best_in)
    cons = extra(best, best_in)
    feasible = not any(c["level"] == "violation" for c in best["result"].checks) and all(c[2] <= 1e-6 for c in cons)
    base_feasible = not any(c["level"] == "violation" for c in base["result"].checks) and all(c[2] <= 1e-6 for c in extra(base, base_in))
    improved = feasible and (val(best) < val(base) * (1 - 1e-6) or not base_feasible)
    if not improved and base_feasible:
        best, best_in, cons, feasible = base, base_in, extra(base, base_in), True
    pack = lambda ev: {"cost": ev["cost"]["per_component"], "time": ev["time"]["per_component_s"], "energy": ev["energy"]["per_component_kwh"], "output_per_h": ev["time"]["throughput_per_h"],
                       "total_cost": ev["cost"]["total"], "carbon": ev["energy"]["carbon_kg"]}
    a, b = pack(base), pack(best)
    idx = np.linspace(0, len(cloud) - 1, min(400, len(cloud))).astype(int) if cloud else []
    ml = [x for x in planning_predictions(p.id, best_in, best["result"].derived, mat["class"]) if "error" not in x]
    notes = []
    if not feasible:
        notes.append("No feasible setting was found inside the bounds. Widen them, relax constraints or choose another machine.")
    elif not improved:
        notes.append("The current setting is already the best feasible one inside these bounds.")
    at = [fields[k].label for k, (lo, hi) in zip(keys, bounds) if abs(best_in[k] - lo) < .01 * (hi - lo) or abs(best_in[k] - hi) < .01 * (hi - lo)]
    if at and improved:
        notes.append("At a search bound: " + ", ".join(at) + ". The true optimum may lie outside the bounds you allowed.")
    return {"objective": req.objective, "feasible": feasible, "improved": improved, "base_feasible": base_feasible, "evaluations": n[0], "currency": cfg["currency"],
            "variables": [{"key": k, "label": fields[k].label, "unit": fields[k].unit, "current": base_in[k], "suggested": best_in[k], "low": lo, "high": hi} for k, (lo, hi) in zip(keys, bounds)],
            "current": a, "suggested": b, "change_pct": {k: (b[k] / a[k] - 1) * 100 if a[k] else None for k in a},
            "constraints": [{"name": c[0], "limit": c[1], "value": c[3], "satisfied": c[2] <= 1e-6} for c in cons] + [{"name": "Machine and process limits", "limit": "no violations", "value": None, "satisfied": not any(c["level"] == "violation" for c in best["result"].checks)}],
            "checks": best["result"].checks, "cloud": [{"time": cloud[i][0], "cost": cloud[i][1], "energy": cloud[i][2]} for i in idx], "inputs": best_in, "ml": ml, "notes": notes,
            "uncertainty": ("Time and power come from models trained on uploaded data. The search was kept inside the range each model was trained on; within it, predictions carry the 90 % intervals listed below, and the models show association, not cause."
                            if any(f.soft_range for f in p.fields) else None) or "Physics model without statistical error bars: force coefficients and tool-life constants are typical values, and real results can differ substantially. Where a trained model applies, its 90 % interval is listed.",
            "disclaimer": "Model-based recommendation, not a guaranteed result. Verify with a trial cut and the machine and tool supplier's limits."}
