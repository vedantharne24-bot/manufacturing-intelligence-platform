"""One ModelSpec per (process, target). `planning` maps model features to estimator inputs;
a spec without it is a monitoring model that needs live signals and is not used when quoting."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelSpec:
    id: str
    process: str
    dataset: str
    builder: str
    target: str
    target_label: str
    unit: str
    num: dict
    group: str | None
    cat: dict = field(default_factory=dict)
    kind: str = "quality"          # time | energy | power | quality | tool_wear | force
    planning: dict | None = None   # feature -> input key, (key, factor), "@derived" or "=constant"
    note: str = ""
    materials: tuple = ()          # material classes the training data covers (planning models)
    material_scope: str = ""
    caveat: str = ""               # overrides the metric-based status: near_deterministic | proxy_domain | leakage_risk


_CNC = {"feed_rate_mm_s": "Programmed feed rate (mm/s)", "spindle_mean_rps": "Mean spindle velocity (rev/s)",
        "feed_x_mean": "Mean |X feed| (mm/s)", "feed_y_mean": "Mean |Y feed| (mm/s)", "feed_z_mean": "Mean |Z feed| (mm/s)",
        "feed_vector_3d": "3D feed vector (mm/s)", "clamp_pressure_bar": "Clamp pressure (bar)"}
_CNC_CAT = {"stage": "Layer", "direction": "Direction", "tool_condition": "Tool condition"}
_INJ = {"melt_temp_c": "Melt temperature (C)", "injection_time_s": "Injection time (s)", "injection_pressure_bar": "Injection pressure (bar)",
        "holding_pressure_bar": "Holding pressure (bar)", "back_pressure_bar": "Back pressure (bar)", "holding_time_s": "Holding time (s)"}

SPECS = [
    ModelSpec("cnc_stage_duration", "cnc_machining", "cnc_umich_smart", "cnc_umich", "duration_s", "Cutting stage duration", "s",
              _CNC, "experiment", _CNC_CAT, "time", note="Predicts one stage of the SMART Lab S-part toolpath in wax."),
    ModelSpec("cnc_spindle_power", "cnc_machining", "cnc_umich_smart", "cnc_umich", "spindle_power_kw", "Mean spindle output power", "kW",
              _CNC, "experiment", _CNC_CAT, "power", note="Wax workpiece: dominated by spindle running power rather than cutting power."),
    ModelSpec("turning_force", "conventional_turning", "turning_h13_ita", "turning_h13", "resultant_force_n", "Resultant cutting force", "N",
              {"cutting_speed_m_min": "Cutting speed (m/min)", "feed_mm_rev": "Feed (mm/rev)", "depth_of_cut_mm": "Depth of cut (mm)",
               "flank_wear_level": "Flank wear level (mm)", "chip_area_mm2": "Chip area f x ap (mm2)"}, "group", kind="force",
              planning={"cutting_speed_m_min": "@vc", "feed_mm_rev": "feed_rate", "depth_of_cut_mm": "depth_of_cut", "flank_wear_level": "=0", "chip_area_mm2": "@chip_area"}, materials=("hardened_tool_steel",), material_scope="hardened H13 tool steel"),
    ModelSpec("turning_roughness", "conventional_turning", "turning_h13_ita", "turning_h13", "ra_um", "Surface roughness Ra", "um",
              {"cutting_speed_m_min": "Cutting speed (m/min)", "feed_mm_rev": "Feed (mm/rev)", "depth_of_cut_mm": "Depth of cut (mm)",
               "flank_wear_level": "Flank wear level (mm)"}, "group",
              planning={"cutting_speed_m_min": "@vc", "feed_mm_rev": "feed_rate", "depth_of_cut_mm": "depth_of_cut", "flank_wear_level": "=0"}, materials=("hardened_tool_steel",), material_scope="hardened H13 tool steel"),
    ModelSpec("turning_tool_wear", "conventional_turning", "turning_316l_mql", "turning_316l", "flank_wear_mm", "Flank wear VB", "mm",
              {"cutting_speed_m_min": "Cutting speed (m/min)", "feed_mm_rev": "Feed (mm/rev)", "lubrication_code": "Lubrication code (as published)"},
              "group", kind="tool_wear"),
    ModelSpec("milling_spindle_power", "milling", "milling_energy_cfaa", "milling_cfaa", "spindle_drive_kw", "Spindle drive power", "kW",
              {"spindle_rpm": "Spindle speed (rpm)", "load_x_pct": "X axis load (%)", "load_z_pct": "Z axis load (%)",
               "power_z_w": "Z axis power (W)", "spindle_override_pct": "Spindle override (%)"}, "group", kind="power", caveat="leakage_risk",
              note="Monitoring model: inputs are live controller signals."),
    ModelSpec("grinding_spindle_torque", "grinding", "grinding_drill_flute", "grinding_flute", "spindle_torque_nm", "Mean grinding spindle torque", "N.m",
              {"wheel_diameter_mm": "Wheel diameter (mm)", "outer_diameter_mm": "Drill outer diameter (mm)", "core_diameter_mm": "Drill core diameter (mm)",
               "feed_mm_min": "Feed (mm/min)", "wheel_speed_m_s": "Wheel speed (m/s)", "cobalt_pct": "Cobalt content (%)", "wc_grain_um": "WC grain size (um)"},
              "specimen", {"wheel": "Grinding wheel"}, "force", note="Cemented-carbide flute grinding."),
    ModelSpec("bending_springback", "sheet_metal", "bending_springback", "bending", "springback_deg", "Springback angle", "deg",
              {"load_kn": "Forming load (kN)", "hold_s": "Load holding time (s)"}, "group",
              {"material": "Alloy", "heat_treatment": "Heat treatment"}),
    ModelSpec("welding_arc_time", "welding", "welding_elte", "welding_elte", "arc_time_s", "Arc-on time", "s",
              {"travel_speed_cm_min": "Travel speed (cm/min)", "path_mm": "Weld path length (mm)", "wire_feed_m_min": "Wire feed speed (m/min)"},
              "specimen", kind="time",
              planning={"travel_speed_cm_min": ("travel_speed", 6.0), "path_mm": "weld_length", "wire_feed_m_min": "wire_feed_speed"}, materials=("steel",), material_scope="structural steel, robotic MAG", caveat="near_deterministic",
              note="Near-deterministic: arc time is path length divided by travel speed plus start and stop delays. The score confirms that relation; it is not evidence of wider skill."),
    ModelSpec("injection_energy", "injection_moulding", "injection_pp", "injection_energy", "energy_wh", "Energy per test batch", "Wh",
              _INJ, "group", kind="energy", note="Energy of one five-shot test batch on a 60 t machine, as published in Wh."),
    ModelSpec("injection_cycle", "injection_moulding", "injection_pp", "injection_cycle", "cycle_time_s", "Cycle time", "s",
              _INJ, "group", kind="time",
              caveat="near_deterministic", note="Near-deterministic: the published cycle time is almost a sum of set times. A very high score here is not evidence of predictive skill."),
    ModelSpec("injection_weight", "injection_moulding", "injection_pp", "injection_weight", "part_weight_g", "Average part weight", "g", _INJ, "group"),
    ModelSpec("extrusion_mw", "plastic_extrusion", "extrusion_hme", "extrusion_hme", "mw_kda", "Molecular weight after extrusion", "kDa",
              {"zone1_c": "Barrel zone 1 (C)", "zone2_c": "Barrel zone 2 (C)", "zone3_c": "Barrel zone 3 (C)", "zone4_c": "Barrel zone 4 (C)",
               "feed_rate": "Feed rate (as published)", "melt_temp_c": "Melt temperature (C)", "melt_pressure": "Melt pressure (as published)"}, "trial"),
    ModelSpec("hydraulic_motor_power", "hydraulic_pressing", "hydraulic_uci", "hydraulic", "motor_power_w", "Mean hydraulic motor power", "W",
              {"pressure1_bar": "Pressure PS1 (bar)", "pressure2_bar": "Pressure PS2 (bar)", "pressure3_bar": "Pressure PS3 (bar)",
               "flow1_l_min": "Flow FS1 (l/min)", "oil_temp_c": "Oil temperature (C)", "vibration_mm_s": "Vibration (mm/s)"},
              "group", kind="power", caveat="proxy_domain", note="Proxy domain: hydraulic test rig, not a forming press."),
]
BY_ID = {s.id: s for s in SPECS}
