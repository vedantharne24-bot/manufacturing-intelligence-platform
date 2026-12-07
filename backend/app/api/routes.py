import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core import security as sec
from ..core.config import settings
from ..database.seed import app_settings
from ..database.session import get_db
from ..models.tables import CadFile, Estimate, Machine, Material, Order, Setting, TrainedModel, User
from ..optimization.optimizer import optimize
from ..processes.data_driven import UNITS, all_processes, factor, get_process, process_name
from ..processes.registry import PROCESSES
from ..reports import builders as rep
from ..schemas import api as S
from ..services import assistant, cad, estimating, ml_service

api = APIRouter(prefix="/api")
viewer, engineer, admin = sec.require("viewer"), sec.require("engineer"), sec.require("admin")


def row(o, **extra):
    d = {c.name: getattr(o, c.name) for c in o.__table__.columns if c.name != "mesh"}
    d.pop("password_hash", None)
    return {**d, **extra}


def need(db, model, id_):
    o = db.get(model, id_)
    if not o:
        raise HTTPException(404, f"{model.__name__} {id_} not found.")
    return o


def commit(db, what):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"A {what} with this name already exists.")


# ---------------------------------------------------------------- auth
@api.get("/auth/status")
def auth_status(db: Session = Depends(get_db)):
    return {"has_users": bool(db.scalar(select(func.count(User.id)))), "allow_registration": settings.allow_registration, "default_role": settings.default_role, "needs_setup_code": bool(settings.setup_code)}


@api.post("/auth/register", status_code=201)
def register(b: S.Register, db: Session = Depends(get_db)):
    first = not db.scalar(select(func.count(User.id)))
    if first and settings.setup_code:
        sec.throttle(db, "setup")
        if not secrets.compare_digest(sec.clean_code(b.setup_code).encode(), settings.setup_code.encode()):
            sec.record_failure(db, "setup")
            raise HTTPException(403, "The setup code is incorrect.")
    if not first and not settings.allow_registration:
        raise HTTPException(403, "Registration is closed. Ask an administrator.")
    u = User(email=b.email.lower(), name=b.name, password_hash=sec.hash_password(b.password), role="admin" if first else settings.default_role)
    db.add(u)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.")
    return {"access_token": sec.create_token(u), "token_type": "bearer", "user": row(u)}


