"""Orchestrates physics, time, energy, cost and model cross-checks for one job."""
from dataclasses import asdict
from sqlalchemy.orm import Session
from ..costing.engine import CostConfig, compute_cost
from ..database.seed import app_settings
from ..energy.engine import EnergyConfig, compute_energy
from ..models.tables import Machine, Material
from ..processes.base import ProcessInputError
from ..processes.data_driven import get_process, is_data_driven
from ..schemas.api import EstimateIn
from .ml_service import planning_predictions
from .timing import JobTiming, compute_time


def material_dict(m: Material):
    return {**(m.props or {}), "id": m.id, "name": m.name, "class": m.material_class, "density": m.density, "price": m.price, "recovery_price": m.recovery_price}


def machine_dict(m: Machine):
    return {c.name: getattr(m, c.name) for c in Machine.__table__.columns}


def resolve(db: Session, req: EstimateIn):
    p = get_process(req.process, db)
    if not p:
        raise ProcessInputError({"process": f"Unsupported process '{req.process}'."})
    mat, mc = db.get(Material, req.material_id), db.get(Machine, req.machine_id)
    if not mat:
        raise ProcessInputError({"material_id": "Material not found."})
    if mat.material_class not in p.material_classes:
        raise ProcessInputError({"material_id": f"{mat.name} ({mat.material_class}) cannot be used for {p.name}."})
    if not mc:
        raise ProcessInputError({"machine_id": "Machine not found."})
    if mc.process != p.id and not is_data_driven(p.id):     # a data-driven process may run on any registered machine
        raise ProcessInputError({"machine_id": f"{mc.name} is not compatible with {p.name}."})
    return p, material_dict(mat), machine_dict(mc), app_settings(db)


def evaluate(p, mat, mc, cfg, req: EstimateIn, inputs: dict) -> dict:
    """Pure evaluation on already validated inputs: used by estimates, optimiser and what-if curves."""
    r = p.compute(inputs, mat, mc)
    j = JobTiming(**req.job.model_dump())
    t = compute_time(r.process_seconds, j, r.tool_life_parts)
    e_in = req.energy
    e = compute_energy(t, mc, r.shaft_power_kw, r.thermal_power_kw, r.drive_efficiency, EnergyConfig(
        e_in.basis, e_in.load_factor or mc["load_factor"], e_in.measured_kwh_per_part,
        cfg["tariff"] if e_in.tariff is None else e_in.tariff, cfg["grid_factor"] if e_in.grid_factor is None else e_in.grid_factor))
    c_in = req.cost
    pick = lambda v, d: d if v is None else v
    c = compute_cost(t, e, r.material_kg, r.part_kg, r.consumables, r.tool_life_parts, CostConfig(
        material_price=pick(c_in.material_price, mat["price"]), scrap_recovery_price=pick(c_in.scrap_recovery_price, mat["recovery_price"]),
        operator_rate=pick(c_in.operator_rate, cfg["operator_rate"]), setup_rate=pick(c_in.setup_rate, cfg["setup_rate"]), inspector_rate=pick(c_in.inspector_rate, cfg["inspector_rate"]),
        machine_rate=mc["hourly_rate"], machine_rate_includes_energy=mc["rate_includes_energy"], machine_rate_includes_maintenance=mc["rate_includes_maintenance"],
        machine_rate_includes_depreciation=mc["rate_includes_depreciation"], depreciation_per_hour=mc["depreciation_per_hour"], maintenance_per_hour=mc["maintenance_per_hour"],
        tool_cost_per_edge=mc["tool_cost_per_edge"], tooling_fixed=c_in.tooling_fixed, consumable_prices=cfg["consumable_prices"],
        overhead_pct=pick(c_in.overhead_pct, cfg["overhead_pct"]), profit_pct=pick(c_in.profit_pct, cfg["profit_pct"])))
    if mc["status"] in ("maintenance", "retired"):
        r.warn(f"{mc['name']} is marked as {mc['status']}.", "machine_id")
    for n in e["notes"]:
        r.warn(n)
    return {"result": r, "time": t, "energy": e, "cost": c}


