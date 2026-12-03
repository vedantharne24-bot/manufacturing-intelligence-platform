"""Sheet metal fabrication, welding, hydraulic pressing."""
from math import pi

from . import equations as eq
from .base import Field as F, ProcessDef, ProcessInputError, ProcessResult, Step
from .machining import METALS, _need

CUT_KIND = {"laser": "thermal", "plasma": "thermal", "waterjet": "thermal", "shear": "shear", "punch": "shear"}


def sheet(p, m, mc):
    _need(m, "uts", "shear")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    t, method = p["thickness"], p["cutting_method"]
    lim = mc["limits"].get("max_thickness_mm")
    if lim and t > lim:
        r.violate(f"Thickness {t:g} mm exceeds the machine limit of {lim:g} mm.", "thickness")
    sheet_perimeter = 2 * (p["sheet_length"] + p["sheet_width"])
    thermal = CUT_KIND[method] == "thermal"
    if thermal:
        if not p["cutting_speed"]:
            raise ProcessInputError({"cutting_speed": "Required for laser, plasma and waterjet cutting."})
        speed = p["cutting_speed"] * (p["speed_thickness"] / t if p["speed_thickness"] else 1)
        cut = p["cutting_length"] / (speed * 1000 / 60)
        r.metric("Cutting speed used", speed, "m/min", "entered speed x speed thickness / thickness")
        pierce = (p["holes"] + 1) * p["pierce_time"]
        r.steps = [Step("Profile cutting", cut, "cut length / cutting speed used"), Step("Piercing", pierce, "(holes + 1) x pierce time")]
        r.thermal_power_kw = p["beam_power"] / p["source_efficiency"] if p["beam_power"] else 0.0
        thermal_s = cut + pierce
    else:
        strokes = p["holes"] + (4 if method == "shear" else 1)
        r.steps = [Step("Shear / punch strokes", strokes * p["stroke_time"], "strokes x stroke time")]
        seg = p["cutting_length"] / max(strokes, 1)
        force = eq.shear_force_n(m["shear"], seg, t) / 1000
        r.metric("Shear force per stroke", force, "kN", "tau L t")
        cap = mc["limits"].get("max_force_kn")
        if cap and force > cap:
            r.violate(f"Shear force {force:.0f} kN exceeds the machine capacity of {cap:.0f} kN.", "cutting_length")
        r.shaft_power_kw = force * t / 1000 / p["stroke_time"]       # kN mm = J
        thermal_s = 0
    if p["bends"]:
        v = 8 * t
        fb = eq.v_bend_force_n(m["uts"], p["bend_length"], t, v) / 1000
        cap = mc["limits"].get("max_bend_force_kn") or mc["limits"].get("max_force_kn")
        if cap and fb > cap:
            r.violate(f"Bending force {fb:.0f} kN exceeds the capacity of {cap:.0f} kN.", "bend_length")
        # Punch travel grows with bend angle: s ~ V/2 tan(angle/2)
        from math import radians, tan
        s = v / 2 * tan(radians(min(p["bend_angle"], 150) / 2))
        r.steps.append(Step("Bending", p["bends"] * p["bend_time"], "bends x time per bend"))
        r.metric("V-bend force", fb, "kN", "1.33 UTS L t^2 / V, V = 8 t")
        r.metric("Punch travel", s, "mm", "V/2 tan(angle/2)")
        r.metric("Bend work", p["bends"] * fb * s * .63, "J", "bends x 0.63 F s")
        bend_kw = fb * s * .63 / 1000 / p["bend_time"]
        tot = max(r.process_seconds, 1e-9)
        r.shaft_power_kw = (r.shaft_power_kw * (tot - p["bends"] * p["bend_time"]) + bend_kw * p["bends"] * p["bend_time"]) / tot
    r.steps.append(Step("Handling between operations", max(p["operations"] - 1, 0) * p["handling_time"], "(operations - 1) x handling time"))
    tot = max(r.process_seconds, 1e-9)
    r.thermal_power_kw *= thermal_s / tot
    r.material_kg = p["sheet_length"] * p["sheet_width"] * t * 1e-9 * m["density"]
    holes_area = p["holes"] * pi * p["hole_diameter"] ** 2 / 4
    area = p["sheet_length"] * p["sheet_width"] * p["utilisation"] / 100
    if holes_area >= area:
        r.violate("Hole area is larger than the part area.", "holes")
    r.part_kg = max(area - holes_area, 0) * t * 1e-9 * m["density"]
    r.metric("Sheet perimeter", sheet_perimeter, "mm")
    if thermal and method in ("laser", "plasma"):
        r.consumables = [{"name": "Assist gas", "qty": thermal_s / 60 * p["gas_flow"], "unit": "L", "unit_cost_key": "assist_gas_l"}]
    elif method == "waterjet":
        r.consumables = [{"name": "Abrasive", "qty": thermal_s / 60 * .35, "unit": "kg", "unit_cost_key": "abrasive_kg"}]
        r.assumptions.append("Waterjet abrasive flow assumed 0.35 kg/min.")
    if t > 25 and method == "laser":
        r.warn("Laser cutting above 25 mm is outside common industrial practice.", "thickness")
    r.assumptions += ["V-die opening of 8 x thickness for air bending.", "Cutting speed must come from the machine's cutting chart for the chosen gauge."]
    return r


