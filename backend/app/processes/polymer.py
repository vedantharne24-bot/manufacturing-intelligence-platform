"""Injection moulding, compression moulding, extrusion, mixing."""
from math import pi

from . import equations as eq
from .base import Field as F, ProcessDef, ProcessInputError, ProcessResult, Step
from .machining import _need

THERMO = ("thermoplastic",)


def injection(p, m, mc):
    _need(m, "cp", "diffusivity", "melt_density")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    shot_g = p["part_weight"] * p["cavities"] + p["runner_weight"]
    if shot_g > p["shot_size"]:
        r.violate(f"Required shot {shot_g:.1f} g exceeds the entered shot size {p['shot_size']:g} g.", "shot_size")
    lim = mc["limits"].get("shot_capacity_g")
    if lim and p["shot_size"] > lim:
        r.violate(f"Shot size {p['shot_size']:g} g exceeds the machine capacity of {lim:g} g.", "shot_size")
    elif lim and not .2 * lim <= p["shot_size"] <= .8 * lim:
        r.warn(f"Shot uses {p['shot_size'] / lim:.0%} of barrel capacity; 20-80 % is recommended.", "shot_size")
    clamp = eq.clamp_force_kn(p["injection_pressure"] * p["cavity_pressure_ratio"], p["projected_area"] * p["cavities"])
    if clamp > p["clamp_capacity"]:
        r.violate(f"Clamp force {clamp:.0f} kN exceeds the entered clamping capacity of {p['clamp_capacity']:.0f} kN.", "clamp_capacity")
    ml = mc["limits"].get("max_clamp_kn")
    if ml and p["clamp_capacity"] > ml:
        r.violate(f"Entered clamping capacity exceeds the selected machine's {ml:.0f} kN.", "clamp_capacity")
    try:
        cool = eq.cooling_time_s(p["wall_thickness"], m["diffusivity"], p["melt_temp"], p["mould_temp"], p["eject_temp"])
    except ValueError as e:
        raise ProcessInputError({"eject_temp": str(e)})
    use = p["cooling_time"] or cool
    if p["cooling_time"] and p["cooling_time"] < cool * .8:
        r.warn(f"Cooling time {p['cooling_time']:g} s is well under the {cool:.1f} s needed to reach ejection temperature at the mid-plane.", "cooling_time")
    vol_cm3 = shot_g / (m["melt_density"] / 1000)
    fill = vol_cm3 / p["injection_rate"]
    steps = [Step("Mould close", p["close_time"], "input"), Step("Filling", fill, "shot volume / injection rate"), Step("Packing", p["pack_time"], "input"),
             Step("Cooling", use, "s^2/(pi^2 a) ln(4/pi (Tm-Tw)/(Te-Tw))" if not p["cooling_time"] else "entered cooling time"),
             Step("Mould open and ejection", p["open_eject_time"], "input")]
    calc = sum(s.seconds for s in steps)
    if p["cycle_time"]:
        steps = [Step("Measured machine cycle", p["cycle_time"], "entered cycle time")]
        if abs(p["cycle_time"] - calc) / calc > .4:
            r.warn(f"Entered cycle time {p['cycle_time']:g} s differs by more than 40 % from the model's {calc:.1f} s.", "cycle_time")
    cyc = sum(s.seconds for s in steps)
    r.steps = [Step(s.name, s.seconds / p["cavities"], s.formula + " / cavities") for s in steps]
    heat = eq.heating_kj(shot_g / 1000, m["cp"], p["melt_temp"] - 25, m.get("fusion") or 0)
    r.thermal_power_kw = heat / p["heating_efficiency"] / cyc
    work = p["injection_pressure"] * 1e5 * vol_cm3 * 1e-6 / 1000       # kJ
    r.shaft_power_kw = work / cyc
    r.material_kg = (p["part_weight"] + p["runner_weight"] / p["cavities"]) / 1000
    r.part_kg = p["part_weight"] / 1000
    r.metric("Calculated cycle", calc, "s", "close + fill + pack + cool + open")
    r.metric("Theoretical cooling time", cool, "s", "1-D plate conduction")
    r.metric("Clamp force required", clamp, "kN", "cavity pressure x projected area")
    r.metric("Shot weight", shot_g, "g", "part x cavities + runner")
    r.metric("Parts per hour", 3600 / cyc * p["cavities"], "1/h")
    r.metric("Melt energy per shot", heat / 3.6, "Wh", "m (cp dT + Hf)")
    r.assumptions = ["Cooling follows one-dimensional conduction through the thickest wall.", "Runner weight is charged as material; use scrap recovery if it is reground.", "Feed enters at 25 C."]
    return r


