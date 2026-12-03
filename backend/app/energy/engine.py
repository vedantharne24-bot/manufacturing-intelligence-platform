"""Electricity use. `basis` states how active power was obtained so estimates never pass as measurements."""
from dataclasses import dataclass


@dataclass
class EnergyConfig:
    basis: str = "physics"             # physics | load_factor | measured
    load_factor: float = 0.5
    measured_kwh_per_part: float | None = None
    tariff: float = 0.0                # currency / kWh
    grid_factor: float = 0.0           # kgCO2e / kWh


def compute_energy(time: dict, machine: dict, shaft_kw: float, thermal_kw: float, drive_efficiency: float, cfg: EnergyConfig) -> dict:
    if cfg.tariff < 0 or cfg.grid_factor < 0:
        raise ValueError("Tariff and grid factor cannot be negative.")
    h_active, h_idle = time["active_machining_s"] / 3600, time["idle_machine_s"] / 3600
    rated, idle = machine["power_kw"], machine["idle_kw"]
    notes = []
    if cfg.basis == "measured":
        if cfg.measured_kwh_per_part is None or cfg.measured_kwh_per_part < 0:
            raise ValueError("Measured energy per part is required for the measured basis.")
        total = cfg.measured_kwh_per_part * time["starts"]
        idle_e = min(idle * h_idle, total)
        active_e = total - idle_e
        p_active = active_e / h_active if h_active else 0.0
        label = "Measured kWh entered by the user; split between active and idle is estimated."
    elif cfg.basis == "load_factor":
        if not 0 < cfg.load_factor <= 1:
            raise ValueError("Load factor must be between 0 and 1.")
        p_active = rated * cfg.load_factor
        active_e, idle_e = p_active * h_active, idle * h_idle
        total = active_e + idle_e
        label = f"Estimated: rated power {rated:g} kW x assumed load factor {cfg.load_factor:.0%}."
    elif cfg.basis == "physics":
        p_active = idle + shaft_kw / drive_efficiency + thermal_kw
        if p_active > rated + 1e-9:
            notes.append(f"Calculated demand {p_active:.1f} kW exceeds the machine's rated {rated:g} kW. Check parameters or machine selection.")
        active_e, idle_e = p_active * h_active, idle * h_idle
        total = active_e + idle_e
        label = "Estimated from process physics: idle power + shaft power / drive efficiency + heater or arc load."
    else:
        raise ValueError("Unknown energy basis.")
    n = time["starts"] - time["scrapped"]
    return {"basis": cfg.basis, "basis_label": label, "is_measured": cfg.basis == "measured", "active_power_kw": p_active, "idle_power_kw": idle, "peak_power_kw": max(p_active, idle),
            "active_kwh": active_e, "idle_kwh": idle_e, "batch_kwh": total, "per_component_kwh": total / n, "per_operation_kwh": total / time["starts"],
            "cost": total * cfg.tariff, "carbon_kg": total * cfg.grid_factor, "tariff": cfg.tariff, "grid_factor": cfg.grid_factor,
            "useful_share": ((shaft_kw + thermal_kw) * h_active / total) if total and cfg.basis != "measured" else None, "notes": notes,
            "load_factor_actual": p_active / rated if rated else None}