def run_estimate(db: Session, req: EstimateIn) -> dict:
    p, mat, mc, cfg = resolve(db, req)
    inputs = p.validate(req.inputs)
    ev = evaluate(p, mat, mc, cfg, req, inputs)
    r = ev["result"]
    return {
        "process": p.id, "process_name": p.name, "inputs": inputs, "currency": cfg["currency"],
        "material": {"id": mat["id"], "name": mat["name"], "price": mat["price"]},
        "machine": {"id": mc["id"], "name": mc["name"], "power_kw": mc["power_kw"], "hourly_rate": mc["hourly_rate"], "is_template": mc["is_template"]},
        "feasible": not any(c["level"] == "violation" for c in r.checks), "checks": r.checks,
        "steps": [s.as_dict() for s in r.steps], "metrics": r.metrics, "process_seconds": r.process_seconds,
        "material_kg": r.material_kg, "part_kg": r.part_kg, "tool_life_parts": r.tool_life_parts,
        "time": ev["time"], "energy": ev["energy"], "cost": ev["cost"], "ml": planning_predictions(p.id, inputs, r.derived, mat["class"]),
        "assumptions": r.assumptions + ["Rates, prices and machine data are configured values, not market quotes.", "Results are engineering estimates and have not been validated on a production line."],
        "data_driven": is_data_driven(p.id),
        "sources": {"time": "model trained on uploaded data" if is_data_driven(p.id) else "engineering calculation", "cost": "engineering calculation from configured rates", "energy": "measured input" if ev["energy"]["is_measured"] else "engineering estimate"},
        "job": req.job.model_dump(), "references": list(p.references),
    }


def quantity_curve(db, req: EstimateIn, quantities):
    p, mat, mc, cfg = resolve(db, req)
    inputs = p.validate(req.inputs)
    out = []
    for q in quantities:
        r2 = req.model_copy(update={"job": req.job.model_copy(update={"batch_qty": int(q)})})
        ev = evaluate(p, mat, mc, cfg, r2, inputs)
        out.append({"quantity": int(q), "per_component": ev["cost"]["per_component"], "total": ev["cost"]["total"], "per_component_s": ev["time"]["per_component_s"], "kwh": ev["energy"]["per_component_kwh"]})
    return out


def sensitivity(db, req: EstimateIn, step=.1):
    """One-at-a-time change of each numeric input; returns elasticity-style deltas."""
    p, mat, mc, cfg = resolve(db, req)
    inputs = p.validate(req.inputs)
    base = evaluate(p, mat, mc, cfg, req, inputs)
    out = []
    for f in p.fields:
        v = inputs.get(f.key)
        if f.type not in ("number", "integer") or v in (None, 0):
            continue
        for sgn in (1, -1):
            nv = v * (1 + sgn * step)
            if f.type == "integer":
                nv = v + sgn
            if (f.min is not None and nv < f.min) or (f.max is not None and nv > f.max) or (f.exclusive_min and nv <= f.min):
                continue
            try:
                ev = evaluate(p, mat, mc, cfg, req, {**inputs, f.key: nv})
            except (ProcessInputError, ValueError, ZeroDivisionError):
                continue
            out.append({"key": f.key, "label": f.label, "unit": f.unit, "from": v, "to": nv, "direction": "increase" if sgn > 0 else "decrease", "optimizable": f.optimizable,
                        "time_pct": (ev["time"]["per_component_s"] / base["time"]["per_component_s"] - 1) * 100, "cost_pct": (ev["cost"]["per_component"] / base["cost"]["per_component"] - 1) * 100,
                        "energy_pct": (ev["energy"]["per_component_kwh"] / base["energy"]["per_component_kwh"] - 1) * 100 if base["energy"]["per_component_kwh"] else 0.0,
                        "feasible": not any(c["level"] == "violation" for c in ev["result"].checks)})
    return out


def compare_machines(db, req: EstimateIn):
    from sqlalchemy import select
    out = []
    kind = req.process
    if is_data_driven(req.process) and not db.scalar(select(Machine.id).where(Machine.process == req.process).limit(1)):
        chosen = db.get(Machine, req.machine_id)          # no machine registered for it yet: compare machines of the chosen kind
        kind = chosen.process if chosen else req.process
    q = select(Machine).where(Machine.process == kind)
    for m in db.scalars(q):
        try:
            e = run_estimate(db, req.model_copy(update={"machine_id": m.id}))
            out.append({"machine_id": m.id, "machine": m.name, "status": m.status, "feasible": e["feasible"], "per_component": e["cost"]["per_component"], "total": e["cost"]["total"],
                        "per_component_s": e["time"]["per_component_s"], "kwh": e["energy"]["per_component_kwh"], "issues": [c["message"] for c in e["checks"] if c["level"] == "violation"]})
        except ProcessInputError as x:
            out.append({"machine_id": m.id, "machine": m.name, "status": m.status, "feasible": False, "issues": list(x.errors.values())})
    return sorted(out, key=lambda d: (not d["feasible"], d.get("per_component") or 1e18))