SHEET = ProcessDef("sheet_metal", "Sheet Metal Fabrication", "Forming", "Cutting, punching and bending of flat sheet.", (
    F("thickness", "Thickness", "mm", 2, 0, 60, group="Sheet", exclusive_min=True),
    F("sheet_length", "Sheet length", "mm", 500, 1, 12000, group="Sheet"),
    F("sheet_width", "Sheet width", "mm", 300, 1, 4000, group="Sheet"),
    F("utilisation", "Sheet utilisation", "%", 85, 1, 100, group="Sheet"),
    F("cutting_method", "Cutting method", "", "laser", type="select", options=(("laser", "Laser"), ("plasma", "Plasma"), ("waterjet", "Abrasive waterjet"), ("shear", "Guillotine shear"), ("punch", "Punch press")), group="Cutting"),
    F("cutting_length", "Cutting length", "mm", 1800, 0, 1e6, group="Cutting", exclusive_min=True),
    F("cutting_speed", "Cutting speed", "m/min", 6, 0, 120, group="Cutting", exclusive_min=True, optional=True, optimizable=True, help="Thermal and waterjet cutting only."),
    F("speed_thickness", "Thickness that speed is for", "mm", 2, 0, 60, group="Cutting", exclusive_min=True, optional=True, help="Speed is scaled as 1 / thickness, an approximation. Leave empty to use the speed as entered."),
    F("beam_power", "Beam / arc power", "kW", 3, 0, 60, group="Cutting", optional=True),
    F("source_efficiency", "Wall-plug efficiency", "", .3, .01, 1, group="Cutting"),
    F("pierce_time", "Pierce time", "s", .6, 0, 60, group="Cutting"),
    F("gas_flow", "Assist gas flow", "L/min", 60, 0, 2000, group="Cutting"),
    F("holes", "Number of holes", "", 8, 0, 5000, "integer", group="Features"),
    F("hole_diameter", "Hole diameter", "mm", 8, 0, 500, group="Features"),
    F("stroke_time", "Time per press stroke", "s", 1.5, .05, 60, group="Features"),
    F("bends", "Number of bends", "", 4, 0, 200, "integer", group="Bending"),
    F("bend_angle", "Bend angle", "deg", 90, 1, 170, group="Bending"),
    F("bend_length", "Bend length", "mm", 300, 1, 6000, group="Bending"),
    F("bend_time", "Time per bend", "s", 8, .2, 300, group="Bending"),
    F("operations", "Number of operations", "", 2, 1, 50, "integer", group="Non-cutting"),
    F("handling_time", "Handling between operations", "s", 20, 0, 600, group="Non-cutting"),
), sheet, METALS, "Varies cutting speed only. Cut quality is not modelled, so keep the upper bound at your supplier's data.", ("Groover ch. 20",))

