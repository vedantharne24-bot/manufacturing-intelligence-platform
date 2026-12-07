"""Synthetic slot-milling trials for testing the Train a Model page.   python data/samples/slotting/make_slotting_dataset.py

SYNTHETIC: generated from textbook machining relations plus random scatter. Not measured data.

Process: full-width slotting with a flat end mill (slot width = tool diameter) on a 3-axis VMC.
  spindle speed      n   = 1000 * Vc / (pi * D), at most 10 000 rpm            [rpm]
  table feed         vf  = fz * z * n                                          [mm/min]
  depth per pass     ap  <= ap_max (fraction of D, by material)                -> passes = ceil(depth / ap_max)
  mean chip thickness hm = fz * 2 / pi  (full slot, 180 deg engagement)
  specific force     kc  = kc1.1 * hm^-mc  (Kienzle)                           [N/mm2]
  cutting power      Pc  = kc * ap * D * vf / 60e6                              [kW]
  spindle power      P   = Pc / eta + P_idle
  machining time     t   = passes * ((L + D + 2*approach) / vf * 60 + retract) [s]
  floor roughness    Ra  ~ fz^1.3, falling with Vc, rising with tool wear; coolant helps
  energy per slot    E   = P * t                                                [kJ]
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
SEED = 7
N_BATCHES = 40
RUNS_PER_BATCH = 15          # 600 runs

# material: (Vc range m/min, fz per mm of diameter, kc1.1 N/mm2, mc, ap_max as fraction of D, Ra factor)
MAT = {
    "Aluminium 6061": ((250, 600), .0045, 700, .25, 1.00, .85),
    "Brass C360":     ((150, 300), .0040, 780, .18, .90, .80),
    "Mild steel 1018": ((80, 160), .0030, 1780, .26, .50, 1.00),
    "Stainless 304":  ((50, 110), .0025, 2350, .21, .35, 1.20),
}
COOLANT = {"Flood": (1.00, 1.00), "MQL": (1.04, 1.08), "Dry": (1.10, 1.25)}   # (force factor, roughness factor)
MACHINES = {"VMC-1 (11 kW)": (11, .85, .9), "VMC-2 (7.5 kW)": (7.5, .80, .7), "VMC-3 (15 kW)": (15, .88, 1.2)}  # (rated kW, efficiency, idle kW)
DIAMETERS = [6, 8, 10, 12, 16, 20]
MAX_RPM = 10000


def make():
    r = np.random.RandomState(SEED)
    rows = []
    run = 0
    for b in range(N_BATCHES):
        # one batch = one machine, one material, one coolant, one tool on one shift
        mat = r.choice(list(MAT))
        (v_lo, v_hi), fz_k, kc1, mc, apf, raf = MAT[mat]
        cool = r.choice(list(COOLANT), p=[.5, .3, .2])
        mach = r.choice(list(MACHINES))
        rated, eta, idle = MACHINES[mach]
        z = int(r.choice([2, 3, 4] if mat.startswith(("Alu", "Brass")) else [3, 4]))
        wear0 = r.uniform(0, .05)
        batch_bias = r.normal(1, .03)                      # setup, fixturing, tool-to-tool scatter
        for k in range(RUNS_PER_BATCH):
            run += 1
            D = int(r.choice(DIAMETERS))
            L = float(r.choice([25, 40, 50, 60, 80, 100, 120, 150, 200]))
            depth = round(float(r.uniform(.2, 1.5) * D * (.6 if "steel" in mat.lower() or "Stainless" in mat else 1)), 1)
            depth = max(depth, .5)
            vc = round(float(r.uniform(v_lo, v_hi)), 0)
            fz = round(float(np.clip(fz_k * D * r.uniform(.6, 1.4), .01, .2)), 3)
            wear = round(float(min(.3, wear0 + k * r.uniform(.008, .015))), 3)   # flank wear VB grows through the batch [mm]

            n = 1000 * vc / (math.pi * D)
            if n > MAX_RPM:                                # small tools in aluminium hit the spindle limit
                n = MAX_RPM
                vc = round(math.pi * D * n / 1000, 0)
            vf = fz * z * n
            ap_max = apf * D
            passes = math.ceil(depth / ap_max - 1e-9)
            ap = depth / passes
            hm = fz * 2 / math.pi
            kc = kc1 * hm ** -mc * COOLANT[cool][0] * (1 + 1.2 * wear) * batch_bias
            pc = kc * ap * D * vf / 60e6
            power = (pc / eta + idle) * r.normal(1, .04)
            approach, retract = 2.0, 3.5
            t = passes * ((L + D + 2 * approach) / vf * 60 + retract) * r.normal(1, .015)
            ra = (.9 * raf * COOLANT[cool][1] * (fz / .05) ** 1.3 * (150 / vc) ** .15 * (1 + 2.5 * wear) * batch_bias + .1) * r.lognormal(0, .08)
            rows.append({
                "Run": run, "Batch": f"B{b + 1:02d}", "Machine": mach, "Material": mat, "Coolant": cool,
                "Tool diameter (mm)": D, "Flutes": z, "Slot length (mm)": L, "Slot depth (mm)": depth,
                "Cutting speed (m/min)": vc, "Feed per tooth (mm)": fz, "Tool wear VB (mm)": wear,
                "Spindle speed (rpm)": round(n), "Table feed (mm/min)": round(vf, 1), "Passes": passes,
                "Machining time (s)": round(t, 1), "Spindle power (kW)": round(min(power, rated * 1.05), 3),
                "Surface roughness Ra (um)": round(ra, 3), "Energy per slot (kJ)": round(power * t, 2),
            })
    df = pd.DataFrame(rows)
    # a few gaps, as in a real log: the roughness tester was not used on every part
    gaps = r.choice(len(df), 9, replace=False)
    df.loc[gaps, "Surface roughness Ra (um)"] = np.nan
    return df


def write(df):
    df.to_csv(OUT / "slotting_trials.csv", index=False)
    with pd.ExcelWriter(OUT / "slotting_trials.xlsx") as x:
        df.to_excel(x, sheet_name="Trials", index=False)
        pd.DataFrame({"Note": ["SYNTHETIC test data for the Train a Model page. Generated by make_slotting_dataset.py; not measured."]}).to_excel(x, sheet_name="About", index=False)
    # PDF: a shorter column set so it fits a landscape page; spans several pages with the header repeated
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    cols = ["Run", "Batch", "Material", "Coolant", "Tool diameter (mm)", "Flutes", "Slot length (mm)", "Slot depth (mm)",
            "Cutting speed (m/min)", "Feed per tooth (mm)", "Tool wear VB (mm)", "Machining time (s)"]
    short = ["run", "batch", "material", "coolant", "tool_dia_mm", "flutes", "length_mm", "depth_mm", "vc_m_min", "fz_mm", "wear_mm", "time_s"]
    body = [[("" if pd.isna(v) else v) for v in row] for row in df[cols].values.tolist()]
    t = Table([short] + body, repeatRows=1)
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1)]))
    ss = getSampleStyleSheet()
    SimpleDocTemplate(str(OUT / "slotting_trials.pdf"), pagesize=landscape(A4), topMargin=30, bottomMargin=30).build(
        [Paragraph("Slot milling trials (synthetic test data)", ss["Title"]), t])


if __name__ == "__main__":
    d = make()
    write(d)
    print(d.shape, "written to", OUT)
    print(d.describe().T[["min", "mean", "max"]].round(3).to_string())
