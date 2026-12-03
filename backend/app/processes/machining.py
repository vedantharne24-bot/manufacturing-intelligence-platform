"""CNC machining, turning, milling, drilling, grinding."""
from math import ceil, pi, radians, sin, tan

from . import equations as eq
from .base import Field as F, ProcessDef, ProcessResult, Step

METALS = ("steel", "stainless", "hardened_tool_steel", "aluminium", "cast_iron", "copper", "brass", "titanium")


def _need(material, *keys):
    from .base import ProcessInputError
    miss = [k for k in keys if material.get(k) is None]
    if miss:
        raise ProcessInputError({"material_id": f"Material '{material['name']}' has no value for {', '.join(miss)}, needed by this process. Add it under Materials & Machines."})


def _rpm_check(r, rpm, machine, field="spindle_speed"):
    lim = machine["limits"].get("max_rpm")
    if lim and rpm > lim:
        r.violate(f"Spindle speed {rpm:.0f} rpm exceeds the machine limit of {lim:.0f} rpm.", field)


def _power_check(r, machine):
    cap = machine["power_kw"] * machine["efficiency"]
    if r.shaft_power_kw > cap:
        r.violate(f"Required cutting power {r.shaft_power_kw:.2f} kW exceeds the {cap:.2f} kW available at the spindle ({machine['power_kw']:g} kW x {machine['efficiency']:.0%}).")


def _tool_life(r, vc, material, minutes_per_part):
    t = eq.taylor_life_min(vc, material["taylor_c"], material["taylor_n"])
    r.metric("Tool life (Taylor)", t, "min", "T = (C / vc)^(1/n)")
    r.tool_life_parts = max(t / minutes_per_part, 1e-6) if minutes_per_part > 0 else None
    if t < 5:
        r.warn(f"Predicted tool life is only {t:.1f} min. Lower the cutting speed.", "cutting_speed")


