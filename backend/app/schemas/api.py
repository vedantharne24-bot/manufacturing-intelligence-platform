from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator

Role = Literal["viewer", "engineer", "admin"]


class Register(BaseModel):
    setup_code: str = Field("", max_length=200)
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=10, max_length=200)


class UserPatch(BaseModel):
    role: Role | None = None
    active: bool | None = None


class PasswordChange(BaseModel):
    current: str
    new: str = Field(min_length=10, max_length=200)


class MaterialIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    material_class: str = Field(min_length=1, max_length=40)
    density: float = Field(gt=0, le=30000)
    price: float = Field(ge=0)
    recovery_price: float = Field(0, ge=0)
    props: dict[str, float] = {}
    notes: str = ""


class MachineIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    model: str = ""
    manufacturer: str = ""
    process: str
    power_kw: float = Field(gt=0, le=100000)
    idle_kw: float = Field(0, ge=0)
    efficiency: float = Field(.8, gt=0, le=1)
    load_factor: float = Field(.5, gt=0, le=1)
    capacity: str = ""
    limits: dict[str, float] = {}
    hourly_rate: float = Field(0, ge=0)
    maintenance_per_hour: float = Field(0, ge=0)
    depreciation_per_hour: float = Field(0, ge=0)
    rate_includes_maintenance: bool = False
    rate_includes_depreciation: bool = True
    rate_includes_energy: bool = False
    tool_cost_per_edge: float = Field(0, ge=0)
    status: Literal["available", "in_use", "maintenance", "retired"] = "available"


class JobIn(BaseModel):
    batch_qty: int = Field(100, ge=1, le=10_000_000)
    scrap_rate: float = Field(.02, ge=0, lt=1)
    setup_min: float = Field(30, ge=0, le=10000)
    changeover_min: float = Field(0, ge=0, le=10000)
    load_s: float = Field(20, ge=0, le=86400)
    unload_s: float = Field(15, ge=0, le=86400)
    inspect_s: float = Field(20, ge=0, le=86400)
    inspect_fraction: float = Field(.1, ge=0, le=1)
    inspect_parallel: bool = True
    tool_change_min: float = Field(5, ge=0, le=600)
    operators: float = Field(1, ge=0, le=50)
    setup_operators: float = Field(1, ge=0, le=50)
    attended_fraction: float = Field(1, ge=0, le=1)


class EnergyIn(BaseModel):
    basis: Literal["physics", "load_factor", "measured"] = "physics"
    load_factor: float | None = Field(None, gt=0, le=1)
    measured_kwh_per_part: float | None = Field(None, ge=0)
    tariff: float | None = Field(None, ge=0)
    grid_factor: float | None = Field(None, ge=0)


class CostIn(BaseModel):
    material_price: float | None = Field(None, ge=0)
    scrap_recovery_price: float | None = Field(None, ge=0)
    operator_rate: float | None = Field(None, ge=0)
    setup_rate: float | None = Field(None, ge=0)
    inspector_rate: float | None = Field(None, ge=0)
    tooling_fixed: float = Field(0, ge=0)
    overhead_pct: float | None = Field(None, ge=0, le=1000)
    profit_pct: float | None = Field(None, ge=0, lt=100)


class EstimateIn(BaseModel):
    process: str
    material_id: int
    machine_id: int
    inputs: dict[str, Any]
    job: JobIn = JobIn()
    energy: EnergyIn = EnergyIn()
    cost: CostIn = CostIn()


class SaveEstimate(EstimateIn):
    name: str = Field(min_length=1, max_length=160)


class OptimizeIn(BaseModel):
    estimate: EstimateIn
    objective: Literal["cost", "time", "energy"] = "cost"
    variables: dict[str, tuple[float, float]] = {}
    max_roughness_um: float | None = Field(None, gt=0)
    min_tool_life_min: float | None = Field(None, gt=0)
    heat_input_range: tuple[float, float] | None = None


class OrderIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    process: str
    material_id: int | None = None
    machine_id: int | None = None
    estimate_id: int | None = None
    quantity: int = Field(ge=1, le=10_000_000)
    due_date: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = ""


class OrderPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=160)
    material_id: int | None = None
    machine_id: int | None = None
    estimate_id: int | None = None
    quantity: int | None = Field(None, ge=1, le=10_000_000)
    due_date: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str | None = None
    status: Literal["planned", "in_progress", "completed", "cancelled"] | None = None
    act_time_s: float | None = Field(None, ge=0)
    act_cost: float | None = Field(None, ge=0)
    act_kwh: float | None = Field(None, ge=0)


class PredictIn(BaseModel):
    features: dict[str, Any]


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    estimate_id: int | None = None


class SettingsIn(BaseModel):
    currency: str | None = Field(None, min_length=3, max_length=3)
    tariff: float | None = Field(None, ge=0)
    grid_factor: float | None = Field(None, ge=0)
    operator_rate: float | None = Field(None, ge=0)
    setup_rate: float | None = Field(None, ge=0)
    inspector_rate: float | None = Field(None, ge=0)
    overhead_pct: float | None = Field(None, ge=0, le=1000)
    profit_pct: float | None = Field(None, ge=0, lt=100)
    available_hours_month: float | None = Field(None, gt=0, le=744)
    consumable_prices: dict[str, float] | None = None
    project_name: str | None = None
    organisation: str | None = None


class ModelKind(BaseModel):
    kind: Literal["time", "power", "energy", "other"]
    unit: str = Field("", max_length=30)


class TrainConfig(BaseModel):
    process: str = Field("", max_length=60)               # an existing process id, or empty for a new process
    new_process: str = Field("", max_length=120)
    target: str = Field(min_length=1, max_length=300)
    target_label: str = Field("", max_length=120)
    unit: str = Field("", max_length=30)
    features: list[str] = Field(min_length=1, max_length=200)
    group: str = Field("", max_length=300)
    description: str = Field("", max_length=600)
    kind: Literal["time", "power", "energy", "other"] = "other"   # what the target measures; time models drive estimates of new processes