INJECTION = ProcessDef("injection_moulding", "Injection Moulding", "Polymer", "Cycle from filling, packing, cooling and ejection.", (
    F("part_weight", "Part weight", "g", 25, 0, 50000, group="Part", exclusive_min=True),
    F("wall_thickness", "Maximum wall thickness", "mm", 2.5, .2, 30, group="Part"),
    F("projected_area", "Projected area per cavity", "cm2", 60, 0, 50000, group="Part", exclusive_min=True),
    F("cavities", "Cavity count", "", 2, 1, 256, "integer", group="Mould", optimizable=True),
    F("runner_weight", "Runner weight per shot", "g", 8, 0, 5000, group="Mould"),
    F("shot_size", "Shot size", "g", 60, 0, 100000, group="Mould", exclusive_min=True),
    F("injection_pressure", "Injection pressure", "bar", 900, 1, 3000, group="Injection"),
    F("cavity_pressure_ratio", "Cavity / injection pressure", "", .4, .05, 1, group="Injection"),
    F("injection_rate", "Injection rate", "cm3/s", 60, 0, 10000, group="Injection", exclusive_min=True, optimizable=True),
    F("pack_time", "Packing time", "s", 4, 0, 300, group="Injection"),
    F("melt_temp", "Melt temperature", "C", 220, 20, 450, group="Temperature"),
    F("mould_temp", "Mould temperature", "C", 40, 5, 250, group="Temperature"),
    F("eject_temp", "Ejection temperature", "C", 85, 10, 300, group="Temperature"),
    F("cooling_time", "Cooling time", "s", None, 0, 1800, group="Cycle", optional=True, exclusive_min=True, help="Leave empty to calculate."),
    F("cycle_time", "Measured cycle time", "s", None, 0, 3600, group="Cycle", optional=True, exclusive_min=True, help="Overrides the model when given."),
    F("close_time", "Mould close", "s", 1.8, 0, 120, group="Cycle"),
    F("open_eject_time", "Mould open and ejection", "s", 3, 0, 120, group="Cycle"),
    F("clamp_capacity", "Machine clamping capacity", "kN", 600, 1, 100000, group="Machine"),
    F("heating_efficiency", "Heating efficiency", "", .6, .05, 1, group="Machine"),
), injection, THERMO, "Varies cavities and injection rate. The price of a larger mould is not included. Temperatures and packing stay fixed: they control part quality, which is not modelled.", ("Rosato", "Groover ch. 13"))