# --------------------------------------------------------------------- CNC
def cnc(p, m, mc):
    _need(m, "kc11", "mc", "taylor_c", "taylor_n")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    fv = eq.feed_vector_3d(p["feed_x"], p["feed_y"], p["feed_z"])
    if fv <= 0:
        from .base import ProcessInputError
        raise ProcessInputError({"feed_x": "At least one axis feed must be greater than zero."})
    if p["spindle_mean"] > p["spindle_max"]:
        r.violate("Mean spindle velocity cannot exceed the maximum spindle velocity.", "spindle_mean")
    _rpm_check(r, p["spindle_max"], mc, "spindle_max")
    vc = eq.cutting_speed(p["tool_diameter"], p["spindle_mean"])
    if abs(vc - p["cutting_speed"]) / p["cutting_speed"] > .15:
        r.warn(f"Entered cutting speed {p['cutting_speed']:.0f} m/min does not match pi D n = {vc:.0f} m/min from the mean spindle velocity. The kinematic value is used.", "cutting_speed")
    lim = mc["limits"].get("max_feed_mm_min")
    if lim and fv > lim:
        r.violate(f"3D feed {fv:.0f} mm/min exceeds the machine limit of {lim:.0f} mm/min.", "feed_x")
    if p["width_of_cut"] > p["tool_diameter"]:
        r.violate("Width of cut cannot exceed the tool diameter.", "width_of_cut")
    path = (p["path_length"] or 0) * p["operations"]
    if p["removal_volume"]:
        path = p["removal_volume"] * 1000 / (p["depth_of_cut"] * p["width_of_cut"])
    elif not p["path_length"]:
        from .base import ProcessInputError
        raise ProcessInputError({"removal_volume": "Give the volume to remove, or a toolpath length."})
    cut = path / fv * 60
    rapid = p["operations"] * p["rapid_distance"] / p["rapid_rate"] * 60
    r.steps = [Step("Cutting", cut, "path / |F|; path = volume / (ap ae), or operations x entered path length"), Step("Rapid positioning", rapid, "operations x rapid distance / rapid rate"),
               Step("In-cycle tool changes", (p["operations"] - 1) * p["atc_time"], "(operations - 1) x ATC time")]
    fz = fv / (p["teeth"] * p["spindle_mean"])
    h = max(eq.milling_mean_chip(fz, min(p["width_of_cut"], p["tool_diameter"]), p["tool_diameter"]), 1e-4)
    kc = eq.kienzle_kc(m["kc11"], m["mc"], h)
    q = p["depth_of_cut"] * p["width_of_cut"] * fv
    r.shaft_power_kw = eq.cutting_power_kw(q, kc) * (cut / max(r.process_seconds, 1e-9))
    peak = eq.cutting_power_kw(q, kc)
    cap = mc["power_kw"] * mc["efficiency"]
    if peak > cap:
        r.violate(f"Cutting power {peak:.2f} kW exceeds the {cap:.2f} kW available at the spindle.", "depth_of_cut")
    r.material_kg = p["stock_volume"] * 1e-6 * m["density"]
    removed = q / 60 * cut / 1000 * 1e-6 * m["density"]
    if removed > r.material_kg:
        r.violate("The toolpath removes more material than the stock contains. Check path length, depth, width or stock volume.", "path_length")
    r.part_kg = max(r.material_kg - removed, 0)
    _tool_life(r, vc, m, cut / 60)
    r.metric("Total toolpath length", path, "mm", "V / (ap ae) when a volume is given")
    r.metric("3D feed vector", fv, "mm/min", "F = sqrt(X^2 + Y^2 + Z^2)")
    r.metric("Feed per tooth", fz, "mm", "F / (z n)")
    r.metric("Cutting speed", vc, "m/min", "pi D n / 1000")
    r.metric("Material removal rate", q / 1000, "cm3/min", "ap ae F")
    r.metric("Specific cutting force", kc, "N/mm2", "kc = kc1.1 h^-mc")
    r.metric("Peak cutting power", peak, "kW", "Q kc / 60e6")
    if fz > .5:
        r.warn(f"Feed per tooth {fz:.2f} mm is above the usual range for solid or indexable end mills.", "feed_x")
    r.derived = {"vc": vc}
    r.assumptions = ["Peripheral milling engagement with mean chip thickness fz sqrt(ae/D).", "Acceleration and corner slow-down are not modelled; real cycle time is usually longer."]
    return r


CNC = ProcessDef("cnc_machining", "CNC Machining", "Material removal", "Multi-axis milling from toolpath length and axis feeds.", (
    F("spindle_max", "Maximum spindle velocity", "rpm", 8000, 1, 60000, group="Kinematics"),
    F("spindle_mean", "Mean spindle velocity", "rpm", 4000, 1, 60000, group="Kinematics", optimizable=True),
    F("feed_x", "X-axis feed", "mm/min", 800, 0, 60000, group="Kinematics", optimizable=True),
    F("feed_y", "Y-axis feed", "mm/min", 600, 0, 60000, group="Kinematics", optimizable=True),
    F("feed_z", "Z-axis feed", "mm/min", 0, 0, 30000, group="Kinematics"),
    F("cutting_speed", "Cutting speed", "m/min", 125, 0, 3000, group="Kinematics", exclusive_min=True, help="Checked against pi D n."),
    F("tool_diameter", "Tool diameter", "mm", 10, .1, 200, group="Tool"),
    F("teeth", "Number of teeth", "", 4, 1, 40, "integer", group="Tool"),
    F("depth_of_cut", "Depth of cut", "mm", 2, 0, 100, group="Engagement", exclusive_min=True),
    F("width_of_cut", "Width of cut", "mm", 5, 0, 200, group="Engagement", exclusive_min=True),
    F("removal_volume", "Volume to remove", "cm3", 90, 0, 1e6, group="Geometry", exclusive_min=True, optional=True, help="Sets the toolpath from depth and width of cut. Leave empty to enter a toolpath length."),
    F("path_length", "Toolpath length per operation", "mm", 3000, 0, 1e7, group="Geometry", exclusive_min=True, optional=True, help="Used when no volume is given."),
    F("operations", "Number of operations", "", 3, 1, 200, "integer", group="Geometry"),
    F("stock_volume", "Stock volume", "cm3", 400, 0, 1e6, group="Geometry", exclusive_min=True),
    F("rapid_distance", "Rapid distance per operation", "mm", 600, 0, 1e6, group="Non-cutting"),
    F("rapid_rate", "Rapid traverse rate", "mm/min", 20000, 1, 120000, group="Non-cutting"),
    F("atc_time", "Automatic tool change", "s", 6, 0, 120, group="Non-cutting"),
), cnc, METALS, "Varies spindle velocity and X/Y feeds. Depth of cut stays fixed because it would change the part.", ("Groover ch. 22", "Kienzle model"))


