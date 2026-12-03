"""Every input that should move production time must move it; the rest are listed on purpose."""
import pytest
from backend.app.processes.registry import PROCESSES

SHOULD = {
    "cnc_machining": ["feed_x", "feed_y", "depth_of_cut", "width_of_cut", "removal_volume", "operations", "rapid_distance", "atc_time"],
    "conventional_turning": ["workpiece_diameter", "finished_diameter", "depth_of_cut", "spindle_speed", "feed_rate", "cut_length", "return_time"],
    "milling": ["workpiece_length", "workpiece_width", "stock_to_remove", "depth_of_cut", "spindle_speed", "feed_per_tooth", "teeth", "cutter_diameter"],
    "drilling": ["hole_depth", "holes", "spindle_speed", "feed_rate", "hole_diameter", "position_time"],
    "grinding": ["work_speed", "grinding_depth", "stock_allowance", "spark_out", "grinding_width", "workpiece_length", "cross_feed", "dressing_time"],
    "sheet_metal": ["thickness", "cutting_length", "cutting_speed", "holes", "bends", "bend_time", "operations"],
    "welding": ["weld_length", "weld_size", "wire_diameter", "wire_feed_speed", "operating_factor"],
    "injection_moulding": ["part_weight", "wall_thickness", "cavities", "injection_rate", "pack_time", "melt_temp", "mould_temp", "eject_temp"],
    "compression_moulding": ["cavities", "curing_time", "charge_time", "close_time", "open_time"],
    "plastic_extrusion": ["screw_speed", "screw_diameter", "channel_depth", "die_width", "die_gap", "extrusion_length", "flow_efficiency"],
    "mixing_blending": ["mixing_speed", "target_revolutions", "ingredients", "components_per_batch", "charge_time", "discharge_time"],
    "hydraulic_pressing": ["blank_length", "punch_diameter", "stroke_length", "approach_speed", "press_speed", "return_speed", "dwell_time", "strokes"],
}


@pytest.mark.parametrize("pid,key", [(p, k) for p, ks in SHOULD.items() for k in ks])
def test_time_responds(client, admin, body, pid, key):
    f = next(f for f in PROCESSES[pid].fields if f.key == key)
    run = lambda **o: client.post("/api/estimate", json=body(pid, **o), headers=admin).json()["time"]["per_component_s"]
    base = run()
    vals = [f.default + 1, f.default + 2] if f.type == "integer" else [f.default * .6, f.default * .8, f.default * 1.25]
    got = []
    for v in vals:
        r = client.post("/api/estimate", json=body(pid, **{key: v}), headers=admin)
        if r.status_code == 200: got.append(r.json()["time"]["per_component_s"])
    assert got and any(abs(t - base) > .01 for t in got), (base, got)


def test_turning_passes_from_diameters(client, admin, body):
    s = lambda **o: next(m["value"] for m in client.post("/api/estimate", json=body("conventional_turning", **o), headers=admin).json()["metrics"] if m["label"] == "Passes")
    assert s() == 2 and s(workpiece_diameter=66) == 4 and s(depth_of_cut=3) == 1 and s(finished_diameter=None, passes=5) == 5


def test_cnc_time_from_volume(client, admin, body):
    d = client.post("/api/estimate", json=body("cnc_machining"), headers=admin).json()
    assert d["steps"][0]["seconds"] == pytest.approx(90000 / (2 * 5) / 1000 * 60)


@pytest.mark.parametrize("pid,old", [("conventional_turning", {"finished_diameter": None}), ("milling", {"stock_to_remove": None}), ("grinding", {"stock_allowance": None}), ("cnc_machining", {"removal_volume": None}),
                                     ("welding", {"speed_basis": None}), ("plastic_extrusion", {"output_rate": 40}), ("mixing_blending", {"target_revolutions": None}), ("hydraulic_pressing", {"forming_stroke": 70})])
def test_entered_values_still_work(client, admin, body, pid, old):
    """Estimates saved before this change must recalculate as they were."""
    assert client.post("/api/estimate", json=body(pid, **old), headers=admin).status_code == 200


@pytest.mark.parametrize("pid,bad", [("conventional_turning", {"finished_diameter": None, "passes": None}), ("conventional_turning", {"finished_diameter": 70}), ("milling", {"stock_to_remove": None, "passes": None}), ("cnc_machining", {"removal_volume": None, "path_length": None}), ("mixing_blending", {"target_revolutions": None, "mixing_duration": None}), ("hydraulic_pressing", {"operation": "compaction"})])
def test_missing_basis_explained(client, admin, body, pid, bad):
    assert client.post("/api/estimate", json=body(pid, **bad), headers=admin).status_code == 422
