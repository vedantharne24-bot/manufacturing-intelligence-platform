import pytest
from backend.app.costing.engine import CostConfig, compute_cost
from backend.app.energy.engine import EnergyConfig, compute_energy
from backend.app.services.timing import JobTiming, compute_time

M = {"power_kw": 10, "idle_kw": 2}


def test_time_components_add_up():
    t = compute_time(60, JobTiming(batch_qty=100, setup_min=30, changeover_min=10, load_s=20, unload_s=10, inspect_s=15, inspect_fraction=.1, inspect_parallel=False))
    assert t["machine_occupancy_s"] == 2400 + 2000 + 6000 + 1000 + 150
    assert t["per_component_s"] == t["machine_occupancy_s"] / 100


def test_parallel_inspection_not_on_machine():
    a = compute_time(60, JobTiming(batch_qty=10, inspect_s=30, inspect_parallel=True))
    b = compute_time(60, JobTiming(batch_qty=10, inspect_s=30, inspect_parallel=False))
    assert b["machine_occupancy_s"] - a["machine_occupancy_s"] == 300 and a["inspection_labour_s"] == b["inspection_labour_s"] == 300


def test_unattended_machine_reduces_labour_only():
    a = compute_time(60, JobTiming(batch_qty=10, attended_fraction=1)); b = compute_time(60, JobTiming(batch_qty=10, attended_fraction=.2))
    assert a["machine_occupancy_s"] == b["machine_occupancy_s"] and b["labour_s"] < a["labour_s"]


def test_scrap_and_tool_changes():
    t = compute_time(60, JobTiming(batch_qty=98, scrap_rate=.02, tool_change_min=5), tool_life_parts=25)
    assert t["starts"] == 100 and t["scrapped"] == 2 and t["tool_changes"] == 3 and t["tool_change_s"] == 900


@pytest.mark.parametrize("j", [JobTiming(batch_qty=0), JobTiming(scrap_rate=1), JobTiming(scrap_rate=-.1)])
def test_bad_jobs(j):
    with pytest.raises(ValueError):
        compute_time(60, j)


def T(): return compute_time(3600, JobTiming(batch_qty=1, setup_min=60))


def test_energy_physics_units():
    e = compute_energy(T(), M, 4, 1, .8, EnergyConfig("physics", tariff=10, grid_factor=.5))
    assert e["active_power_kw"] == pytest.approx(2 + 5 + 1) and e["batch_kwh"] == pytest.approx(8 + 2) and e["cost"] == pytest.approx(100) and e["carbon_kg"] == pytest.approx(5)


def test_energy_load_factor_and_measured():
    e = compute_energy(T(), M, 4, 1, .8, EnergyConfig("load_factor", .5)); assert e["batch_kwh"] == pytest.approx(7) and not e["is_measured"]
    e = compute_energy(T(), M, 4, 1, .8, EnergyConfig("measured", measured_kwh_per_part=3)); assert e["batch_kwh"] == 3 and e["is_measured"]
    with pytest.raises(ValueError):
        compute_energy(T(), M, 4, 1, .8, EnergyConfig("measured"))


def test_overload_noted():
    assert compute_energy(T(), M, 20, 0, .8, EnergyConfig())["notes"]


def cost(**k):
    e = {"cost": 50.0}
    return compute_cost(T(), e, 2, 1.5, [], 10, CostConfig(material_price=100, operator_rate=200, setup_rate=300, machine_rate=500, maintenance_per_hour=40, depreciation_per_hour=60, tool_cost_per_edge=80, overhead_pct=10, **k))


def test_cost_hand_calculation():
    c = cost(); b = {r["key"]: r["amount"] for r in c["breakdown"]}
    assert b["material"] == 200 and b["labour"] == 200 and b["setup"] == 300 and b["machine"] == 2 * 560 and b["maintenance"] == 80 and b["electricity"] == 50 and b["tooling"] == 80
    assert b["overhead"] == pytest.approx(.1 * (200 + 300 + 1120)) and c["total"] == pytest.approx(sum(b.values())) and len(b) == 11
    assert sum(r["share"] for r in c["breakdown"]) == pytest.approx(1)


def test_no_double_counting():
    c = cost(machine_rate_includes_energy=True, machine_rate_includes_maintenance=True, machine_rate_includes_depreciation=True)
    b = {r["key"]: r["amount"] for r in c["breakdown"]}
    assert b["electricity"] == 0 and b["maintenance"] == 0 and b["machine"] == 1000 and len(c["notes"]) >= 3


def test_margin_is_on_price():
    c = cost(profit_pct=20); assert c["selling_price"] == pytest.approx(c["per_component"] / .8)
    with pytest.raises(ValueError):
        cost(profit_pct=100)