def turning(p, m, mc):
    _need(m, "kc11", "mc", "taylor_c", "taylor_n")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    n, f, ap, d = p["spindle_speed"], p["feed_rate"], p["depth_of_cut"], p["workpiece_diameter"]
    _rpm_check(r, n, mc)
    passes = p["passes"]
    if p["finished_diameter"]:
        if p["finished_diameter"] >= d:
            from .base import ProcessInputError
            raise ProcessInputError({"finished_diameter": "Must be smaller than the workpiece diameter."})
        passes = ceil((d - p["finished_diameter"]) / (2 * ap) - 1e-9)
    elif not passes:
        from .base import ProcessInputError
        raise ProcessInputError({"finished_diameter": "Give a finished diameter, or a number of passes."})
    if not p["finished_diameter"] and 2 * ap * passes >= d:
        r.violate("Total radial depth removes the whole diameter.", "depth_of_cut")
    for key, lab, val in (("max_diameter_mm", "diameter", d), ("max_length_mm", "length", p["workpiece_length"])):
        lim = mc["limits"].get(key)
        if lim and val > lim:
            r.violate(f"Workpiece {lab} {val:g} mm exceeds the machine limit of {lim:g} mm.", f"workpiece_{lab}")
    ld = p["workpiece_length"] / d
    if ld > 10:
        r.warn(f"Length/diameter ratio {ld:.1f} is above 10: use a steady rest.", "workpiece_length")
    L = p["cut_length"] + p["approach"]
    if p["cut_length"] > p["workpiece_length"]:
        r.violate("Cut length cannot exceed the workpiece length.", "cut_length")
    t = eq.turning_time_min(L, f, n) * 60 * passes
    ret = passes * p["return_time"]
    r.steps = [Step("Turning", t, "passes x (cut length + approach) / (f n)"), Step("Tool return", ret, "passes x return time")]
    vc = eq.cutting_speed(d, n)
    k = radians(p["approach_angle"])
    h = f * sin(k)
    kc = eq.kienzle_kc(m["kc11"], m["mc"], h) * (1 - p["rake_angle"] / 100)
    q = vc * 1000 * ap * f
    peak = eq.cutting_power_kw(q, kc)
    r.shaft_power_kw = peak * t / (t + ret)
    cap = mc["power_kw"] * mc["efficiency"]
    if peak > cap:
        r.violate(f"Cutting power {peak:.2f} kW exceeds the {cap:.2f} kW available at the spindle.", "depth_of_cut")
    r.material_kg = pi / 4 * d * d * p["workpiece_length"] * 1e-9 * m["density"]
    d2 = p["finished_diameter"] or max(d - 2 * ap * passes, 0)
    r.part_kg = r.material_kg - pi / 4 * (d * d - d2 * d2) * min(p["cut_length"], p["workpiece_length"]) * 1e-9 * m["density"]
    _tool_life(r, vc, m, t / 60)
    r.metric("Cutting speed", vc, "m/min", "pi D n / 1000")
    r.metric("Passes", passes, "", "ceil((D - finished D) / (2 ap))")
    r.metric("Feed velocity", f * n, "mm/min", "f n")
    r.metric("Material removal rate", q / 1000, "cm3/min", "vc ap f")
    r.metric("Specific cutting force", kc, "N/mm2", "kc1.1 h^-mc (1 - rake/100)")
    r.metric("Main cutting force", kc * ap * f, "N", "kc ap f")
    r.metric("Peak cutting power", peak, "kW", "Q kc / 60e6")
    r.metric("Ideal roughness Ra", eq.ideal_roughness_ra_um(f, p["nose_radius"]), "um", "f^2 / (32 r) x 1000")
    r.metric("Finished diameter", d2, "mm", "entered, or D - 2 ap passes")
    if f > .8 * p["nose_radius"]:
        r.warn("Feed above 80 % of the nose radius gives a poor surface and risks edge breakage.", "feed_rate")
    r.derived = {"vc": vc, "chip_area": ap * f}
    r.assumptions = ["Constant spindle speed; cutting speed is taken at the starting diameter.", "Sharp tool: flank wear raises force and power."]
    return r


