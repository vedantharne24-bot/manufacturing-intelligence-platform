"""Grounded assistant. Questions are routed to calculations; every sentence is built from computed values, so nothing can be
invented. No language model is called and no data leaves the server."""
import re
from sqlalchemy import select
from ..models.tables import Estimate
from ..schemas.api import EstimateIn
from ..processes.data_driven import all_processes, process_name
from . import ml_service
from .estimating import compare_machines, quantity_curve, sensitivity

EXAMPLES = ["Why is this estimate expensive?", "Which cost component contributes the most?", "Which machine is more economical?", "How can processing time be reduced?",
            "Why is electricity consumption high?", "What happens if batch quantity increases?", "Which parameters influence the prediction?", "Explain the SHAP result", "Compare my last two estimates"]


def _num(v, d=2): return f"{v:,.{d}f}"


def _intent(q):
    q = q.lower()
    table = [("compare", r"\bcompare\b|\bversus\b|\bvs\b|difference between"), ("shap", r"shap|parameters? influence|which (features|parameters|inputs)|explain.*(prediction|model)"),
             ("machine", r"which machine|economical|cheaper machine|best machine"), ("batch", r"batch|quantity|lot size|volume increases"),
             ("energy", r"electric|energy|power|kwh|carbon"), ("time", r"time|faster|cycle|reduce.*process|speed up|lead time"),
             ("cost", r"cost|expensive|price|contribut|cheap|overhead|margin"), ("reliability", r"accura|reliab|trust|r2|r²|rmse|limitation")]
    for name, rx in table:
        if re.search(rx, q):
            return name
    return None


def _table(title, cols, rows): return {"title": title, "columns": cols, "rows": rows}