def compression(p, m, mc):
    _need(m, "cp")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    force = eq.clamp_force_kn(p["pressure"], p["part_area"] * p["cavities"])
    lim = mc["limits"].get("max_force_kn")
    if lim and force > lim:
        r.violate(f"Moulding force {force:.0f} kN exceeds the machine capacity of {lim:.0f} kN.", "pressure")
    if mc["limits"].get("max_temp_c") and p["mould_temp"] > mc["limits"]["max_temp_c"]:
        r.violate(f"Mould temperature exceeds the machine limit of {mc['limits']['max_temp_c']:g} C.", "mould_temp")
    steps = [Step("Charge placement", p["charge_time"], "input"), Step("Mould close and breathe", p["close_time"], "input"), Step("Curing", p["curing_time"], "input"),
             Step("Mould open and ejection", p["open_time"], "input")]
    calc = sum(s.seconds for s in steps)
    if p["cycle_time"]:
        if p["cycle_time"] < p["curing_time"]:
            r.violate("Measured cycle time is shorter than the curing time.", "cycle_time")
        steps = [Step("Measured press cycle", p["cycle_time"], "entered cycle time")]
    cyc = sum(s.seconds for s in steps)
    r.steps = [Step(s.name, s.seconds / p["cavities"], s.formula + " / cavities") for s in steps]
    charge = p["charge_weight"] / 1000
    if p["part_weight"] > p["charge_weight"]:
        r.violate("Part weight cannot exceed the charge weight.", "part_weight")
    heat = eq.heating_kj(charge * p["cavities"], m["cp"], p["mould_temp"] - 25)
    r.thermal_power_kw = heat / p["heating_efficiency"] / cyc + p["platen_loss"]
    r.shaft_power_kw = force * p["press_stroke"] / 1000 * .5 / cyc
    r.material_kg, r.part_kg = charge, p["part_weight"] / 1000
    r.metric("Moulding force", force, "kN", "pressure x area x cavities")
    r.metric("Calculated cycle", calc, "s", "charge + close + cure + open")
    r.metric("Charge heating energy", heat / 3.6, "Wh", "m cp dT")
    r.metric("Flash share", (1 - p["part_weight"] / p["charge_weight"]) * 100, "%")
    r.metric("Parts per hour", 3600 / cyc * p["cavities"], "1/h")
    r.assumptions = ["Curing time is an input: it must come from the compound's cure curve.", "Exothermic cure heat is neglected, so heating energy is conservative.", "Platen loss is a steady heater demand."]
    return r


COMPRESSION = ProcessDef("compression_moulding", "Compression Moulding", "Polymer", "Thermoset or rubber charge cured under heat and pressure.", (
    F("charge_weight", "Charge weight per cavity", "g", 120, 0, 50000, group="Charge", exclusive_min=True),
    F("part_weight", "Finished part weight", "g", 112, 0, 50000, group="Charge", exclusive_min=True),
    F("part_area", "Part projected area", "cm2", 100, 0, 20000, group="Charge", exclusive_min=True),
    F("cavities", "Number of cavities", "", 2, 1, 64, "integer", group="Mould", optimizable=True),
    F("mould_temp", "Mould temperature", "C", 165, 30, 400, group="Cure"),
    F("curing_time", "Curing time", "s", 120, 0, 7200, group="Cure", exclusive_min=True, help="From the compound data sheet or cure curve."),
    F("pressure", "Moulding pressure", "bar", 150, 1, 1000, group="Cure"),
    F("charge_time", "Charge placement", "s", 20, 0, 600, group="Cycle"),
    F("close_time", "Close and breathe", "s", 8, 0, 300, group="Cycle"),
    F("open_time", "Open and ejection", "s", 15, 0, 300, group="Cycle"),
    F("cycle_time", "Measured cycle time", "s", None, 0, 14400, group="Cycle", optional=True, exclusive_min=True),
    F("press_stroke", "Press stroke", "mm", 200, 1, 3000, group="Press"),
    F("platen_loss", "Platen heater loss", "kW", 2, 0, 500, group="Press"),
    F("heating_efficiency", "Heating efficiency", "", .5, .05, 1, group="Press"),
), compression, ("thermoset", "rubber"), "Varies cavities only; the price of a larger mould is not included. Cure time, temperature and pressure are quality-critical and stay fixed.", ("Groover ch. 13",))