def milling(p, m, mc):
    _need(m, "kc11", "mc", "taylor_c", "taylor_n")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    n, D = p["spindle_speed"], p["cutter_diameter"]
    _rpm_check(r, n, mc)
    vf = eq.milling_feed_mm_min(p["feed_per_tooth"], p["teeth"], n)
    lim = mc["limits"].get("max_feed_mm_min")
    if lim and vf > lim:
        r.violate(f"Table feed {vf:.0f} mm/min exceeds the machine limit of {lim:.0f} mm/min.", "feed_per_tooth")
    ae = p["width_of_cut"]
    if ae > D:
        r.violate("Width of cut cannot exceed the cutter diameter.", "width_of_cut")
    passes, removed_h = p["passes"], p["depth_of_cut"] * (p["passes"] or 0)
    if p["stock_to_remove"]:
        passes, removed_h = ceil(p["stock_to_remove"] / p["depth_of_cut"] - 1e-9), p["stock_to_remove"]
    elif not passes:
        from .base import ProcessInputError
        raise ProcessInputError({"stock_to_remove": "Give the height to remove, or a number of passes."})
    if removed_h > p["workpiece_height"]:
        r.violate("Height to remove is larger than the workpiece height.", "passes")
    tracks = ceil(p["workpiece_width"] / ae - 1e-9)
    L = p["workpiece_length"] + D / 2 + p["overtravel"]
    t = passes * tracks * L / vf * 60
    ret = passes * tracks * L / p["rapid_rate"] * 60
    r.steps = [Step("Milling", t, "passes x tracks x (L + D/2 + overtravel) / (fz z n)"), Step("Return strokes", ret, "passes x tracks x L / rapid rate")]
    h = max(eq.milling_mean_chip(p["feed_per_tooth"], min(ae, D), D), 1e-4)
    kc = eq.kienzle_kc(m["kc11"], m["mc"], h)
    q = p["depth_of_cut"] * ae * vf
    peak = eq.cutting_power_kw(q, kc)
    r.shaft_power_kw = peak * t / (t + ret)
    cap = mc["power_kw"] * mc["efficiency"]
    if peak > cap:
        r.violate(f"Cutting power {peak:.2f} kW exceeds the {cap:.2f} kW available at the spindle.", "depth_of_cut")
    r.material_kg = p["workpiece_length"] * p["workpiece_width"] * p["workpiece_height"] * 1e-9 * m["density"]
    r.part_kg = r.material_kg * max(1 - removed_h / p["workpiece_height"], 0)
    vc = eq.cutting_speed(D, n)
    _tool_life(r, vc, m, t / 60)
    r.metric("Table feed", vf, "mm/min", "fz z n")
    r.metric("Cutting speed", vc, "m/min", "pi D n / 1000")
    r.metric("Passes", passes, "", "ceil(height to remove / ap)")
    r.metric("Tracks per layer", tracks, "", "ceil(W / ae)")
    r.metric("Material removal rate", q / 1000, "cm3/min", "ap ae vf")
    r.metric("Specific cutting force", kc, "N/mm2", "kc1.1 hm^-mc")
    r.metric("Peak cutting power", peak, "kW", "Q kc / 60e6")
    r.derived = {"vc": vc}
    r.assumptions = ["One-way face/slab milling over the full top surface.", "Approach allowance of half the cutter diameter."]
    return r


