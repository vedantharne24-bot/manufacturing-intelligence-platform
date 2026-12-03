"""Reference records. Material properties are typical handbook values; every price, rate and machine is an editable starting
assumption, not a quotation, and machines are generic templates rather than real products."""
from sqlalchemy import select
from ..models.tables import Machine, Material, Setting

M = lambda kc11, mc, uts, shear, c, n, ug: dict(kc11=kc11, mc=mc, uts=uts, shear=shear, taylor_c=c, taylor_n=n, specific_grinding_j_mm3=ug)
P = lambda cp, dif, md, fus=0: dict(cp=cp, diffusivity=dif, melt_density=md, fusion=fus)
MATERIALS = [
    ("Mild steel (AISI 1020)", "steel", 7870, 70, 25, M(1700, .25, 420, 310, 350, .25, 40)),
    ("Medium carbon steel (AISI 1045)", "steel", 7850, 80, 25, M(1900, .25, 620, 450, 300, .25, 45)),
    ("Stainless steel (AISI 304)", "stainless", 8000, 240, 110, M(2150, .20, 550, 400, 200, .22, 55)),
    ("Aluminium 6061-T6", "aluminium", 2700, 290, 150, M(700, .25, 310, 207, 900, .30, 15)),
    ("Hardened tool steel (AISI H13)", "hardened_tool_steel", 7800, 420, 40, M(3000, .22, 1800, 1050, 300, .30, 65)),
    ("Grey cast iron", "cast_iron", 7200, 95, 30, M(1100, .25, 250, 240, 250, .25, 25)),
    ("Copper (C110)", "copper", 8940, 850, 600, M(1000, .25, 250, 170, 450, .28, 20)),
    ("Brass (C360)", "brass", 8500, 560, 380, M(650, .25, 380, 240, 600, .30, 15)),
    ("Titanium Ti-6Al-4V", "titanium", 4430, 2800, 500, M(1700, .23, 950, 550, 90, .20, 70)),
    ("ABS", "thermoplastic", 1050, 150, 40, P(2.1, .09, 970)),
    ("Polypropylene (PP)", "thermoplastic", 905, 110, 30, P(2.4, .09, 750, 95)),
    ("Polyethylene (HDPE)", "thermoplastic", 955, 115, 30, P(2.5, .10, 760, 200)),
    ("Phenolic moulding compound", "thermoset", 1400, 180, 0, P(1.4, .12, 1400)),
    ("Natural rubber compound", "rubber", 1150, 210, 0, P(1.9, .10, 1150)),
    ("Dry powder premix", "powder", 600, 45, 0, {}),
    ("Aqueous liquid", "liquid", 1000, 5, 0, {}),
]
MACHINES = [  # name, process, kW, idle, eff, LF, capacity, limits, rate, maint, depr, tool edge
    ("3-axis machining centre", "cnc_machining", 15, 2.2, .85, .45, "Table 1000 x 500 mm", dict(max_rpm=12000, max_feed_mm_min=20000), 900, 90, 0, 850),
    ("Compact 3-axis mill", "cnc_machining", 7.5, 1.4, .82, .45, "Table 600 x 400 mm", dict(max_rpm=10000, max_feed_mm_min=12000), 620, 60, 0, 850),
    ("Centre lathe 7.5 kW", "conventional_turning", 7.5, .9, .8, .5, "Swing 400 mm, 1000 mm between centres", dict(max_rpm=2000, max_diameter_mm=400, max_length_mm=1000), 420, 40, 0, 160),
    ("Heavy lathe 15 kW", "conventional_turning", 15, 1.6, .8, .5, "Swing 630 mm, 2000 mm between centres", dict(max_rpm=1600, max_diameter_mm=630, max_length_mm=2000), 640, 60, 0, 160),
    ("Knee mill 5.5 kW", "milling", 5.5, .9, .78, .5, "Table 1100 x 280 mm", dict(max_rpm=3000, max_feed_mm_min=1500), 400, 40, 0, 220),
    ("Bed mill 11 kW", "milling", 11, 1.5, .8, .5, "Table 1600 x 400 mm", dict(max_rpm=4000, max_feed_mm_min=4000), 620, 60, 0, 220),
    ("Pillar drill 2.2 kW", "drilling", 2.2, .4, .8, .5, "32 mm in steel", dict(max_rpm=3000, max_drill_mm=32), 220, 20, 0, 250),
    ("Radial drill 5.5 kW", "drilling", 5.5, .8, .8, .5, "50 mm in steel", dict(max_rpm=2000, max_drill_mm=50), 350, 30, 0, 400),
    ("Surface grinder 5.5 kW", "grinding", 5.5, 1.2, .8, .5, "Table 600 x 300 mm", dict(max_wheel_m_s=35), 480, 50, 0, 0),
    ("CNC profile grinder 11 kW", "grinding", 11, 2.4, .82, .5, "Table 800 x 400 mm", dict(max_wheel_m_s=45), 900, 90, 0, 0),
    ("Fibre laser and press brake cell", "sheet_metal", 25, 3.0, .85, .5, "3000 x 1500 mm", dict(max_thickness_mm=20, max_force_kn=1000, max_bend_force_kn=1000), 1500, 180, 0, 0),
    ("Guillotine and punch cell", "sheet_metal", 11, 1.0, .8, .4, "2500 mm", dict(max_thickness_mm=6, max_force_kn=630, max_bend_force_kn=630), 500, 45, 0, 0),
    ("MIG/MAG inverter 400 A", "welding", 18, .15, .85, .5, "400 A at 60 % duty", dict(max_current_a=400), 260, 25, 0, 0),
    ("Robotic MAG cell 500 A", "welding", 24, .8, .87, .5, "500 A, 1.4 m reach", dict(max_current_a=500), 1100, 110, 0, 0),
    ("Injection machine 60 t", "injection_moulding", 18, 2.0, .7, .4, "600 kN, 100 g PS", dict(max_clamp_kn=600, shot_capacity_g=100), 480, 50, 0, 0),
    ("Injection machine 180 t", "injection_moulding", 38, 4.0, .72, .4, "1800 kN, 380 g PS", dict(max_clamp_kn=1800, shot_capacity_g=380), 850, 90, 0, 0),
    ("Compression press 100 t", "compression_moulding", 15, 2.0, .7, .4, "1000 kN, 400 x 400 mm", dict(max_force_kn=1000, max_temp_c=250), 420, 40, 0, 0),
    ("Compression press 250 t", "compression_moulding", 30, 3.5, .7, .4, "2500 kN, 600 x 600 mm", dict(max_force_kn=2500, max_temp_c=280), 700, 65, 0, 0),
    ("Single-screw extruder 60 mm", "plastic_extrusion", 45, 4.0, .8, .6, "60 mm, 80 kg/h", dict(max_rpm=120, max_throughput_kg_h=80), 750, 75, 0, 0),
    ("Single-screw extruder 90 mm", "plastic_extrusion", 110, 8.0, .82, .6, "90 mm, 220 kg/h", dict(max_rpm=110, max_throughput_kg_h=220), 1300, 130, 0, 0),
    ("Ribbon blender 500 L", "mixing_blending", 7.5, .3, .8, .5, "500 L", dict(max_capacity_l=500, max_rpm=60), 260, 20, 0, 0),
    ("Stirred tank 1000 L", "mixing_blending", 11, .3, .85, .5, "1000 L", dict(max_capacity_l=1000, max_rpm=400), 300, 25, 0, 0),
    ("Hydraulic press 100 t", "hydraulic_pressing", 11, 2.0, .65, .4, "1000 kN, 500 mm stroke", dict(max_force_kn=1000, max_pressure_bar=315, max_stroke_mm=500), 420, 40, 0, 0),
    ("Hydraulic press 315 t", "hydraulic_pressing", 37, 5.0, .65, .4, "3150 kN, 800 mm stroke", dict(max_force_kn=3150, max_pressure_bar=315, max_stroke_mm=800), 900, 85, 0, 0),
]
DEFAULTS = {
    "currency": "INR", "tariff": 8.0, "grid_factor": 0.71, "operator_rate": 180.0, "setup_rate": 260.0, "inspector_rate": 220.0, "overhead_pct": 25.0, "profit_pct": 15.0,
    "available_hours_month": 400.0,
    "consumable_prices": {"wheel_cost_cm3": 2.0, "assist_gas_l": .05, "abrasive_kg": 35.0, "shielding_gas_l": .12, "flux_kg": 110.0},
    "project_name": "Manufacturing Intelligence Platform", "organisation": "",
}


def seed(db):
    if not db.scalar(select(Material.id).limit(1)):
        db.add_all(Material(name=a, material_class=b, density=c, price=d, recovery_price=e, props=f, notes="Typical handbook properties. Price is an editable assumption.") for a, b, c, d, e, f in MATERIALS)
    if not db.scalar(select(Machine.id).limit(1)):
        db.add_all(Machine(name=n, model="Template", manufacturer="Generic", process=p, power_kw=k, idle_kw=i, efficiency=e, load_factor=lf, capacity=c, limits=l, hourly_rate=r,
                           maintenance_per_hour=m, depreciation_per_hour=d, tool_cost_per_edge=t, is_template=True) for n, p, k, i, e, lf, c, l, r, m, d, t in MACHINES)
    if not db.get(Setting, "app"):
        db.add(Setting(key="app", value=DEFAULTS))
    db.commit()


def app_settings(db) -> dict:
    s = db.get(Setting, "app")
    return {**DEFAULTS, **(s.value if s else {})}
