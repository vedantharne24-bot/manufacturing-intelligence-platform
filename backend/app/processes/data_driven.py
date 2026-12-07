"""Processes defined only by data: one per new process named on the Train a Model page.

The time per part comes from the process's uploaded time model; power from its power or energy model when
there is one, otherwise from the machine's rated power and load factor. Everything after that (batch timing,
energy, cost) uses the same engines as the physics-based processes.
"""
from .base import Field, ProcessDef, ProcessInputError, ProcessResult, Step
from .registry import PROCESSES

TIME_UNITS = {"s": 1.0, "min": 60.0, "h": 3600.0}
POWER_UNITS = {"W": .001, "kW": 1.0}
ENERGY_UNITS = {"J": 1 / 3.6e6, "kJ": 1 / 3600, "MJ": 1 / 3.6, "Wh": .001, "kWh": 1.0}
UNITS = {"time": TIME_UNITS, "power": POWER_UNITS, "energy": ENERGY_UNITS}
PART = (Field("part_mass_kg", "Finished part mass", "kg", .1, 0, None, group="Part", help="Net mass of one component; used for material cost and reports."),
        Field("stock_mass_kg", "Material input per part", "kg", None, 0, None, group="Part", optional=True, help="Gross material bought per component. Empty: same as the part mass."))
_cache: dict = {}
_memo: dict = {}           # (model id, version, inputs) -> prediction; filled in batches by prefetch


def factor(kind: str, unit: str) -> float | None:
    return UNITS.get(kind, {}).get(unit)


def _role(cards, kind):
    """Most recent model of this kind with a usable unit."""
    xs = [c for c in cards if c.get("kind") == kind and c.get("to_base")]
    return max(xs, key=lambda c: c["trained_at"]) if xs else None


def _fields(cards):
    out, seen = [], {f.key for f in PART}
    for c in sorted(cards, key=lambda c: (c.get("kind") != "time", c["trained_at"])):
        for k in c["numeric"]:
            if k in seen:
                continue
            seen.add(k)
            r = c["ranges"][k]
            whole = k in c.get("integer_features", [])
            out.append(Field(k, c["features"][k], "", round(r["median"]) if whole else float(f"{r['median']:.5g}"), 0 if r["min"] >= 0 else None, None,
                             type="integer" if whole else "number", group="Process", optimizable=True, soft_range=(r["min"], r["max"]),
                             help=f"Trained on {r['min']:.4g} to {r['max']:.4g}. Outside that range the prediction is an extrapolation."))
        for k in c["categorical"]:
            if k in seen:
                continue
            seen.add(k)
            out.append(Field(k, c["features"][k], "", c["levels"][k][0], type="select", options=tuple((v, v) for v in c["levels"][k]), group="Process"))
    return tuple(out) + PART