POINT = {"hss_twist": 118, "carbide": 140, "indexable": 170}
DRILL_TAYLOR = {"hss_twist": 0.3, "carbide": 1.0, "indexable": 1.0}   # fraction of carbide Taylor constant


def drilling(p, m, mc):
    _need(m, "kc11", "mc", "taylor_c", "taylor_n")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    D, n, f = p["hole_diameter"], p["spindle_speed"], p["feed_rate"]
    _rpm_check(r, n, mc)
    if mc["limits"].get("max_drill_mm") and D > mc["limits"]["max_drill_mm"]:
        r.violate(f"Hole diameter {D:g} mm exceeds the machine's drilling capacity of {mc['limits']['max_drill_mm']:g} mm.", "hole_diameter")
    A = eq.drill_point_allowance(D, POINT[p["drill_type"]])
    through = p["hole_type"] == "through"
    L = p["hole_depth"] + p["clearance"] + A * (1 if through else 0)
    t1 = eq.drilling_time_min(L, f, n) * 60
    ratio = p["hole_depth"] / D
    pecks = max(0, ceil(p["hole_depth"] / (p["peck_ratio"] * D)) - 1) if ratio > 4 else 0
    r.steps = [Step("Drilling", t1 * p["holes"], "holes x effective depth / (f n)"),
               Step("Peck retracts", pecks * p["peck_time"] * p["holes"], "only when depth / D > 4"),
               Step("Hole-to-hole positioning", p["holes"] * p["position_time"], "holes x positioning time")]
    h = f / 2 * sin(radians(POINT[p["drill_type"]] / 2))
    kc = eq.kienzle_kc(m["kc11"], m["mc"], h)
    q = pi * D * D / 4 * f * n
    peak = eq.cutting_power_kw(q, kc)
    r.shaft_power_kw = peak * r.steps[0].seconds / max(r.process_seconds, 1e-9)
    cap = mc["power_kw"] * mc["efficiency"]
    if peak > cap:
        r.violate(f"Drilling power {peak:.2f} kW exceeds the {cap:.2f} kW available at the spindle.", "feed_rate")
    r.material_kg = p["part_mass"]
    removed = p["holes"] * pi * D * D / 4 * p["hole_depth"] * 1e-9 * m["density"]
    if removed >= r.material_kg:
        r.violate("Drilled volume exceeds the mass of the blank.", "part_mass")
    r.part_kg = max(r.material_kg - removed, 0)
    vc = eq.cutting_speed(D, n)
    life = eq.taylor_life_min(vc, m["taylor_c"] * DRILL_TAYLOR[p["drill_type"]], m["taylor_n"])
    r.tool_life_parts = max(life * 60 / r.steps[0].seconds, 1e-6)
    r.metric("Cutting speed", vc, "m/min", "pi D n / 1000")
    r.metric("Effective depth", L, "mm", "depth + clearance + point allowance (through holes)")
    r.metric("Point allowance", A, "mm", "0.5 D tan(90 - theta/2)")
    r.metric("Material removal rate", q / 1000, "cm3/min", "pi D^2/4 f n")
    r.metric("Torque", peak * 9550 / n, "N.m", "9550 P / n")
    r.metric("Peak drilling power", peak, "kW", "Q kc / 60e6")
    r.metric("Pecks per hole", pecks, "")
    r.metric("Tool life (Taylor)", life, "min", "T = (C / vc)^(1/n)")
    if life < 5:
        r.warn(f"Predicted drill life is only {life:.1f} min. Lower the spindle speed.", "spindle_speed")
    if ratio > 10:
        r.warn(f"Depth/diameter ratio {ratio:.1f}: deep-hole drilling equipment is recommended.", "hole_depth")
    r.derived = {"vc": vc}
    r.assumptions = ["Chip thickness f/2 sin(point angle/2) for a two-lip drill.", "HSS drills are assigned 30 % of the carbide Taylor constant."]
    return r


