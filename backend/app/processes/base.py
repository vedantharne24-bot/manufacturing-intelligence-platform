"""Shared vocabulary for process definitions: input fields, results, validation."""
from dataclasses import dataclass, field
from typing import Any, Callable


class ProcessInputError(ValueError):
    """Input failed validation. `errors` maps field key -> message."""

    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    unit: str = ""
    default: Any = None
    min: float | None = None
    max: float | None = None
    type: str = "number"            # number | integer | select | boolean
    options: tuple = ()             # (value, label) pairs
    group: str = "Process"
    help: str = ""
    optional: bool = False
    optimizable: bool = False       # may be varied by the optimiser
    exclusive_min: bool = False     # value must be strictly greater than min
    soft_range: tuple | None = None  # (low, high) a model was trained on: allowed when estimating, but the optimiser stays inside it

    def as_dict(self):
        d = dict(self.__dict__)
        d["options"] = [{"value": v, "label": l} for v, l in self.options]
        return d


@dataclass
class Step:
    name: str
    seconds: float
    formula: str = ""

    def as_dict(self):
        return self.__dict__


@dataclass
class ProcessResult:
    """Everything the physics layer knows about making one component."""
    steps: list[Step]
    shaft_power_kw: float                      # power delivered at tool / ram / screw while active
    material_kg: float                         # gross input material per component (before scrap allowance)
    part_kg: float                             # net mass of the component
    thermal_power_kw: float = 0.0              # heater / arc electrical load while active
    drive_efficiency: float = 0.8
    tool_life_parts: float | None = None       # components per tool edge (None = no wear tool)
    consumables: list[dict] = field(default_factory=list)   # {name, qty, unit, price_key | unit_cost}
    checks: list[dict] = field(default_factory=list)        # {level, message, field}
    metrics: list[dict] = field(default_factory=list)       # {label, value, unit, formula}
    derived: dict = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)

    @property
    def process_seconds(self):
        return sum(s.seconds for s in self.steps)

    def warn(self, message, field=None):
        self.checks.append({"level": "warning", "message": message, "field": field})

    def violate(self, message, field=None):
        self.checks.append({"level": "violation", "message": message, "field": field})

    def metric(self, label, value, unit, formula=""):
        self.metrics.append({"label": label, "value": value, "unit": unit, "formula": formula})


@dataclass(frozen=True)
class ProcessDef:
    id: str
    name: str
    family: str
    summary: str
    fields: tuple
    compute: Callable[[dict, dict, dict], ProcessResult]     # (inputs, material, machine)
    material_classes: tuple
    optimize_note: str = ""
    references: tuple = ()
    prefetch: Callable[[list[dict]], None] | None = None     # optional: predicts many input sets at once before they are evaluated one by one

    def validate(self, raw: dict) -> dict:
        errors, out = {}, {}
        known = {f.key: f for f in self.fields}
        for k in raw:
            if k not in known:
                errors[k] = "This parameter does not belong to the selected process."
        for f in self.fields:
            v = raw.get(f.key)
            if v is None or v == "":
                if f.optional:
                    out[f.key] = None
                    continue
                errors[f.key] = "Required."
                continue
            if f.type == "boolean":
                out[f.key] = bool(v)
                continue
            if f.type == "select":
                if v not in [o[0] for o in f.options]:
                    errors[f.key] = f"Choose one of: {', '.join(str(o[0]) for o in f.options)}."
                else:
                    out[f.key] = v
                continue
            try:
                n = float(v)
            except (TypeError, ValueError):
                errors[f.key] = "Must be a number."
                continue
            if n != n or n in (float("inf"), float("-inf")):
                errors[f.key] = "Must be a finite number."
                continue
            if f.min is not None and (n < f.min or (f.exclusive_min and n <= f.min)):
                errors[f.key] = f"Must be {'greater than' if f.exclusive_min else 'at least'} {f.min:g} {f.unit}".strip() + "."
                continue
            if f.max is not None and n > f.max:
                errors[f.key] = f"Must be at most {f.max:g} {f.unit}".strip() + "."
                continue
            if f.type == "integer":
                if n != int(n):
                    errors[f.key] = "Must be a whole number."
                    continue
                n = int(n)
            out[f.key] = n
        if errors:
            raise ProcessInputError(errors)
        return out

    def schema(self):
        return {"id": self.id, "name": self.name, "family": self.family, "summary": self.summary,
                "fields": [f.as_dict() for f in self.fields], "material_classes": list(self.material_classes),
                "references": list(self.references), "optimize_note": self.optimize_note}