ETA = {"GMAW": .8, "FCAW": .8, "GTAW": .6, "SMAW": .8, "SAW": 1.0}          # ISO/TR 18491 thermal efficiency
DEPO = {"GMAW": .95, "FCAW": .85, "GTAW": 1.0, "SMAW": .65, "SAW": .99}      # deposition efficiency
GAS = {"GMAW": 16, "FCAW": 16, "GTAW": 10, "SMAW": 0, "SAW": 0}


def welding(p, m, mc):
    proc = p["process"]
    r = ProcessResult([], 0, 0, 0, drive_efficiency=p["source_efficiency"])
    amax = mc["limits"].get("max_current_a")
    if amax and p["current"] > amax:
        r.violate(f"Current {p['current']:g} A exceeds the power source limit of {amax:g} A.", "current")
    leg = p["weld_size"]
    area = leg ** 2 / 2 if p["weld_type"] == "fillet" else p["thickness"] * (p["root_gap"] + p["thickness"] * .577) if p["weld_type"] == "v_groove" else p["thickness"] * p["root_gap"] + .1 * p["thickness"] ** 2
    v = p["travel_speed"]
    if p["speed_basis"] == "deposition" and proc in ("GMAW", "FCAW", "SAW"):
        if not p["wire_feed_speed"]:
            raise ProcessInputError({"wire_feed_speed": "Required for wire-fed processes."})
        v = pi * p["wire_diameter"] ** 2 / 4 * p["wire_feed_speed"] * 1000 / 60 * DEPO[proc] * p["passes"] / (area * 1.1)
    if not v:
        raise ProcessInputError({"travel_speed": "Required for this process or speed basis."})
    arc = eq.arc_time_s(p["weld_length"], v, p["passes"])
    r.steps = [Step("Arc-on time", arc, "passes x weld length / travel speed"),
               Step("Arc-off time", arc * (100 / p["operating_factor"] - 1), "arc time x (1 / operating factor - 1)"),
               Step("Interpass cleaning", (p["passes"] - 1) * p["interpass_time"], "(passes - 1) x interpass time")]
    arc_kw = p["voltage"] * p["current"] / 1000
    r.thermal_power_kw = arc_kw / p["source_efficiency"] * arc / max(r.process_seconds, 1e-9)
    hi = eq.heat_input_kj_mm(p["voltage"], p["current"], v, ETA[proc])
    area = leg ** 2 / 2 if p["weld_type"] == "fillet" else p["thickness"] * (p["root_gap"] + p["thickness"] * .577) if p["weld_type"] == "v_groove" else p["thickness"] * p["root_gap"] + .1 * p["thickness"] ** 2
    r.metric("Travel speed used", v, "mm/s", "wire volume x deposition efficiency x passes / (1.1 joint area), or entered")
    r.derived = {"travel_cm_min": v * 6}
    dep = area * p["weld_length"] * 1e-9 * m["density"] * 1.1
    filler = dep / DEPO[proc]
    if proc in ("GMAW", "FCAW", "SAW"):
        if not p["wire_feed_speed"]:
            raise ProcessInputError({"wire_feed_speed": "Required for wire-fed processes."})
        fed = pi * p["wire_diameter"] ** 2 / 4 * p["wire_feed_speed"] * 1000 / 60 * arc * 1e-9 * m["density"]
        r.metric("Wire fed in arc time", fed * 1000, "g", "pi d^2/4 WFS t rho")
        if fed > 0 and abs(fed - filler) / filler > .5:
            r.warn(f"Wire fed ({fed * 1000:.0f} g) differs by more than 50 % from the joint volume ({filler * 1000:.0f} g). Check weld size, wire feed or travel speed.", "wire_feed_speed")
        filler = fed
    r.material_kg = filler
    r.part_kg = min(dep, filler)
    r.metric("Arc power", arc_kw, "kW", "U I / 1000")
    r.metric("Heat input", hi, "kJ/mm", f"eta U I / (1000 v), eta = {ETA[proc]}")
    r.metric("Joint cross-section", area, "mm2", "from joint type and size")
    r.metric("Filler consumed", filler * 1000, "g")
    if hi > 3:
        r.warn(f"Heat input {hi:.2f} kJ/mm is high for most structural steels; check the WPS limit.", "travel_speed")
    if hi < .2:
        r.warn(f"Heat input {hi:.2f} kJ/mm is low; lack of fusion is possible.", "travel_speed")
    if GAS[proc]:
        r.consumables = [{"name": "Shielding gas", "qty": arc / 60 * GAS[proc], "unit": "L", "unit_cost_key": "shielding_gas_l"}]
    if proc == "SAW":
        r.consumables = [{"name": "Flux", "qty": dep * 1.2, "unit": "kg", "unit_cost_key": "flux_kg"}]
    r.assumptions = ["Material cost covers filler metal only; base plates belong to an earlier operation.", "10 % reinforcement on the theoretical joint volume.",
                     f"Shielding gas flow {GAS[proc]} L/min." if GAS[proc] else "No shielding gas."]
    return r