@api.post("/auth/login")
def login(f: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    key = f.username.lower()[:200]
    sec.throttle(db, key)
    u = db.scalar(select(User).where(User.email == key))
    if not u or not u.active or not sec.verify_password(f.password, u.password_hash):
        sec.record_failure(db, key)
        raise HTTPException(401, "Email or password is incorrect.")
    sec.clear_failures(db, key)
    return {"access_token": sec.create_token(u), "token_type": "bearer", "user": row(u)}


@api.get("/auth/me")
def me(u: User = Depends(viewer)): return row(u)


@api.post("/auth/password")
def password(b: S.PasswordChange, u: User = Depends(viewer), db: Session = Depends(get_db)):
    if not sec.verify_password(b.current, u.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    u.password_hash = sec.hash_password(b.new); db.commit()
    return {"ok": True}


@api.get("/users")
def users(_=Depends(admin), db: Session = Depends(get_db)): return [row(u) for u in db.scalars(select(User).order_by(User.id))]


@api.patch("/users/{id_}")
def patch_user(id_: int, b: S.UserPatch, me_: User = Depends(admin), db: Session = Depends(get_db)):
    u = need(db, User, id_)
    if u.id == me_.id and (b.active is False or (b.role and b.role != "admin")):
        raise HTTPException(400, "You cannot remove your own administrator access.")
    for k, v in b.model_dump(exclude_none=True).items():
        setattr(u, k, v)
    db.commit()
    return row(u)


@api.get("/public/facts")
def facts():
    """Counts shown on the start page; nothing user-specific."""
    cards = ml_service.list_cards()
    return {"processes": len(all_processes()), "models": len(cards), "datasets": len({c["dataset"] for c in cards}), "records": sum({c["dataset"]: max(x["n_rows"] for x in cards if x["dataset"] == c["dataset"]) for c in cards}.values()), "weak": sum(c["status"] == "weak" for c in cards)}


# ---------------------------------------------------------------- settings
@api.get("/settings")
def get_settings(_=Depends(viewer), db: Session = Depends(get_db)): return app_settings(db)


@api.put("/settings")
def put_settings(b: S.SettingsIn, _=Depends(admin), db: Session = Depends(get_db)):
    s = db.get(Setting, "app")
    s.value = {**s.value, **b.model_dump(exclude_none=True)}
    db.commit()
    return app_settings(db)


# ---------------------------------------------------------------- reference data
@api.get("/processes")
def processes(_=Depends(viewer), db: Session = Depends(get_db)):
    cards = ml_service.list_cards()
    log = ml_service.catalog()["search_log"]
    out = []
    for p in all_processes(db).values():
        mine = [c for c in cards if c["process"] == p.id]
        out.append({**p.schema(), "models": [{"id": c["id"], "target": c["target_label"], "status": c["status"], "test_r2": c["metrics"]["test"]["r2"], "planning": bool(c["planning"]), "algorithm": c["algorithm_label"]} for c in mine],
                    "model_status": "trained" if mine else "insufficient_data", "search_note": log.get(p.id), "data_driven": p.id not in PROCESSES})
    return out


def _crud(path, model, schema, label, check=None):
    @api.get(f"/{path}", name=f"list_{path}")
    def list_(_=Depends(viewer), db: Session = Depends(get_db)): return [row(x) for x in db.scalars(select(model).order_by(model.name))]

    @api.post(f"/{path}", status_code=201, name=f"create_{path}")
    def create(b: schema, _=Depends(engineer), db: Session = Depends(get_db)):
        if check: check(b)
        o = model(**b.model_dump()); db.add(o); commit(db, label)
        return row(o)

    @api.put(f"/{path}/{{id_}}", name=f"update_{path}")
    def update(id_: int, b: schema, _=Depends(engineer), db: Session = Depends(get_db)):
        if check: check(b)
        o = need(db, model, id_)
        for k, v in b.model_dump().items(): setattr(o, k, v)
        if hasattr(o, "is_template"): o.is_template = False
        commit(db, label)
        return row(o)

    @api.delete(f"/{path}/{{id_}}", status_code=204, name=f"delete_{path}")
    def delete(id_: int, _=Depends(engineer), db: Session = Depends(get_db)):
        db.delete(need(db, model, id_)); db.commit()


def _check_machine(b):
    if not get_process(b.process):
        raise HTTPException(422, {"errors": {"process": "Unknown process."}})


_crud("materials", Material, S.MaterialIn, "material")
_crud("machines", Machine, S.MachineIn, "machine", _check_machine)


# ---------------------------------------------------------------- estimates
@api.post("/estimate")
def estimate(b: S.EstimateIn, _=Depends(viewer), db: Session = Depends(get_db)): return estimating.run_estimate(db, b)


@api.post("/estimate/curve")
def curve(b: S.EstimateIn, _=Depends(viewer), db: Session = Depends(get_db)):
    return estimating.quantity_curve(db, b, [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000])


@api.post("/estimate/sensitivity")
def sens(b: S.EstimateIn, _=Depends(viewer), db: Session = Depends(get_db)): return estimating.sensitivity(db, b)


@api.post("/estimate/machines")
def machines_cmp(b: S.EstimateIn, _=Depends(viewer), db: Session = Depends(get_db)): return estimating.compare_machines(db, b)


@api.post("/estimates", status_code=201)
def save_estimate(b: S.SaveEstimate, u: User = Depends(engineer), db: Session = Depends(get_db)):
    req = S.EstimateIn(**b.model_dump(exclude={"name"}))
    e = Estimate(name=b.name, process=b.process, material_id=b.material_id, machine_id=b.machine_id, request=req.model_dump(), result=estimating.run_estimate(db, req), created_by=u.id)
    db.add(e); db.commit()
    return row(e)


@api.get("/estimates")
def list_estimates(_=Depends(viewer), db: Session = Depends(get_db)): return [row(e) for e in db.scalars(select(Estimate).order_by(Estimate.id.desc()).limit(300))]


@api.get("/estimates/{id_}")
def get_estimate(id_: int, _=Depends(viewer), db: Session = Depends(get_db)): return row(need(db, Estimate, id_))


@api.delete("/estimates/{id_}", status_code=204)
def del_estimate(id_: int, u: User = Depends(engineer), db: Session = Depends(get_db)):
    e = need(db, Estimate, id_)
    if u.role != "admin" and e.created_by != u.id:
        raise HTTPException(403, "Only the person who saved this estimate, or an administrator, can delete it.")
    db.delete(e); db.commit()


@api.post("/optimize")
def run_optimize(b: S.OptimizeIn, _=Depends(engineer), db: Session = Depends(get_db)): return optimize(db, b)


# ---------------------------------------------------------------- models and datasets
@api.get("/models")
def models(_=Depends(viewer)): return ml_service.list_cards()


@api.get("/models/{id_}")
def model(id_: str, _=Depends(viewer)): return ml_service.card(id_)


@api.post("/models/{id_}/predict")
def predict(id_: str, b: S.PredictIn, _=Depends(viewer)): return ml_service.predict(id_, b.features, True)


@api.get("/datasets")
def datasets(_=Depends(viewer)): return ml_service.catalog()


@api.get("/datasets/table/{model_id}")
def dataset_table(model_id: str, offset: int = 0, limit: int = 50, _=Depends(viewer)):
    import pandas as pd
    from ml.paths import PROCESSED
    ml_service.card(model_id)
    f = PROCESSED / f"{model_id}.csv"
    if f.exists():
        d = pd.read_csv(f)
    else:
        import gzip, io
        with ml_service._db() as db:
            t = db.get(TrainedModel, model_id)
            if not t or not t.table:
                raise HTTPException(404, "Processed table not found.")
            d = pd.read_csv(io.BytesIO(gzip.decompress(t.table)))
    page = d.iloc[max(offset, 0): max(offset, 0) + min(max(limit, 1), 200)]
    return {"total": len(d), "columns": list(d.columns), "rows": page.astype(object).where(page.notna(), None).values.tolist()}


# ---------------------------------------------------------------- models trained from uploaded files
async def _read_upload(file: UploadFile):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit: raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    if not data: raise HTTPException(422, "The file is empty.")
    return (file.filename or "data.csv").replace("\\", "/").split("/")[-1][:180], data


@api.post("/training/inspect")
async def training_inspect(file: UploadFile = File(...), _=Depends(engineer)):
    """Reads the table in an uploaded file and describes its columns. Nothing is stored."""
    from fastapi.concurrency import run_in_threadpool
    from ml.training import custom
    name, data = await _read_upload(file)
    df, notes = await run_in_threadpool(custom.read_table, name, data)
    return {"file": name, "notes": notes, **custom.profile(df)}


@api.post("/training/train", status_code=201)
async def training_train(file: UploadFile = File(...), config: str = Form(...), u: User = Depends(engineer), db: Session = Depends(get_db)):
    """Trains, evaluates and registers a model from the uploaded file and the chosen columns."""
    from fastapi.concurrency import run_in_threadpool
    from ml.training import custom
    try:
        cfg = S.TrainConfig.model_validate_json(config)
    except Exception as e:
        raise HTTPException(422, f"The training settings are not valid: {e}")
    name, data = await _read_upload(file)
    if cfg.kind != "other" and factor(cfg.kind, cfg.unit) is None:
        raise HTTPException(422, {"errors": {"unit": f"Choose a {cfg.kind} unit: {', '.join(UNITS[cfg.kind])}."}})
    known = get_process(cfg.process, db) if cfg.process else None
    if known:
        pid, pname = known.id, known.name
    else:
        pname = (cfg.new_process or "").strip()
        if not pname:
            raise HTTPException(422, {"errors": {"new_process": "Name the new process, or choose an existing one."}})
        pid = custom.key_of(pname)[:40]
        if known := get_process(pid, db):
            pname = known.name
    df, _ = await run_in_threadpool(custom.read_table, name, data)
    mid = "u_" + custom.key_of(f"{pid}_{cfg.target_label or cfg.target}")[:52] + "_" + secrets.token_hex(2)
    c, blob, table = await run_in_threadpool(lambda: custom.train(
        df, model_id=mid, process=pid, process_name=pname, target=cfg.target, features=cfg.features, group=cfg.group or None,
        target_label=cfg.target_label.strip(), unit=cfg.unit.strip(), source_name=name, description=cfg.description.strip(), trained_by=u.name,
        kind=cfg.kind, to_base=factor(cfg.kind, cfg.unit)))
    db.add(TrainedModel(id=mid, process=pid, process_name=pname, source_name=name, card=c, bundle=blob, table=table, created_by=u.id))
    db.commit()
    return c


@api.get("/training/models")
def training_models(_=Depends(viewer), db: Session = Depends(get_db)):
    names = {x.id: x.name for x in db.scalars(select(User))}
    return [{"id": t.id, "process": t.process, "process_name": t.process_name, "source_name": t.source_name, "created_at": t.created_at, "created_by": t.created_by,
             "created_by_name": names.get(t.created_by), "target_label": t.card["target_label"], "unit": t.card["unit"], "kind": t.card.get("kind"), "status": t.card["status"],
             "algorithm": t.card["algorithm_label"], "test_r2": t.card["metrics"]["test"]["r2"], "n_rows": t.card["n_rows"]}
            for t in db.scalars(select(TrainedModel).order_by(TrainedModel.created_at.desc()))]


@api.patch("/training/models/{id_}")
def training_relabel(id_: str, b: S.ModelKind, u: User = Depends(engineer), db: Session = Depends(get_db)):
    """Change what a trained model's output measures (time, power, energy or other) and its unit, without retraining."""
    t = db.get(TrainedModel, id_)
    if not t: raise HTTPException(404, "Model not found.")
    if u.role != "admin" and t.created_by != u.id:
        raise HTTPException(403, "Only the person who trained this model, or an administrator, can change it.")
    f = None if b.kind == "other" else factor(b.kind, b.unit)
    if b.kind != "other" and f is None:
        raise HTTPException(422, {"errors": {"unit": f"Choose a {b.kind} unit: {', '.join(UNITS[b.kind])}."}})
    t.card = {**t.card, "kind": "quality" if b.kind == "other" else b.kind, "to_base": f, "unit": b.unit.strip() or t.card["unit"]}
    db.commit()
    return {"id": t.id, "kind": t.card["kind"], "unit": t.card["unit"], "to_base": f}


@api.delete("/training/models/{id_}", status_code=204)
def training_delete(id_: str, u: User = Depends(engineer), db: Session = Depends(get_db)):
    t = db.get(TrainedModel, id_)
    if not t: raise HTTPException(404, "Model not found.")
    if u.role != "admin" and t.created_by != u.id:
        raise HTTPException(403, "Only the person who trained this model, or an administrator, can delete it.")
    db.delete(t); db.commit()


# ---------------------------------------------------------------- orders
@api.get("/orders")
def orders(q: str = "", status: str = "", process: str = "", sort: str = "created_at", desc: bool = True, _=Depends(viewer), db: Session = Depends(get_db)):
    s = select(Order)
    if q: s = s.where(Order.title.ilike(f"%{q}%") | Order.order_no.ilike(f"%{q}%"))
    if status: s = s.where(Order.status == status)
    if process: s = s.where(Order.process == process)
    if sort not in ("created_at", "due_date", "quantity", "est_cost", "title", "status"):
        raise HTTPException(422, "Unsupported sort column.")
    col = getattr(Order, sort)
    return [row(o) for o in db.scalars(s.order_by(col.desc() if desc else col.asc()))]


def _link(db, o: Order):
    """Scale the linked estimate to the order quantity by recalculating it."""
    if not o.estimate_id:
        return
    e = need(db, Estimate, o.estimate_id)
    if e.process != o.process:
        raise HTTPException(422, {"errors": {"estimate_id": "The estimate belongs to another process."}})
    req = S.EstimateIn(**e.request)
    req = req.model_copy(update={"job": req.job.model_copy(update={"batch_qty": o.quantity}), "machine_id": o.machine_id or req.machine_id, "material_id": o.material_id or req.material_id})
    r = estimating.run_estimate(db, req)
    o.machine_id, o.material_id = req.machine_id, req.material_id
    o.est_time_s, o.est_labour_s, o.est_cost, o.est_kwh = r["time"]["batch_completion_s"], r["time"]["labour_s"], r["cost"]["total"], r["energy"]["batch_kwh"]


def _event(o, u, text): o.history = [*(o.history or []), {"at": datetime.now(timezone.utc).isoformat(), "by": u.name, "text": text}]


def _refs(db, o):
    if not get_process(o.process, db): raise HTTPException(422, {"errors": {"process": "Unknown process."}})
    if o.machine_id and need(db, Machine, o.machine_id).process != o.process: raise HTTPException(422, {"errors": {"machine_id": "The machine does not run this process."}})
    if o.material_id: need(db, Material, o.material_id)


@api.post("/orders", status_code=201)
def create_order(b: S.OrderIn, u: User = Depends(engineer), db: Session = Depends(get_db)):
    o = Order(**b.model_dump(), order_no=f"PO-{datetime.now():%y%m%d}-{secrets.token_hex(2).upper()}", history=[])
    _refs(db, o); _link(db, o); _event(o, u, "Order created"); db.add(o); db.commit()
    return row(o)


@api.patch("/orders/{id_}")
def patch_order(id_: int, b: S.OrderPatch, u: User = Depends(engineer), db: Session = Depends(get_db)):
    o = need(db, Order, id_)
    ch = b.model_dump(exclude_unset=True)
    for k in ("title", "quantity", "status", "notes"):
        if k in ch and ch[k] is None: ch.pop(k)
    for k, v in ch.items():
        if getattr(o, k) != v: _event(o, u, f"{k.replace('_', ' ')}: {getattr(o, k)} -> {v}")
        setattr(o, k, v)
    _refs(db, o)
    if {"quantity", "machine_id", "material_id", "estimate_id"} & set(ch): _link(db, o)
    if "status" in ch: o.completed_at = datetime.now(timezone.utc) if ch["status"] == "completed" else None
    db.commit()
    return row(o)


@api.delete("/orders/{id_}", status_code=204)
def delete_order(id_: int, _=Depends(engineer), db: Session = Depends(get_db)):
    db.delete(need(db, Order, id_)); db.commit()


# ---------------------------------------------------------------- analytics
@api.get("/analytics")
def analytics(_=Depends(viewer), db: Session = Depends(get_db)):
    os = [o for o in db.scalars(select(Order)) if o.status != "cancelled"]
    cfg = app_settings(db)
    best = lambda o, k: getattr(o, "act_" + k) if getattr(o, "act_" + k) is not None else (getattr(o, "est_" + k) or 0)
    by = {}
    for o in os:
        d = by.setdefault(o.process, {"process": o.process, "name": process_name(o.process, db), "orders": 0, "quantity": 0, "cost": 0.0, "time_s": 0.0, "kwh": 0.0})
        d["orders"] += 1; d["quantity"] += o.quantity; d["cost"] += best(o, "cost"); d["time_s"] += best(o, "time_s"); d["kwh"] += best(o, "kwh")
    months = {}
    for o in os:
        d = months.setdefault(o.created_at.strftime("%Y-%m"), {"orders": 0, "quantity": 0, "cost": 0.0, "kwh": 0.0, "time_s": 0.0})
        d["orders"] += 1; d["quantity"] += o.quantity; d["cost"] += best(o, "cost"); d["kwh"] += best(o, "kwh"); d["time_s"] += best(o, "time_s")
    cut = datetime.now(timezone.utc) - timedelta(days=30)
    util = {}
    for o in os:
        at = o.created_at if o.created_at.tzinfo else o.created_at.replace(tzinfo=timezone.utc)
        if o.machine_id and at >= cut: util[o.machine_id] = util.get(o.machine_id, 0) + best(o, "time_s") / 3600
    names = {m.id: m.name for m in db.scalars(select(Machine))}
    avp = [{"order": o.order_no, "title": o.title, "process": o.process, "est_time_s": o.est_time_s, "act_time_s": o.act_time_s, "est_cost": o.est_cost, "act_cost": o.act_cost, "est_kwh": o.est_kwh, "act_kwh": o.act_kwh} for o in os if any(v is not None for v in (o.act_time_s, o.act_cost, o.act_kwh))]
    eff = [(o.est_time_s, o.act_time_s) for o in os if o.est_time_s and o.act_time_s]
    cost_parts = {}
    for o in os:
        e = db.get(Estimate, o.estimate_id) if o.estimate_id else None
        if e and e.result["cost"]["total"]:
            for x in e.result["cost"]["breakdown"]: cost_parts[x["label"]] = cost_parts.get(x["label"], 0) + x["share"] * (o.est_cost or 0)
    tot = lambda k: sum(best(o, k) for o in os)
    qty = sum(o.quantity for o in os)
    procs = list(by.values())
    return {"currency": cfg["currency"], "orders": len(os), "completed": sum(o.status == "completed" for o in os), "quantity": qty, "total_cost": tot("cost"), "total_time_s": tot("time_s"), "total_labour_s": sum(o.est_labour_s or 0 for o in os), "total_kwh": tot("kwh"),
            "cost_per_component": tot("cost") / qty if qty else None, "carbon_kg": tot("kwh") * cfg["grid_factor"], "recorded_orders": len(avp), "by_process": procs, "monthly": [{"month": k, **v} for k, v in sorted(months.items())],
            "utilisation": [{"machine": names.get(k, "removed"), "hours": v, "share": v / cfg["available_hours_month"]} for k, v in sorted(util.items(), key=lambda x: -x[1])], "available_hours_month": cfg["available_hours_month"],
            "efficiency": sum(a for a, _ in eff) / sum(b for _, b in eff) if eff else None, "actual_vs_estimated": avp, "cost_breakdown": sorted(({"label": k, "amount": v} for k, v in cost_parts.items()), key=lambda d: -d["amount"]),
            "most_expensive_process": max(procs, key=lambda d: d["cost"])["name"] if procs else None, "most_time_consuming_process": max(procs, key=lambda d: d["time_s"])["name"] if procs else None,
            "basis": "Recorded actuals where present, otherwise estimates. Labour is always estimated."}


@api.get("/energy/summary")
def energy_summary(_=Depends(viewer), db: Session = Depends(get_db)):
    es = list(db.scalars(select(Estimate).order_by(Estimate.id.desc()).limit(100)))
    return {"estimates": [{"id": e.id, "name": e.name, "process": e.process, "process_name": e.result["process_name"], "machine": e.result["machine"]["name"], "quantity": e.result["job"]["batch_qty"], "part_kg": e.result["part_kg"], "currency": e.result["currency"], **e.result["energy"]} for e in es],
            "measured": [{"order": o.order_no, "process": o.process, "est_kwh": o.est_kwh, "act_kwh": o.act_kwh} for o in db.scalars(select(Order).where(Order.act_kwh.is_not(None)))]}


@api.post("/assistant")
def ask(b: S.AskIn, _=Depends(viewer), db: Session = Depends(get_db)): return assistant.answer(db, b.question, b.estimate_id)


# ---------------------------------------------------------------- CAD
@api.post("/cad", status_code=201)
async def upload_cad(file: UploadFile = File(...), u: User = Depends(engineer), db: Session = Depends(get_db)):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit: raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    if not data: raise HTTPException(422, "The file is empty.")
    name = (file.filename or "part").replace("\\", "/").split("/")[-1][:180]
    from fastapi.concurrency import run_in_threadpool
    mesh, g = await run_in_threadpool(cad.load, name, data)
    c = CadFile(name=name, stored="", geometry=g, mesh=mesh.export(file_type="stl"), created_by=u.id); db.add(c); db.commit()
    return row(c)


@api.get("/cad")
def list_cad(_=Depends(viewer), db: Session = Depends(get_db)): return [row(c) for c in db.scalars(select(CadFile).order_by(CadFile.id.desc()).limit(50))]


@api.get("/cad/{id_}/mesh")
def cad_mesh(id_: int, _=Depends(viewer), db: Session = Depends(get_db)):
    c = need(db, CadFile, id_)
    if c.mesh: return Response(c.mesh, media_type="model/stl")
    f = settings.storage_dir / "cad" / c.stored          # parts uploaded before meshes moved into the database
    if not c.stored or not f.is_file(): raise HTTPException(404, "Mesh file is missing.")
    return Response(f.read_bytes(), media_type="model/stl")


@api.delete("/cad/{id_}", status_code=204)
def del_cad(id_: int, _=Depends(engineer), db: Session = Depends(get_db)):
    c = need(db, CadFile, id_)
    if c.stored: (settings.storage_dir / "cad" / c.stored).unlink(missing_ok=True)
    db.delete(c); db.commit()


# ---------------------------------------------------------------- reports
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _file(data, mt, name): return Response(data, media_type=mt, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@api.get("/reports/estimate/{id_}.pdf")
def r1(id_: int, _=Depends(viewer), db: Session = Depends(get_db)): return _file(rep.estimate_pdf(need(db, Estimate, id_), app_settings(db)), "application/pdf", f"estimate-{id_}.pdf")


@api.get("/reports/estimate/{id_}.xlsx")
def r2(id_: int, _=Depends(viewer), db: Session = Depends(get_db)): return _file(rep.estimate_xlsx(need(db, Estimate, id_), app_settings(db)), XLSX, f"costing-{id_}.xlsx")


@api.get("/reports/orders.csv")
def r3(_=Depends(viewer), db: Session = Depends(get_db)): return _file(rep.orders_csv(list(db.scalars(select(Order).order_by(Order.id)))), "text/csv", "production-records.csv")


@api.get("/reports/comparison.pdf")
def r4(ids: str, _=Depends(viewer), db: Session = Depends(get_db)):
    try: keys = [int(x) for x in ids.split(",")][:5]
    except ValueError: raise HTTPException(422, "ids must be a comma-separated list of estimate numbers.")
    if len(keys) < 2: raise HTTPException(422, "Choose at least two estimates.")
    return _file(rep.comparison_pdf([need(db, Estimate, k) for k in keys], app_settings(db)), "application/pdf", "process-comparison.pdf")


@api.get("/reports/energy.xlsx")
def r5(_=Depends(viewer), db: Session = Depends(get_db)): return _file(rep.energy_xlsx(list(db.scalars(select(Estimate))), list(db.scalars(select(Order))), app_settings(db)), XLSX, "energy-report.xlsx")


@api.get("/reports/model/{id_}.pdf")
def r6(id_: str, _=Depends(viewer), db: Session = Depends(get_db)): return _file(rep.model_pdf(ml_service.card(id_), app_settings(db)), "application/pdf", f"model-{id_}.pdf")


@api.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok", "models": len(ml_service.list_cards())}