def answer(db, question: str, estimate_id: int | None) -> dict:
    intent = _intent(question)
    ests = list(db.scalars(select(Estimate).order_by(Estimate.id.desc()).limit(20)))
    est = db.get(Estimate, estimate_id) if estimate_id else (ests[0] if ests else None)
    if not intent:
        return {"intent": None, "text": ["I can only answer from this platform's calculations, records and models. Try one of these."], "tables": [], "sources": [], "suggestions": EXAMPLES}
    if intent in ("shap", "reliability"):
        return _model(est, intent, question)
    if not est:
        return {"intent": intent, "text": ["There is no saved estimate yet. Save one in Time & Cost Estimator, then ask again."], "tables": [], "sources": [], "suggestions": EXAMPLES}
    r, req, cur = est.result, EstimateIn(**est.request), est.result["currency"]
    src = [f"Estimate #{est.id}: {est.name}"]
    t, c, e = r["time"], r["cost"], r["energy"]
    top = c["breakdown"]
    if intent == "cost":
        text = [f"{est.name} costs {cur} {_num(c['per_component'])} per component, {cur} {_num(c['total'])} for the batch of {r['job']['batch_qty']}.",
                f"The largest component is {top[0]['label'].lower()} at {cur} {_num(top[0]['amount'])} ({top[0]['share']:.0%}), followed by {top[1]['label'].lower()} ({top[1]['share']:.0%}) and {top[2]['label'].lower()} ({top[2]['share']:.0%})."]
        s = sorted((x for x in sensitivity(db, req) if x["feasible"] and x["cost_pct"] < -.2), key=lambda x: x["cost_pct"])[:4]
        if s:
            text.append(f"The strongest single lever tested is to {s[0]['direction']} {s[0]['label'].lower()} from {_num(s[0]['from'])} to {_num(s[0]['to'])} {s[0]['unit']}, which changes unit cost by {s[0]['cost_pct']:+.1f} %. This considers machine limits, not part function or surface quality.")
        return {"intent": intent, "text": text, "sources": src + ["Cost engine", "One-at-a-time sensitivity (10 % steps)"], "suggestions": EXAMPLES[2:6], "tables": [_table("Cost breakdown", ["Component", cur, "Share"], [[x["label"], _num(x["amount"]), f"{x['share']:.1%}"] for x in top if abs(x["amount"]) > 1e-9])]}
    if intent == "time":
        st = sorted(r["steps"], key=lambda s: -s["seconds"])
        non = t["machine_occupancy_s"] - t["processing_s"]
        text = [f"Each component takes {_num(r['process_seconds'], 1)} s of processing; {st[0]['name'].lower()} is the longest step at {_num(st[0]['seconds'], 1)} s.",
                f"For the batch, the machine is occupied {_num(t['machine_occupancy_s'] / 3600)} h, of which {non / t['machine_occupancy_s']:.0%} is setup, handling, tool change or on-machine inspection rather than processing."]
        s = sorted((x for x in sensitivity(db, req) if x["feasible"] and x["time_pct"] < -.2), key=lambda x: x["time_pct"])[:5]
        tab = [_table("Single changes that reduce time", ["Change", "Time", "Cost", "Energy"], [[f"{x['direction']} {x['label']} to {_num(x['to'])} {x['unit']}", f"{x['time_pct']:+.1f} %", f"{x['cost_pct']:+.1f} %", f"{x['energy_pct']:+.1f} %"] for x in s])] if s else []
        text.append("The table lists feasible single changes. Geometry changes such as cut length are included because they are inputs; only change them if the part allows it." if s else "No feasible 10 % change to a single input reduces time.")
        return {"intent": intent, "text": text, "tables": tab, "sources": src + ["Time engine", "One-at-a-time sensitivity (10 % steps)"], "suggestions": EXAMPLES[:4]}
    if intent == "energy":
        act = e["active_kwh"] / e["batch_kwh"] if e["batch_kwh"] else 0
        text = [f"The batch uses {_num(e['batch_kwh'])} kWh ({_num(e['per_component_kwh'], 3)} kWh per component), costing {cur} {_num(e['cost'])} and about {_num(e['carbon_kg'])} kg CO2e at {e['grid_factor']} kg/kWh.",
                f"{act:.0%} is drawn while processing at {_num(e['active_power_kw'])} kW; the other {1 - act:.0%} is idle draw at {_num(e['idle_power_kw'])} kW during setup and handling.", e["basis_label"]]
        if act < .6:
            text.append("Idle draw is a large share, so shorter setup and handling, or switching auxiliaries off, will help more than faster processing.")
        return {"intent": intent, "text": text, "tables": [], "sources": src + ["Energy engine"], "suggestions": EXAMPLES[:4]}
    if intent == "batch":
        q = r["job"]["batch_qty"]
        curve = quantity_curve(db, req, sorted({max(1, q // 2), q, q * 2, q * 5, q * 10}))
        a, b = curve[0], curve[-1]
        text = [f"Setup and fixed tooling are spread over more parts, so unit cost moves from {cur} {_num(a['per_component'])} at {a['quantity']} to {cur} {_num(b['per_component'])} at {b['quantity']} ({(b['per_component'] / a['per_component'] - 1):+.1%})."]
        return {"intent": intent, "text": text, "sources": src + ["Cost engine, recalculated per quantity"], "suggestions": EXAMPLES[:4], "tables": [_table("Batch quantity", ["Quantity", f"{cur} per component", f"{cur} total", "s per component"], [[x["quantity"], _num(x["per_component"]), _num(x["total"]), _num(x["per_component_s"], 1)] for x in curve])]}
    if intent == "machine":
        rows = compare_machines(db, req)
        ok = [x for x in rows if x["feasible"]]
        text = [f"{ok[0]['machine']} is the most economical feasible machine at {cur} {_num(ok[0]['per_component'])} per component." + (f" The next is {ok[1]['machine']} at {cur} {_num(ok[1]['per_component'])}." if len(ok) > 1 else " No other registered machine can run these parameters.")] if ok else ["No registered machine can run these parameters within its limits."]
        return {"intent": intent, "text": text, "sources": src + ["All registered machines for this process, recalculated"], "suggestions": EXAMPLES[:4], "tables": [_table("Machines", ["Machine", f"{cur} per component", "s per component", "kWh", "Feasible"], [[x["machine"], _num(x["per_component"]) if "per_component" in x else "-", _num(x["per_component_s"], 1) if "per_component_s" in x else "-", _num(x["kwh"], 3) if "kwh" in x else "-", "yes" if x["feasible"] else x["issues"][0]] for x in rows])]}
    # compare
    named = [x for x in ests if x.result["process_name"].lower() in question.lower()] if ests else []
    pick = []
    for x in named:
        if x.process not in [k.process for k in pick]:
            pick.append(x)
    pair = pick[:2] if len(pick) >= 2 else ests[:2]
    if len(pair) < 2:
        return {"intent": intent, "text": ["Two saved estimates are needed for a comparison."], "tables": [], "sources": src, "suggestions": EXAMPLES}
    a, b = pair
    cheap = min(pair, key=lambda x: x.result["cost"]["per_component"]); fast = min(pair, key=lambda x: x.result["time"]["per_component_s"])
    note = "" if a.process == b.process else " They are different processes, so the comparison only means something if both make the same part."
    g = lambda f, d=2: [_num(f(a.result), d), _num(f(b.result), d)]
    return {"intent": intent, "text": [f"{cheap.name} has the lower unit cost and {fast.name} the shorter time per component." + note], "sources": [f"Estimate #{x.id}: {x.name}" for x in pair], "suggestions": EXAMPLES[:4],
            "tables": [_table("Comparison", ["Measure", a.name, b.name], [["Process", a.result["process_name"], b.result["process_name"]], [f"{cur} per component", *g(lambda r: r["cost"]["per_component"])], ["s per component", *g(lambda r: r["time"]["per_component_s"], 1)], ["kWh per component", *g(lambda r: r["energy"]["per_component_kwh"], 3)], ["Feasible", str(a.result["feasible"]), str(b.result["feasible"])]])]}


def _model(est, intent, question):
    cards = ml_service.list_cards()
    proc = next((p.id for p in all_processes().values() if p.name.lower() in question.lower()), est.process if est else None)
    mine = [c for c in cards if c["process"] == proc]
    if not mine:
        if proc:
            return {"intent": intent, "text": [f"{process_name(proc)} has no trained model: no suitable open dataset was found, so its estimates are engineering calculations only.", ml_service.catalog()["search_log"].get(proc, "")], "tables": [], "sources": ["Dataset search log"], "suggestions": EXAMPLES}
        return {"intent": intent, "text": ["Name a process or save an estimate so I know which model to explain."], "tables": [], "sources": [], "suggestions": EXAMPLES}
    c = max(mine, key=lambda c: (bool(c["planning"]), c["metrics"]["test"]["r2"]))
    m = c["metrics"]["test"]
    text = [f"The {c['target_label'].lower()} model for {c.get('process_name') or process_name(c['process'])} is a {c['algorithm_label']} trained on {c['n_train']} records of '{c['dataset_name']}'.",
            f"On {c['n_test']} unseen test records: R2 {m['r2']:.3f}, MAE {m['mae']:.4g} {c['unit']}, RMSE {m['rmse']:.4g} {c['unit']}. Predicting the mean would give RMSE {c['metrics']['baseline_test']['rmse']:.4g}."]
    tabs, src = [], [f"Model {c['id']} v{c['version']}"]
    if intent == "shap":
        used = next((x for x in (est.result.get("ml") or []) if x.get("model_id") == c["id"] and "features" in x), None) if est else None
        if used:
            try:
                s = ml_service.predict(c["id"], used["features"], True)
                text.append(f"For this estimate it predicts {s['prediction']:.4g} {c['unit']} (90 % interval {s['low']:.4g} to {s['high']:.4g}), starting from an average of {s['shap']['base']:.4g}. Positive SHAP values push the prediction up." + ("" if s["in_domain"] else " Some inputs lie outside the training range, so treat this with caution."))
                tabs.append(_table("SHAP contributions for this estimate", ["Feature", "Value", f"SHAP ({c['unit']})"], [[x["label"], str(round(x["value"], 4) if isinstance(x["value"], float) else x["value"]), f"{x['shap']:+.4g}"] for x in s["shap"]["contributions"]]))
            except (ValueError, ml_service.ModelUnavailable) as e:
                text.append(str(e))
        imp = c["explain"]["importance"]
        text.append(f"Across the data, {imp[0]['label']} moves the prediction most, by {imp[0]['mean_abs_shap']:.4g} {c['unit']} on average.")
        tabs.append(_table("Average influence (mean |SHAP|)", ["Feature", c["unit"]], [[x["label"], f"{x['mean_abs_shap']:.4g}"] for x in imp]))
    else:
        text += c["limitations"]
    return {"intent": intent, "text": text, "tables": tabs, "sources": src, "suggestions": EXAMPLES[:4]}
