"""Manufacturing cost engine. Pure functions; no database, no hidden defaults."""
from dataclasses import dataclass, field
from math import ceil


@dataclass
class CostConfig:
    material_price: float = 0.0            # per kg
    scrap_recovery_price: float = 0.0      # per kg of chips / rejects
    operator_rate: float = 0.0             # per hour
    setup_rate: float = 0.0
    inspector_rate: float = 0.0
    machine_rate: float = 0.0              # per hour of occupancy
    machine_rate_includes_energy: bool = False
    machine_rate_includes_maintenance: bool = False
    machine_rate_includes_depreciation: bool = False
    depreciation_per_hour: float = 0.0
    maintenance_per_hour: float = 0.0
    tool_cost_per_edge: float = 0.0
    tooling_fixed: float = 0.0             # dies, moulds, fixtures charged to this batch
    consumable_prices: dict = field(default_factory=dict)
    overhead_pct: float = 0.0              # on labour + machine
    profit_pct: float = 0.0


LABELS = {"material": "Raw material", "labour": "Processing labour", "machine": "Machine operation", "electricity": "Electricity", "tooling": "Tooling",
          "consumables": "Consumables", "maintenance": "Maintenance allocation", "overhead": "Factory overhead", "inspection": "Inspection", "scrap": "Scrap and wastage", "setup": "Setup labour"}


def compute_cost(time: dict, energy: dict, material_kg: float, part_kg: float, consumables: list, tool_life_parts: float | None, c: CostConfig) -> dict:
    for k in ("material_price", "operator_rate", "machine_rate", "tool_cost_per_edge", "overhead_pct", "tooling_fixed"):
        if getattr(c, k) < 0:
            raise ValueError(f"{k} cannot be negative.")
    n, starts, scrapped = time["starts"] - time["scrapped"], time["starts"], time["scrapped"]
    h = lambda k: time[k] / 3600
    notes = []
    b = {}
    b["material"] = material_kg * n * c.material_price
    waste_kg = max(material_kg - part_kg, 0) * n + material_kg * scrapped
    recovery = waste_kg * c.scrap_recovery_price
    b["scrap"] = material_kg * scrapped * c.material_price - recovery
    b["setup"] = h("setup_labour_s") * c.setup_rate
    b["labour"] = h("processing_labour_s") * c.operator_rate
    b["inspection"] = h("inspection_labour_s") * c.inspector_rate
    rate = c.machine_rate
    if c.machine_rate_includes_depreciation:
        notes.append("Depreciation is already inside the machine rate and is not added again.")
    else:
        rate += c.depreciation_per_hour
    b["machine"] = h("machine_occupancy_s") * rate
    if c.machine_rate_includes_maintenance:
        b["maintenance"] = 0.0
        notes.append("Maintenance is already inside the machine rate and is not added again.")
    else:
        b["maintenance"] = h("machine_occupancy_s") * c.maintenance_per_hour
    if c.machine_rate_includes_energy:
        b["electricity"] = 0.0
        notes.append("Electricity is already inside the machine rate and is not added again.")
    else:
        b["electricity"] = energy["cost"]
    edges = ceil(starts / tool_life_parts - 1e-9) if tool_life_parts else 0
    b["tooling"] = edges * c.tool_cost_per_edge + c.tooling_fixed
    items = []
    for x in consumables:
        price = c.consumable_prices.get(x["unit_cost_key"], 0.0)
        items.append({**x, "unit_cost": price, "cost": x["qty"] * price * starts})
        if not price:
            notes.append(f"No price is set for {x['name']}; it is costed at zero. Set it in Settings.")
    b["consumables"] = sum(i["cost"] for i in items)
    b["overhead"] = (b["labour"] + b["setup"] + b["inspection"] + b["machine"]) * c.overhead_pct / 100
    total = sum(b.values())
    unit = total / n
    if not 0 <= c.profit_pct < 100:
        raise ValueError("Profit margin must be between 0 and 100 %.")
    price = unit / (1 - c.profit_pct / 100)
    rows = sorted(({"key": k, "label": LABELS[k], "amount": v, "share": v / total if total else 0.0} for k, v in b.items()), key=lambda r: -r["amount"])
    return {"breakdown": rows, "total": total, "per_component": unit, "per_operation": total / starts, "selling_price": price, "batch_price": price * n, "profit_pct": c.profit_pct,
            "recovery_value": recovery, "tool_edges": edges, "consumables": items, "waste_kg": waste_kg, "notes": notes}