def extrusion(p, m, mc):
    _need(m, "cp", "melt_density")
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    if mc["limits"].get("max_rpm") and p["screw_speed"] > mc["limits"]["max_rpm"]:
        r.violate(f"Screw speed exceeds the machine limit of {mc['limits']['max_rpm']:g} rpm.", "screw_speed")
    area = p["die_width"] * p["die_gap"]
    if p["solid_area"]:
        area = p["solid_area"]
    drag = eq.extruder_drag_flow_m3_s(p["screw_diameter"], p["channel_depth"], p["screw_speed"]) * m["melt_density"] * 3600
    q = p["output_rate"] or drag * (p["flow_efficiency"] or .75)
    if p["material_throughput"] and p["material_throughput"] < q:
        r.violate("Material fed cannot be less than the output rate.", "material_throughput")
    feed = p["material_throughput"] or q
    if q > drag * 1.05:
        r.violate(f"Output {q:.1f} kg/h exceeds the drag-flow capacity {drag:.1f} kg/h of this screw at {p['screw_speed']:g} rpm.", "output_rate")
    elif q < drag * .3:
        r.warn(f"Output is under 30 % of the drag-flow capacity ({drag:.1f} kg/h); check screw data.", "output_rate")
    lim = mc["limits"].get("max_throughput_kg_h")
    if lim and q > lim:
        r.violate(f"Output {q:g} kg/h exceeds the machine limit of {lim:g} kg/h.", "output_rate")
    kg = area * 1e-6 * p["extrusion_length"] / 1000 * m["density"]
    t = kg / q * 3600
    r.steps = [Step("Extrusion", t, "length x section x density / output rate"), Step("Cut-off", p["cutoff_time"], "input")]
    heat = feed / 3600 * (m["cp"] * (p["barrel_temp"] - 25) + (m.get("fusion") or 0))      # kW
    r.thermal_power_kw = heat * p["heater_share"] / p["heating_efficiency"] * t / r.process_seconds
    r.shaft_power_kw = heat * (1 - p["heater_share"]) * t / r.process_seconds
    need = heat * p["heater_share"] / p["heating_efficiency"] + heat * (1 - p["heater_share"]) / mc["efficiency"]
    if need > p["machine_power"]:
        r.violate(f"Melting needs {need:.1f} kW, above the entered machine power of {p['machine_power']:g} kW.", "machine_power")
    r.material_kg = kg * feed / q
    r.part_kg = kg
    r.metric("Cross-section", area, "mm2", "die width x gap (or solid area)")
    r.metric("Output rate", q, "kg/h", "drag flow x flow efficiency, or entered")
    r.metric("Line speed", p["extrusion_length"] / t * 60 / 1000, "m/min", "length / time")
    r.metric("Drag-flow capacity", drag, "kg/h", "0.5 pi^2 D^2 N h sin a cos a rho")
    r.metric("Specific melting energy", need / q, "kWh/kg", "(cp dT + Hf) / efficiency")
    r.metric("Piece mass", kg * 1000, "g")
    r.assumptions = ["Square-pitch screw (helix 17.66 deg), no pressure-flow correction, so drag flow is an upper bound.", "Draw-down between die and cooled section is ignored."]
    return r