WELDING = ProcessDef("welding", "Welding", "Joining", "Arc welding time, heat input and filler from WPS parameters.", (
    F("process", "Welding process", "", "GMAW", type="select", options=(("GMAW", "GMAW / MIG-MAG"), ("GTAW", "GTAW / TIG"), ("SMAW", "SMAW / stick"), ("FCAW", "FCAW / flux-cored"), ("SAW", "SAW / submerged arc")), group="Joint"),
    F("thickness", "Material thickness", "mm", 6, .3, 200, group="Joint"),
    F("weld_length", "Weld length", "mm", 300, 0, 1e6, group="Joint", exclusive_min=True),
    F("weld_type", "Weld type", "", "fillet", type="select", options=(("fillet", "Fillet"), ("v_groove", "V-groove butt, 60 deg"), ("square_butt", "Square butt")), group="Joint"),
    F("weld_size", "Fillet leg length", "mm", 5, .5, 50, group="Joint", help="Used for fillet welds."),
    F("root_gap", "Root gap", "mm", 2, 0, 20, group="Joint", help="Used for butt welds."),
    F("current", "Welding current", "A", 180, 1, 2000, group="Arc"),
    F("voltage", "Welding voltage", "V", 22, 5, 60, group="Arc"),
    F("speed_basis", "Travel speed from", "", "deposition", type="select", options=(("deposition", "Wire feed and joint size"), ("entered", "Entered value")), group="Arc", optional=True),
    F("travel_speed", "Travel speed", "mm/s", 7, 0, 100, group="Arc", exclusive_min=True, optional=True, optimizable=True),
    F("passes", "Number of weld passes", "", 1, 1, 200, "integer", group="Arc"),
    F("wire_diameter", "Electrode / wire diameter", "mm", 1.2, .5, 8, group="Electrode"),
    F("wire_feed_speed", "Wire feed speed", "m/min", 5.5, 0, 30, group="Electrode", optional=True, optimizable=True, exclusive_min=True, help="Wire-fed processes only."),
    F("operating_factor", "Operating factor", "%", 35, 1, 100, group="Non-arc", help="Arc time as a share of weld cycle: about 30-40 % manual, 60-80 % robotic."),
    F("interpass_time", "Interpass cleaning", "s", 45, 0, 3600, group="Non-arc"),
    F("source_efficiency", "Power source efficiency", "", .85, .3, 1, group="Arc"),
), welding, ("steel", "stainless", "aluminium", "copper", "brass", "titanium"), "Travel speed is limited by a heat-input window.", ("ISO/TR 18491", "Groover ch. 30"))


