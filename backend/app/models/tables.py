from datetime import datetime, timezone
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from ..database.session import Base


def now(): return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="viewer")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class FailedSignIn(Base):
    """Kept in the database so the lock holds across server instances."""
    __tablename__ = "failed_sign_ins"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(200), index=True)
    at: Mapped[float] = mapped_column(Float)


class Material(Base):
    __tablename__ = "materials"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    material_class: Mapped[str] = mapped_column(String(40), index=True)
    density: Mapped[float] = mapped_column(Float)
    price: Mapped[float] = mapped_column(Float)
    recovery_price: Mapped[float] = mapped_column(Float, default=0)
    props: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")


class Machine(Base):
    __tablename__ = "machines"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    model: Mapped[str] = mapped_column(String(120), default="")
    manufacturer: Mapped[str] = mapped_column(String(120), default="")
    process: Mapped[str] = mapped_column(String(40), index=True)
    power_kw: Mapped[float] = mapped_column(Float)
    idle_kw: Mapped[float] = mapped_column(Float, default=0)
    efficiency: Mapped[float] = mapped_column(Float, default=.8)
    load_factor: Mapped[float] = mapped_column(Float, default=.5)
    capacity: Mapped[str] = mapped_column(String(160), default="")
    limits: Mapped[dict] = mapped_column(JSON, default=dict)
    hourly_rate: Mapped[float] = mapped_column(Float, default=0)
    maintenance_per_hour: Mapped[float] = mapped_column(Float, default=0)
    depreciation_per_hour: Mapped[float] = mapped_column(Float, default=0)
    rate_includes_maintenance: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_includes_depreciation: Mapped[bool] = mapped_column(Boolean, default=True)
    rate_includes_energy: Mapped[bool] = mapped_column(Boolean, default=False)
    tool_cost_per_edge: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(20), default="available")
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class Estimate(Base):
    __tablename__ = "estimates"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    process: Mapped[str] = mapped_column(String(40), index=True)
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id", ondelete="SET NULL"), nullable=True)
    machine_id: Mapped[int | None] = mapped_column(ForeignKey("machines.id", ondelete="SET NULL"), nullable=True)
    request: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_no: Mapped[str] = mapped_column(String(30), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    process: Mapped[str] = mapped_column(String(40), index=True)
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id", ondelete="SET NULL"), nullable=True)
    machine_id: Mapped[int | None] = mapped_column(ForeignKey("machines.id", ondelete="SET NULL"), nullable=True)
    estimate_id: Mapped[int | None] = mapped_column(ForeignKey("estimates.id", ondelete="SET NULL"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="planned", index=True)
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    est_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    est_labour_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    est_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    est_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    act_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    act_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    act_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    history: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CadFile(Base):
    __tablename__ = "cad_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    stored: Mapped[str] = mapped_column(String(80))
    geometry: Mapped[dict] = mapped_column(JSON)
    mesh: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)   # kept in the database: hosts wipe local disks on redeploy
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class TrainedModel(Base):
    """A model trained in the app from an uploaded file. Kept in the database: hosts wipe local disks on redeploy."""
    __tablename__ = "trained_models"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    process: Mapped[str] = mapped_column(String(60), index=True)
    process_name: Mapped[str] = mapped_column(String(120))
    source_name: Mapped[str] = mapped_column(String(200))
    card: Mapped[dict] = mapped_column(JSON)
    bundle: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    table: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)   # gzipped CSV of the modelling table
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
