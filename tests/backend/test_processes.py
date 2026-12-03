import pytest
from backend.app.processes.base import ProcessInputError
from backend.app.processes.registry import PROCESSES
from tests.conftest import defaults

ALL = list(PROCESSES)


def test_twelve(): assert len(ALL) == 12


@pytest.mark.parametrize("pid", ALL)
def test_estimate(client, admin, body, pid):
    r = client.post("/api/estimate", json=body(pid), headers=admin)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["feasible"], d["checks"]
    assert d["process_seconds"] == pytest.approx(sum(s["seconds"] for s in d["steps"])) and d["process_seconds"] > 0
    assert d["cost"]["total"] == pytest.approx(sum(x["amount"] for x in d["cost"]["breakdown"])) and d["energy"]["batch_kwh"] > 0
    assert 0 < d["part_kg"] <= d["material_kg"] * 1.0001


CASES = [(p, f) for p in ALL for f in PROCESSES[p].fields]


@pytest.mark.parametrize("pid,f", CASES, ids=[f"{p}-{f.key}" for p, f in CASES])
def test_every_field_validates(pid, f):
    P, base = PROCESSES[pid], defaults(pid)
    bad = ["abc", float("nan"), float("inf")] if f.type in ("number", "integer") else ["not-an-option"] if f.type == "select" else []
    if f.min is not None:
        bad.append(f.min - 1)
        if f.exclusive_min: bad.append(f.min)
    if f.max is not None: bad.append(f.max * 2 + 1)
    if f.type == "integer": bad.append(1.5)
    if not f.optional: bad.append(None)
    for v in bad:
        with pytest.raises(ProcessInputError) as e:
            P.validate({**base, f.key: v})
        assert f.key in e.value.errors, (f.key, v)


@pytest.mark.parametrize("pid", ALL)
def test_unknown_parameter(pid):
    with pytest.raises(ProcessInputError):
        PROCESSES[pid].validate({**defaults(pid), "bogus": 1})


@pytest.mark.parametrize("pid,over", [
    ("cnc_machining", {"spindle_max": 50000}), ("cnc_machining", {"depth_of_cut": 60, "width_of_cut": 10}), ("conventional_turning", {"spindle_speed": 9000}), ("conventional_turning", {"workpiece_diameter": 900}),
    ("milling", {"width_of_cut": 200}), ("drilling", {"hole_diameter": 100}), ("grinding", {"wheel_speed": 60}), ("sheet_metal", {"thickness": 40}), ("welding", {"current": 900}),
    ("injection_moulding", {"part_weight": 500}), ("injection_moulding", {"projected_area": 5000}), ("compression_moulding", {"pressure": 900}), ("plastic_extrusion", {"output_rate": 5000}),
    ("mixing_blending", {"batch_weight": 5000}), ("hydraulic_pressing", {"operating_pressure": 600}), ("hydraulic_pressing", {"forming_stroke": 400})])
def test_capacity_violations(client, admin, body, pid, over):
    d = client.post("/api/estimate", json=body(pid, **over), headers=admin).json()
    assert not d["feasible"] and any(c["level"] == "violation" for c in d["checks"])


@pytest.mark.parametrize("pid,over", [("cnc_machining", {"feed_x": 0, "feed_y": 0, "feed_z": 0}), ("conventional_turning", {"feed_rate": -.1}), ("drilling", {"feed_rate": 0}), ("welding", {"travel_speed": 0}),
                                      ("welding", {"wire_feed_speed": None}), ("sheet_metal", {"cutting_speed": None}), ("injection_moulding", {"eject_temp": 30}), ("hydraulic_pressing", {"punch_diameter": 300})])
def test_impossible_inputs_422(client, admin, body, pid, over):
    r = client.post("/api/estimate", json=body(pid, **over), headers=admin)
    assert r.status_code == 422 and "errors" in r.json()["detail"]


def test_wrong_material_machine_process(client, admin, body):
    a, b = body("welding"), body("injection_moulding")
    assert client.post("/api/estimate", json={**a, "material_id": b["material_id"]}, headers=admin).status_code == 422
    assert client.post("/api/estimate", json={**a, "machine_id": b["machine_id"]}, headers=admin).status_code == 422
    assert client.post("/api/estimate", json={**a, "process": "casting"}, headers=admin).status_code == 422
    assert client.post("/api/estimate", json={**a, "material_id": 99999}, headers=admin).status_code == 422


@pytest.mark.parametrize("job", [{"batch_qty": 0}, {"batch_qty": -5}, {"batch_qty": 10 ** 9}, {"scrap_rate": 1}, {"setup_min": -1}])
def test_bad_job(client, admin, body, job):
    assert client.post("/api/estimate", json={**body("milling"), "job": job}, headers=admin).status_code == 422


def test_huge_batch_is_finite(client, admin, body):
    d = client.post("/api/estimate", json={**body("milling"), "job": {"batch_qty": 10_000_000}}, headers=admin).json()
    assert d["cost"]["per_component"] > 0 and d["cost"]["total"] < 1e15


def test_turning_reference(client, admin, body):
    d = client.post("/api/estimate", json=body("conventional_turning"), headers=admin).json()
    assert d["steps"][0]["seconds"] == pytest.approx(2 * 153 / (.2 * 800) * 60)


def test_unit_cost_falls_with_quantity(client, admin, body):
    c = client.post("/api/estimate/curve", json=body("milling"), headers=admin).json()
    u = [x["per_component"] for x in c]
    assert u[0] > u[-1]