def press(p, m, mc):
    _need(m, "uts", "shear")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    avail = eq.ram_force_kn(p["operating_pressure"], p["ram_diameter"])
    if avail > p["press_capacity"] * 1.0001:
        r.violate(f"Pressure x ram area gives {avail:.0f} kN, above the entered press capacity of {p['press_capacity']:.0f} kN.", "operating_pressure")
    lim = mc["limits"].get("max_force_kn")
    if lim and p["press_capacity"] > lim:
        r.violate(f"Press capacity {p['press_capacity']:.0f} kN exceeds the selected machine's {lim:.0f} kN.", "press_capacity")
    if mc["limits"].get("max_pressure_bar") and p["operating_pressure"] > mc["limits"]["max_pressure_bar"]:
        r.violate(f"Operating pressure exceeds the machine limit of {mc['limits']['max_pressure_bar']:g} bar.", "operating_pressure")
    if mc["limits"].get("max_stroke_mm") and p["stroke_length"] > mc["limits"]["max_stroke_mm"]:
        r.violate(f"Stroke exceeds the machine limit of {mc['limits']['max_stroke_mm']:g} mm.", "stroke_length")
    fs = p["forming_stroke"]
    if not fs:
        if p["operation"] == "deep_draw":
            fs = max((p["blank_length"] ** 2 - p["punch_diameter"] ** 2) / (4 * p["punch_diameter"]), 0) + 2 * p["thickness"]
        elif p["operation"] == "blanking":
            fs = 1.5 * p["thickness"]
        else:
            raise ProcessInputError({"forming_stroke": "Required for pressing / compaction."})
    if fs > p["stroke_length"]:
        r.violate("Forming stroke cannot exceed the total stroke.", "forming_stroke")
    t = p["thickness"]
    if p["operation"] == "deep_draw":
        ratio = p["blank_length"] / p["punch_diameter"]
        if ratio <= 1:
            raise ProcessInputError({"punch_diameter": "Punch diameter must be smaller than the blank."})
        need = eq.deep_draw_force_kn(p["punch_diameter"], p["blank_length"], t, m["uts"])
        r.metric("Drawing ratio", ratio, "", "Db / Dp")
        if ratio > 2:
            r.warn(f"Drawing ratio {ratio:.2f} exceeds 2.0: the cup is likely to tear in one draw.", "punch_diameter")
        area = pi * p["blank_length"] ** 2 / 4
    elif p["operation"] == "blanking":
        need = eq.shear_force_n(m["shear"], pi * p["punch_diameter"], t) / 1000
        area = p["blank_length"] * p["blank_width"]
    else:
        need = p["form_pressure"] * p["blank_length"] * p["blank_width"] / 1000
        area = p["blank_length"] * p["blank_width"]
    if need > avail:
        r.violate(f"Required force {need:.0f} kN exceeds the {avail:.0f} kN available at {p['operating_pressure']:g} bar.", "operating_pressure")
    fast = max(p["stroke_length"] - fs, 0)
    ta, tf, tr = fast / p["approach_speed"], fs / p["press_speed"], p["stroke_length"] / p["return_speed"]
    per = ta + tf + p["dwell_time"] + tr
    if p["cycle_time"]:
        if p["cycle_time"] < per * .5:
            r.warn(f"Measured cycle time {p['cycle_time']:g} s is under half of the kinematic estimate {per:.1f} s.", "cycle_time")
        r.steps = [Step("Measured press cycle", p["cycle_time"] * p["strokes"], "strokes x measured cycle time")]
    else:
        n = p["strokes"]
        r.steps = [Step("Fast approach", ta * n, "(stroke - forming stroke) / approach speed"), Step("Forming", tf * n, "forming stroke / pressing speed"),
                   Step("Dwell", p["dwell_time"] * n, "strokes x dwell"), Step("Return", tr * n, "stroke / return speed")]
    work = min(need, avail) * fs * p["strokes"]      # kN mm = J
    r.shaft_power_kw = work / 1000 / max(r.process_seconds, 1e-9)
    r.material_kg = (pi * p["blank_length"] ** 2 / 4 if p["operation"] == "deep_draw" else p["blank_length"] * p["blank_width"]) * t * 1e-9 * m["density"]
    r.part_kg = pi * p["punch_diameter"] ** 2 / 4 * t * 1e-9 * m["density"] if p["operation"] == "blanking" else r.material_kg
    r.part_kg = min(r.part_kg, r.material_kg)
    r.metric("Forming stroke", fs, "mm", "cup height (Db^2 - Dp^2) / 4 Dp + 2 t, 1.5 t for blanking, or entered")
    r.metric("Available ram force", avail, "kN", "p A")
    r.metric("Required force", need, "kN", {"deep_draw": "pi Dp t UTS (Db/Dp - 0.7)", "blanking": "tau pi Dp t", "compaction": "p_form A"}[p["operation"]])
    r.metric("Capacity used", need / p["press_capacity"] * 100, "%")
    r.metric("Forming work", work / 1000, "kJ", "F s per stroke x strokes")
    r.metric("Peak hydraulic power", min(need, avail) * p["press_speed"] / 1000, "kW", "F v")
    r.assumptions = ["Forming force treated as constant over the forming stroke, which overstates the work.", "Press frame and tooling deflection are not modelled."]
    return r