EXTRUSION = ProcessDef("plastic_extrusion", "Plastic Extrusion", "Polymer", "Continuous single-screw profile extrusion.", (
    F("screw_speed", "Screw speed", "rpm", 60, 0, 600, group="Screw", exclusive_min=True, optimizable=True),
    F("screw_diameter", "Screw diameter", "mm", 60, 5, 400, group="Screw"),
    F("channel_depth", "Metering channel depth", "mm", 3, .2, 30, group="Screw"),
    F("barrel_temp", "Barrel temperature", "C", 200, 30, 450, group="Temperature"),
    F("die_width", "Die width", "mm", 60, .1, 5000, group="Die"),
    F("die_gap", "Die gap", "mm", 3, .05, 500, group="Die"),
    F("solid_area", "Section area override", "mm2", None, 0, 1e6, group="Die", optional=True, exclusive_min=True, help="For profiles that are not rectangular."),
    F("extrusion_length", "Extrusion length per piece", "mm", 2000, 0, 1e7, group="Output", exclusive_min=True),
    F("output_rate", "Output rate", "kg/h", None, 0, 10000, group="Output", exclusive_min=True, optional=True, optimizable=True, help="Leave empty to calculate from screw speed and size."),
    F("flow_efficiency", "Flow efficiency", "", .75, .05, 1, group="Screw", optional=True, help="Share of drag flow delivered against die pressure."),
    F("material_throughput", "Material throughput fed", "kg/h", None, 0, 10000, group="Output", optional=True, exclusive_min=True, help="Includes start-up and edge scrap."),
    F("cutoff_time", "Cut-off time", "s", 2, 0, 120, group="Output"),
    F("machine_power", "Machine power", "kW", 45, .1, 5000, group="Machine"),
    F("heater_share", "Share of heat from heaters", "", .3, 0, 1, group="Machine"),
    F("heating_efficiency", "Heating efficiency", "", .6, .05, 1, group="Machine"),
), extrusion, THERMO, "Varies screw speed and output. Output is limited by drag flow and drive power; barrel temperature stays fixed.", ("Rauwendaal",))

MIXERS = {"ribbon": ("solid", .010), "paddle": ("solid", .015), "v_blender": ("solid", .006), "high_shear": ("solid", .12),
          "propeller": ("liquid", .35), "pitched_blade": ("liquid", 1.3), "rushton": ("liquid", 5.0)}


def mixing(p, m, mc):
    r = ProcessResult([], 0, 0, 0, drive_efficiency=mc["efficiency"])
    kind, coef = MIXERS[p["mixer_type"]]
    vol = p["batch_weight"] / p["density"] * 1000
    fill = vol / p["mixer_capacity"]
    if fill > 1:
        r.violate(f"Batch volume {vol:.0f} L exceeds the mixer capacity of {p['mixer_capacity']:g} L.", "batch_weight")
    elif fill > (.75 if kind == "solid" else .85):
        r.warn(f"Fill level {fill:.0%} is above the usual limit; mixing will be poor.", "batch_weight")
    elif fill < .25:
        r.warn(f"Fill level {fill:.0%} is low for this mixer.", "batch_weight")
    for k, f in (("max_capacity_l", "mixer_capacity"), ("max_rpm", "mixing_speed")):
        lim = mc["limits"].get(k)
        if lim and p[f] > lim:
            r.violate(f"{f.replace('_', ' ').capitalize()} exceeds the machine limit of {lim:g}.", f)
    duration = p["mixing_duration"]
    if p["target_revolutions"]:
        duration = p["target_revolutions"] / p["mixing_speed"]
    elif not duration:
        raise ProcessInputError({"target_revolutions": "Give target revolutions, or a mixing duration."})
    rps = p["mixing_speed"] / 60
    if kind == "liquid":
        re = eq.impeller_reynolds(p["density"], rps, p["impeller_diameter"] / 1000, p["viscosity"])
        r.metric("Impeller Reynolds number", re, "", "rho N D^2 / mu")
        if re < 1e4:
            r.violate(f"Reynolds number {re:.0f} is below 10 000; the constant power-number model does not apply.", "viscosity")
        kw = eq.mixing_power_w(coef, p["density"], rps, p["impeller_diameter"] / 1000) / 1000
        r.metric("Power number", coef, "", "turbulent, baffled")
    else:
        kw = coef * p["batch_weight"] * (p["mixing_speed"] / p["reference_speed"])
        r.metric("Specific power at reference speed", coef, "kW/kg", "typical value for mixer class")
        r.assumptions.append("Dry-mixer power uses a typical specific power for the mixer class, scaled linearly with speed. Replace with a measured kWh for quoting.")
    cap = mc["power_kw"] * mc["efficiency"]
    if kw > cap:
        r.violate(f"Mixing power {kw:.2f} kW exceeds the {cap:.2f} kW available.", "mixing_speed")
    n = p["components_per_batch"]
    steps = [Step("Ingredient charging", p["ingredients"] * p["charge_time"], "ingredients x charge time"), Step("Mixing", duration * 60, "target revolutions / speed, or entered duration"),
             Step("Discharge", p["discharge_time"], "input"), Step("Cleaning (allocated)", p["cleaning_time"], "input")]
    r.steps = [Step(s.name, s.seconds / n, s.formula) for s in steps]
    r.shaft_power_kw = kw * steps[1].seconds / max(sum(s.seconds for s in steps), 1e-9)
    r.material_kg = r.part_kg = p["batch_weight"] / n
    r.metric("Batch volume", vol, "L", "mass / bulk density")
    r.metric("Fill level", fill * 100, "%", "batch volume / capacity")
    r.metric("Mixing power", kw, "kW", "Np rho N^3 D^5" if kind == "liquid" else "k m N/Nref")
    r.metric("Revolutions", p["mixing_speed"] * duration, "")
    r.metric("Specific energy", kw * duration / 60 / p["batch_weight"] * 1000, "Wh/kg")
    r.assumptions.append("Mixing revolutions or duration are inputs: they must come from a homogeneity (RSD) study.")
    return r