def _build(pid, cards, classes):
    from ..services import ml_service
    name = cards[0]["process_name"]
    tm, pm, em = _role(cards, "time"), _role(cards, "power"), _role(cards, "energy")

    def key(c, inputs):
        return c["id"], c["version"], tuple((k, inputs.get(k)) for k in c["features"])

    def predict(c, inputs, r, what):
        p = _memo.get(key(c, inputs)) or ml_service.predict(c["id"], {k: inputs.get(k) for k in c["features"]}, c=c)   # card passed in: no database round trip
        if not p["in_domain"]:
            r.warn(f"{what} model: outside its training data for " + ", ".join(o["label"] for o in p["out_of_domain"]) + ". The prediction is an extrapolation.")
        return p

    def compute(inputs, mat, mc):
        if not tm:
            have = "; ".join(f"{c['target_label']} ({ {'quality': 'something else'}.get(c.get('kind'), c.get('kind'))})" for c in cards)
            raise ProcessInputError({"process": f"{name} has no model marked as processing time, so its time and cost cannot be estimated. Its models: {have}. "
                                     "On Train a Model, either change what one of them measures to 'Processing time per part' (if it predicts a time), "
                                     "or train its time column, such as cycle time, and mark it as processing time."})
        r = ProcessResult(steps=[], shaft_power_kw=0.0, material_kg=0.0, part_kg=0.0, drive_efficiency=mc["efficiency"] or .8)
        p = predict(tm, inputs, r, "Time")
        sec = p["prediction"] * tm["to_base"]
        if sec <= 0:
            r.violate(f"The time model predicts {p['prediction']:.3g} {tm['unit']}, which is not a usable processing time for these inputs.")
            sec = 1e-6
        r.steps.append(Step(f"Processing ({tm['target_label']})", sec, f"{tm['algorithm_label']} model trained on uploaded data, test R² {tm['metrics']['test']['r2']:.3f}"))
        r.metric("Predicted processing time", sec, "s", f"90 % interval {max(p['low'], 0) * tm['to_base']:.4g} to {p['high'] * tm['to_base']:.4g} s")
        idle, rated = mc["idle_kw"], mc["power_kw"]
        if pm:
            q = predict(pm, inputs, r, "Power")
            kw, src = q["prediction"] * pm["to_base"], f"{pm['target_label']} model"
        elif em:
            q = predict(em, inputs, r, "Energy")
            kw, src = q["prediction"] * em["to_base"] / (sec / 3600), f"{em['target_label']} model divided by the predicted time"
        else:
            kw, src = rated * mc["load_factor"], f"machine rating {rated:g} kW x load factor {mc['load_factor']:.0%} (no power or energy model for this process)"
        kw = max(kw, 0.0)
        r.shaft_power_kw = max(kw - idle, 0.0) * r.drive_efficiency      # the physics energy basis then gives back kw
        r.metric("Power while processing", kw, "kW", src)
        r.part_kg = inputs["part_mass_kg"]
        r.material_kg = inputs.get("stock_mass_kg") or r.part_kg
        if r.material_kg < r.part_kg:
            r.violate("Material input per part cannot be less than the finished part mass.", "stock_mass_kg")
        r.derived = dict(inputs)
        r.assumptions += [f"{name} is a data-driven process: the processing time is predicted by a model trained on uploaded data, not calculated from physics.",
                          f"Active power: {src}.",
                          "Tool wear and consumables are not modelled for data-driven processes; add fixed tooling under Rates and prices if needed."]
        return r

    def prefetch(many):
        """Predict a whole optimiser generation in one call per model; compute() then reads the results."""
        if len(_memo) > 50000:
            _memo.clear()
        for c in (x for x in (tm, pm, em) if x):
            todo = {key(c, i): {k: i.get(k) for k in c["features"]} for i in many}
            todo = {k: v for k, v in todo.items() if k not in _memo}
            if todo:
                try:
                    _memo.update(zip(todo, ml_service.predict_many(c["id"], list(todo.values()), c)))
                except ValueError:          # a bad input set: compute() reports it for that set alone
                    pass

    summary = (f"Data-driven process from uploaded data. Time per part: {tm['target_label']} model ({tm['algorithm_label']}, test R² {tm['metrics']['test']['r2']:.2f})." if tm
               else "Data-driven process from uploaded data. No processing-time model yet, so it cannot be estimated.")
    return ProcessDef(pid, name, "Data-driven (uploaded data)", summary, _fields(cards), compute, classes,
                      optimize_note="Searches the uploaded models, staying inside the range each input was trained on. Tick only settings you can change on the machine; leave part dimensions fixed.",
                      references=tuple(sorted({f"Uploaded file: {c['source_file']}" for c in cards})), prefetch=prefetch)


def data_processes(db=None) -> dict[str, ProcessDef]:
    from sqlalchemy import select
    from ..database.session import SessionLocal
    from ..models.tables import Material
    from ..services.ml_service import trained_cards
    cards = [c for c in trained_cards() if c["process"] not in PROCESSES]
    if not cards:
        return {}
    if db is None:
        with SessionLocal() as s:
            classes = tuple(sorted(set(s.scalars(select(Material.material_class)))))
    else:
        classes = tuple(sorted(set(db.scalars(select(Material.material_class)))))
    key = (tuple(sorted((c["id"], c["version"], c.get("kind"), c.get("to_base")) for c in cards)), classes)    # a relabelled model rebuilds the process
    if key not in _cache:
        by = {}
        for c in cards:
            by.setdefault(c["process"], []).append(c)
        _cache.clear()
        _cache[key] = {pid: _build(pid, cs, classes) for pid, cs in by.items()}
    return _cache[key]


def all_processes(db=None) -> dict[str, ProcessDef]:
    return {**PROCESSES, **data_processes(db)}


def get_process(pid: str, db=None) -> ProcessDef | None:
    return PROCESSES.get(pid) or data_processes(db).get(pid)


def is_data_driven(pid: str) -> bool:
    return pid not in PROCESSES


def process_name(pid: str, db=None) -> str:
    p = get_process(pid, db)
    return p.name if p else pid.replace("_", " ")