def grinding(p, m, mc):
    _need(m, "specific_grinding_j_mm3")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    ap, vw, vs = p["grinding_depth"] / 1000, p["work_speed"], p["wheel_speed"]
    if mc["limits"].get("max_wheel_m_s") and vs > mc["limits"]["max_wheel_m_s"]:
        r.violate(f"Wheel speed {vs:g} m/s exceeds the machine limit of {mc['limits']['max_wheel_m_s']:g} m/s.", "wheel_speed")
    if vs > p["wheel_rating"]:
        r.violate(f"Wheel speed {vs:g} m/s exceeds the wheel's rated safe speed of {p['wheel_rating']:g} m/s.", "wheel_speed")
    if p["cross_feed"] > p["wheel_width"]:
        r.violate("Cross-feed cannot exceed the wheel width.", "cross_feed")
    passes, removed = p["passes"], ap * (p["passes"] or 0)
    if p["stock_allowance"]:
        passes, removed = ceil(p["stock_allowance"] / ap - 1e-9), p["stock_allowance"]
    elif not passes:
        from .base import ProcessInputError
        raise ProcessInputError({"stock_allowance": "Give a grinding allowance, or a number of passes."})
    tracks = ceil(p["grinding_width"] / p["cross_feed"] - 1e-9)
    stroke = p["workpiece_length"] + 2 * p["overrun"]
    per = stroke / (vw * 1000 / 60)
    grind = passes * tracks * per
    spark = p["spark_out"] * tracks * per
    dress = p["dressing_time"] / p["parts_per_dress"]
    r.steps = [Step("Grinding", grind, "passes x tracks x stroke / vw"), Step("Spark-out", spark, "spark-out passes x tracks x stroke / vw"),
               Step("Wheel dressing (allocated)", dress, "dressing time / parts per dress")]
    q = eq.grinding_mrr_mm3_s(ap, p["cross_feed"], vw)
    peak = q * m["specific_grinding_j_mm3"] / 1000
    r.shaft_power_kw = peak * grind / max(r.process_seconds, 1e-9)
    cap = mc["power_kw"] * mc["efficiency"]
    if peak > cap:
        r.violate(f"Grinding power {peak:.2f} kW exceeds the {cap:.2f} kW available.", "grinding_depth")
    vol = p["workpiece_length"] * p["grinding_width"] * p["workpiece_height"]
    r.material_kg = vol * 1e-9 * m["density"]
    r.part_kg = max(r.material_kg - p["workpiece_length"] * p["grinding_width"] * removed * 1e-9 * m["density"], 0)
    heq = ap * vw * 1000 / 60 / (vs * 1000) * 1000
    r.metric("Material removal rate", q * 60 / 1000, "cm3/min", "ap b vw")
    r.metric("Speed ratio vs/vw", vs * 60 / vw, "", "60 vs / vw")
    r.metric("Equivalent chip thickness", heq, "um", "heq = ap vw / vs")
    r.metric("Peak grinding power", peak, "kW", "Q' u")
    r.metric("Passes", passes, "", "ceil(allowance / ap)")
    r.metric("Tracks", tracks, "", "ceil(width / cross-feed)")
    r.metric("Arc contact length", (ap * p["wheel_diameter"]) ** .5, "mm", "lc = sqrt(ap ds)")
    if heq > 1:
        r.warn("Equivalent chip thickness above 1 um: risk of burn and poor finish.", "grinding_depth")
    r.consumables = [{"name": "Grinding wheel wear", "qty": q * grind / p["g_ratio"] / 1000, "unit": "cm3", "unit_cost_key": "wheel_cost_cm3"}]
    r.assumptions = ["Conventional surface grinding; specific energy is a material constant at finishing chip thickness.", "Depth is applied once per full pass across the width."]
    return r