MIXING = ProcessDef("mixing_blending", "Mixing & Blending", "Bulk", "Batch mixing of powders or liquids.", (
    F("mixer_type", "Mixer type", "", "ribbon", type="select", options=(("ribbon", "Ribbon blender (dry)"), ("paddle", "Paddle mixer (dry)"), ("v_blender", "V-blender (dry)"), ("high_shear", "High-shear granulator"), ("propeller", "Marine propeller (liquid)"), ("pitched_blade", "Pitched-blade turbine (liquid)"), ("rushton", "Rushton turbine (liquid)")), group="Mixer"),
    F("batch_weight", "Batch weight", "kg", 150, 0, 100000, group="Batch", exclusive_min=True),
    F("density", "Bulk / liquid density", "kg/m3", 600, 10, 20000, group="Batch"),
    F("ingredients", "Number of ingredients", "", 4, 1, 100, "integer", group="Batch"),
    F("components_per_batch", "Output units per batch", "", 1, 1, 100000, "integer", group="Batch", help="1 = cost per batch charge."),
    F("mixer_capacity", "Mixer capacity", "L", 500, 1, 200000, group="Mixer"),
    F("mixing_speed", "Mixing speed", "rpm", 40, 0, 5000, group="Mixer", exclusive_min=True),
    F("target_revolutions", "Target revolutions", "", 600, 0, 1e7, group="Mixer", exclusive_min=True, optional=True, help="Sets the duration from speed. Leave empty to enter a duration."),
    F("mixing_duration", "Mixing duration", "min", 15, 0, 2880, group="Mixer", exclusive_min=True, optional=True, help="Used when no revolutions are given."),
    F("reference_speed", "Reference speed (dry)", "rpm", 40, 1, 5000, group="Mixer"),
    F("impeller_diameter", "Impeller diameter (liquid)", "mm", 300, 1, 10000, group="Mixer"),
    F("viscosity", "Dynamic viscosity (liquid)", "Pa.s", .001, 1e-5, 1000, group="Batch"),
    F("charge_time", "Charge time per ingredient", "s", 60, 0, 3600, group="Cycle"),
    F("discharge_time", "Discharge time", "s", 120, 0, 7200, group="Cycle"),
    F("cleaning_time", "Cleaning per batch", "s", 0, 0, 86400, group="Cycle"),
), mixing, ("powder", "liquid", "thermoplastic", "thermoset", "rubber"), "Only non-quality parameters could be varied safely. Mixing speed and duration control homogeneity, which is not modelled.", ("Perry's Chemical Engineers' Handbook",))