PRESS = ProcessDef("hydraulic_pressing", "Hydraulic Pressing", "Forming", "Deep drawing, blanking or compaction on a hydraulic press.", (
    F("operation", "Operation", "", "deep_draw", type="select", options=(("deep_draw", "Deep drawing (round blank)"), ("blanking", "Blanking"), ("compaction", "Pressing / compaction")), group="Operation"),
    F("blank_length", "Blank length / diameter", "mm", 180, 1, 5000, group="Blank"),
    F("blank_width", "Blank width", "mm", 180, 1, 5000, group="Blank", help="Not used for round blanks."),
    F("thickness", "Material thickness", "mm", 1.5, .05, 100, group="Blank"),
    F("punch_diameter", "Punch diameter", "mm", 100, 1, 5000, group="Operation"),
    F("form_pressure", "Forming pressure on part", "MPa", 40, 0, 2000, group="Operation", help="Used for compaction."),
    F("press_capacity", "Press capacity", "kN", 1000, 1, 1e6, group="Press"),
    F("ram_diameter", "Ram diameter", "mm", 220, 5, 3000, group="Press"),
    F("operating_pressure", "Operating pressure", "bar", 200, 1, 700, group="Press"),
    F("stroke_length", "Stroke length", "mm", 300, 1, 5000, group="Press"),
    F("forming_stroke", "Forming stroke", "mm", None, .1, 5000, group="Press", optional=True, help="Leave empty to calculate from the part; required for compaction."),
    F("approach_speed", "Approach speed", "mm/s", 200, .1, 2000, group="Press", optimizable=True),
    F("press_speed", "Pressing speed", "mm/s", 15, .1, 500, group="Press", optimizable=True),
    F("return_speed", "Return speed", "mm/s", 180, .1, 2000, group="Press", optimizable=True),
    F("dwell_time", "Dwell time", "s", 1, 0, 3600, group="Press"),
    F("strokes", "Number of strokes", "", 1, 1, 500, "integer", group="Operation"),
    F("cycle_time", "Measured cycle time", "s", None, 0, 36000, group="Press", optional=True, exclusive_min=True, help="Leave empty to calculate from kinematics."),
), press, METALS, "Varies ram speeds. Pressing speed can affect part quality, which is not modelled.", ("Groover ch. 20",))