TURNING = ProcessDef("conventional_turning", "Conventional Turning", "Material removal", "Longitudinal turning on a centre lathe.", (
    F("workpiece_diameter", "Workpiece diameter", "mm", 60, 1, 3000, group="Workpiece", exclusive_min=False),
    F("finished_diameter", "Finished diameter", "mm", 54, 0, 3000, group="Workpiece", exclusive_min=True, optional=True, help="Sets the number of passes. Leave empty to enter passes."),
    F("workpiece_length", "Workpiece length", "mm", 200, 1, 10000, group="Workpiece"),
    F("cut_length", "Cut length", "mm", 150, 0, 10000, group="Workpiece", exclusive_min=True),
    F("spindle_speed", "Spindle speed", "rpm", 800, 0, 10000, group="Cutting", exclusive_min=True, optimizable=True),
    F("feed_rate", "Feed rate", "mm/rev", .2, 0, 3, group="Cutting", exclusive_min=True, optimizable=True),
    F("depth_of_cut", "Depth of cut", "mm", 1.5, 0, 20, group="Cutting", exclusive_min=True),
    F("passes", "Number of passes", "", 2, 1, 100, "integer", group="Cutting", optional=True, help="Used when no finished diameter is given."),
    F("nose_radius", "Tool nose radius", "mm", .8, .05, 5, group="Tool geometry"),
    F("rake_angle", "Rake angle", "deg", 6, -20, 30, group="Tool geometry"),
    F("approach_angle", "Cutting edge angle", "deg", 95, 15, 110, group="Tool geometry"),
    F("approach", "Approach allowance", "mm", 3, 0, 50, group="Non-cutting"),
    F("return_time", "Tool return per pass", "s", 5, 0, 120, group="Non-cutting"),
), turning, METALS, "Varies spindle speed and feed; ideal roughness may be constrained.", ("Groover ch. 22", "Kienzle model", "Taylor tool life"))

MILLING = ProcessDef("milling", "Milling", "Material removal", "Face or slab milling of a prismatic blank.", (
    F("workpiece_length", "Workpiece length", "mm", 250, 1, 10000, group="Workpiece"),
    F("workpiece_width", "Workpiece width", "mm", 100, 1, 5000, group="Workpiece"),
    F("workpiece_height", "Workpiece height", "mm", 40, 1, 2000, group="Workpiece"),
    F("stock_to_remove", "Height to remove", "mm", 4, 0, 2000, group="Workpiece", exclusive_min=True, optional=True, help="Sets the number of passes. Leave empty to enter passes."),
    F("spindle_speed", "Spindle speed", "rpm", 900, 0, 40000, group="Cutting", exclusive_min=True, optimizable=True),
    F("feed_per_tooth", "Feed per tooth", "mm", .15, 0, 2, group="Cutting", exclusive_min=True, optimizable=True),
    F("cutter_diameter", "Cutter diameter", "mm", 63, 1, 500, group="Tool"),
    F("teeth", "Number of teeth", "", 5, 1, 40, "integer", group="Tool"),
    F("depth_of_cut", "Depth of cut", "mm", 2, 0, 50, group="Cutting", exclusive_min=True),
    F("width_of_cut", "Width of cut", "mm", 50, 0, 500, group="Cutting", exclusive_min=True, optimizable=True),
    F("passes", "Number of passes", "", 2, 1, 100, "integer", group="Cutting", optional=True, help="Used when no height to remove is given."),
    F("overtravel", "Overtravel", "mm", 5, 0, 200, group="Non-cutting"),
    F("rapid_rate", "Return rate", "mm/min", 8000, 1, 120000, group="Non-cutting"),
), milling, METALS, "Varies spindle speed, feed per tooth and width of cut.", ("Groover ch. 22", "Kienzle model"))

DRILLING = ProcessDef("drilling", "Drilling", "Material removal", "Twist, carbide or indexable drilling of hole patterns.", (
    F("hole_diameter", "Hole diameter", "mm", 10, .3, 200, group="Hole"),
    F("hole_depth", "Hole depth", "mm", 30, 0, 2000, group="Hole", exclusive_min=True),
    F("holes", "Number of holes", "", 6, 1, 5000, "integer", group="Hole"),
    F("hole_type", "Hole type", "", "through", type="select", options=(("through", "Through hole"), ("blind", "Blind hole")), group="Hole"),
    F("drill_type", "Drill type", "", "hss_twist", type="select", options=(("hss_twist", "HSS twist, 118 deg"), ("carbide", "Solid carbide, 140 deg"), ("indexable", "Indexable insert")), group="Tool"),
    F("spindle_speed", "Spindle speed", "rpm", 800, 0, 30000, group="Cutting", exclusive_min=True, optimizable=True),
    F("feed_rate", "Feed rate", "mm/rev", .2, 0, 2, group="Cutting", exclusive_min=True, optimizable=True),
    F("part_mass", "Blank mass", "kg", 2, 0, 10000, group="Workpiece", exclusive_min=True),
    F("clearance", "Approach clearance", "mm", 3, 0, 50, group="Non-cutting"),
    F("peck_ratio", "Peck depth / diameter", "", 2, .2, 10, group="Non-cutting"),
    F("peck_time", "Time per peck retract", "s", 2, 0, 60, group="Non-cutting"),
    F("position_time", "Positioning per hole", "s", 4, 0, 120, group="Non-cutting"),
), drilling, METALS, "Varies spindle speed and feed.", ("Groover ch. 22",))

GRINDING = ProcessDef("grinding", "Grinding", "Material removal", "Reciprocating surface grinding with spark-out and dressing.", (
    F("wheel_speed", "Grinding wheel speed", "m/s", 30, 1, 200, group="Grinding", optimizable=True),
    F("work_speed", "Workpiece speed", "m/min", 15, 0, 60, group="Grinding", exclusive_min=True, optimizable=True),
    F("grinding_depth", "Grinding depth per pass", "um", 10, 0, 500, group="Grinding", exclusive_min=True),
    F("stock_allowance", "Grinding allowance", "mm", .1, 0, 50, group="Grinding", exclusive_min=True, optional=True, help="Sets the number of passes. Leave empty to enter passes."),
    F("passes", "Number of passes", "", 10, 1, 1000, "integer", group="Grinding", optional=True, help="Used when no allowance is given."),
    F("spark_out", "Spark-out passes", "", 2, 0, 50, "integer", group="Grinding"),
    F("grinding_width", "Grinding width", "mm", 80, 0, 2000, group="Workpiece", exclusive_min=True),
    F("workpiece_length", "Workpiece length", "mm", 200, 0, 5000, group="Workpiece", exclusive_min=True),
    F("workpiece_height", "Workpiece height", "mm", 25, 0, 1000, group="Workpiece", exclusive_min=True),
    F("cross_feed", "Cross-feed per stroke", "mm", 10, 0, 200, group="Grinding", exclusive_min=True),
    F("wheel_diameter", "Wheel diameter", "mm", 300, 10, 1000, group="Wheel"),
    F("wheel_width", "Wheel width", "mm", 25, 1, 300, group="Wheel"),
    F("wheel_rating", "Wheel rated safe speed", "m/s", 35, 1, 250, group="Wheel"),
    F("g_ratio", "Grinding ratio G", "", 20, .1, 10000, group="Wheel", help="Volume ground per volume of wheel worn."),
    F("overrun", "Overrun each side", "mm", 20, 0, 200, group="Non-cutting"),
    F("dressing_time", "Dressing time", "s", 120, 0, 3600, group="Non-cutting"),
    F("parts_per_dress", "Parts per dressing", "", 10, 1, 10000, "integer", group="Non-cutting"),
), grinding, METALS, "Varies wheel and work speed. Depth stays fixed because it would change the stock removed.", ("Malkin & Guo",))
