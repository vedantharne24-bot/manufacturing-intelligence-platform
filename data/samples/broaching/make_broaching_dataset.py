"""Synthetic broaching trials for testing the Train a Model page.   python data/samples/broaching/make_broaching_dataset.py

SYNTHETIC: generated from textbook broaching relations plus random scatter. Not measured data.

Process: pull broaching on hydraulic broaching machines (internal round holes, splines, keyways, external surfaces).
  chip thickness       h   = rise per tooth (RPT)                                         [mm]
  specific force       kc  = kc1.1 * h^-mc * (HB / HB_ref)^0.5   (Kienzle, hardness-corrected) [N/mm2]
  teeth in cut         ze  = floor(L / p) + 1, at most the number of cutting teeth
  peak force           F   = kc * b * h * ze * coolant * (1 + strokes since regrind / 8000)  [N]
  cutting teeth        Nc  = ceil(stock / RPT); broach length Lb = (Nc + 4 finishing + 6 pilot/shank) * p
  stroke               S   = Lb + L + 40 mm clearance
  cycle time           t   = S / v_cut + S / v_return + 3.5 s dwell                       [s]
  ram power            P   = F * v / 60 000 / eta + P_idle                                [kW]
  energy per part      E   = P * cut time + P_idle * (return + dwell)                     [kJ]
  roughness            Ra  ~ RPT^0.7, falls with speed, carbide and oil, rises with wear  [um]
Runs that would exceed the machine's pull capacity are not generated (they would not be run).
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
SEED = 11
N_SETUPS = 90
RUNS_PER_SETUP = 10          # 900 runs, 90 broach setups

# material: (kc1.1 N/mm2, mc, reference HB, HB range, Ra factor, max cutting speed HSS m/min)
MAT = {
    "Steel C45 (1045)":      (1700, .25, 200, (170, 230), 1.00, 9),
    "Alloy steel 42CrMo4":   (2000, .24, 260, (230, 300), 1.10, 7),
    "Grey cast iron GG25":   (1150, .27, 200, (180, 230), 1.20, 10),
    "Aluminium 7075":        (750, .25, 150, (140, 160), .80, 20),
    "Stainless steel 316":   (2300, .21, 180, (160, 200), 1.25, 5),
}
# broach type: (width or perimeter range mm, stock range mm, RPT range mm)
TYPES = {
    "Internal round": ((60, 160), (.3, 1.2), (.015, .05)),
    "Internal spline": ((90, 260), (1.0, 3.5), (.03, .08)),
    "Keyway": ((5, 20), (2.0, 6.0), (.05, .15)),
    "External surface": ((20, 80), (1.0, 4.0), (.05, .15)),
}
MACHINES = {  # pull capacity kN, efficiency, idle kW, return speed m/min
    "Vertical pull-down 100 kN": (100, .78, 2.2, 25),
    "Horizontal 200 kN": (200, .80, 3.5, 30),
    "Surface broaching 300 kN": (300, .82, 5.0, 35),
}
COOLANT = {"Neat cutting oil": (.92, .85), "Water-soluble emulsion": (1.00, 1.00)}    # (force, roughness)
TOOL = {"HSS": (1.0, 1.0, 1.0), "Carbide-tipped": (.97, .80, 2.5)}                   # (force, roughness, speed multiplier)
OPERATORS = ["A. Kulkarni", "R. Shaikh", "S. Patil", "M. Joshi", "P. Deshmukh", "K. Rao", "N. Iyer", "T. Bhosale", "V. Pawar", "D. Gupta", "J. Fernandes", "H. Naik"]
NOTE_TEXT = ["chatter at entry", "burr on exit edge", "coolant topped up", "pilot re-aligned", "chip packing noticed", "first part after regrind"]


def make():
    r = np.random.RandomState(SEED)
    rows, run = [], 0
    t0 = pd.Timestamp("2025-03-03 07:00")
    for s in range(N_SETUPS):
        # one setup = one machine, broach, material, tool material and coolant
        mat = r.choice(list(MAT))
        kc1, mc, hb_ref, (hb_lo, hb_hi), raf, vmax = MAT[mat]
        typ = r.choice(list(TYPES))
        (b_lo, b_hi), (st_lo, st_hi), (rpt_lo, rpt_hi) = TYPES[typ]
        tool = r.choice(list(TOOL), p=[.65, .35])
        tf, tra, tspeed = TOOL[tool]
        cool = r.choice(list(COOLANT))
        cf, cra = COOLANT[cool]
        b = round(float(r.uniform(b_lo, b_hi)), 1)               # cut width (keyway, surface) or perimeter (round, spline)
        stock = round(float(r.uniform(st_lo, st_hi)), 2)
        rpt = round(float(r.uniform(rpt_lo, rpt_hi)), 3)
        strokes = int(r.randint(0, 2500))
        setup_bias = r.normal(1, .035)
        mach = None
        for _ in range(200):                                     # pick a machine and part length that the machine can pull
            m = r.choice(list(MACHINES))
            L = float(r.choice([20, 25, 30, 40, 50, 60, 80, 100]))
            p = float(np.clip(round(1.75 * math.sqrt(L) * r.uniform(.9, 1.1), 1), 4, 25))
            nc = math.ceil(stock / rpt)
            ze = min(math.floor(L / p) + 1, nc)
            hb = (hb_lo + hb_hi) / 2
            kc = kc1 * rpt ** -mc * (hb / hb_ref) ** .5
            f_peak = kc * b * rpt * ze * cf * tf * 1.35          # with full wear allowance
            if f_peak <= .95 * MACHINES[m][0] * 1000:
                mach = m
                break
        if mach is None:
            continue
        cap, eta, idle, v_ret = MACHINES[mach]
        lb = (nc + 4 + 6) * p
        for k in range(RUNS_PER_SETUP):
            run += 1
            hb_i = round(float(r.uniform(hb_lo, hb_hi)))
            v = round(float(r.uniform(.4, 1.0) * vmax * tspeed), 1)
            strokes_i = strokes + k * int(r.randint(8, 30))
            wear = strokes_i / 8000
            kc = kc1 * rpt ** -mc * (hb_i / hb_ref) ** .5
            force = kc * b * rpt * ze * cf * tf * (1 + wear) * setup_bias * r.normal(1, .03)
            stroke = lb + L + 40
            t_cut = stroke / (v * 1000 / 60)
            t_ret = stroke / (v_ret * 1000 / 60)
            cycle = (t_cut + t_ret + 3.5) * r.normal(1, .012)
            p_cut = force * v / 60000
            power = (p_cut / eta + idle) * r.normal(1, .03)
            energy = power * t_cut + idle * (t_ret + 3.5)
            ra = (.8 * raf * tra * cra * (rpt / .05) ** .7 * (v / 8) ** -.2 * (1 + 1.5 * wear) * setup_bias + .15) * r.lognormal(0, .09)
            when = t0 + pd.Timedelta(minutes=int(s * 600 + k * r.randint(3, 9)))
            rows.append({
                "Part ID": f"BR-{when:%y%m%d}-{r.randint(1000, 9999)}-{run:04d}",
                "Timestamp": when.strftime("%Y-%m-%d %H:%M"),
                "Setup": f"S{s + 1:02d}", "Operator": r.choice(OPERATORS), "Machine": mach, "Broach type": typ, "Material": mat,
                "Hardness (HB)": hb_i, "Tool material": tool, "Coolant": cool,
                "Cut width or perimeter (mm)": b, "Workpiece length (mm)": L, "Stock removed (mm)": stock,
                "Rise per tooth (mm)": rpt, "Tooth pitch (mm)": p, "Cutting speed (m/min)": v, "Strokes since regrind": strokes_i,
                "Teeth in cut": ze, "Broach length (mm)": round(lb, 1),
                "Cycle time (s)": round(cycle, 2), "Peak broaching force (kN)": round(force / 1000, 2), "Ram power (kW)": round(power, 3),
                "Surface roughness Ra (um)": round(ra, 3), "Energy per part (kJ)": round(energy, 2),
                "Notes": r.choice(NOTE_TEXT) if r.rand() < .07 else "",
            })
    df = pd.DataFrame(rows)
    # gaps, as in a real log: the hardness tester and the roughness gauge were not used on every part
    df.loc[r.choice(len(df), 35, replace=False), "Hardness (HB)"] = np.nan
    df.loc[r.choice(len(df), 20, replace=False), "Surface roughness Ra (um)"] = np.nan
    return df


def write(df):
    df.to_csv(OUT / "broaching_trials.csv", index=False)
    with pd.ExcelWriter(OUT / "broaching_trials.xlsx") as x:
        df.to_excel(x, sheet_name="Trials", index=False)
        pd.DataFrame({"Note": ["SYNTHETIC test data for the Train a Model page. Generated by make_broaching_dataset.py; not measured."]}).to_excel(x, sheet_name="About", index=False)
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    cols = ["Part ID", "Setup", "Broach type", "Material", "Tool material", "Cut width or perimeter (mm)", "Workpiece length (mm)", "Stock removed (mm)",
            "Rise per tooth (mm)", "Tooth pitch (mm)", "Cutting speed (m/min)", "Cycle time (s)", "Peak broaching force (kN)"]
    short = ["part_id", "setup", "broach_type", "material", "tool", "width_mm", "length_mm", "stock_mm", "rpt_mm", "pitch_mm", "v_m_min", "cycle_s", "force_kn"]
    body = df[cols].astype(object).where(df[cols].notna(), "").values.tolist()
    t = Table([short] + body, repeatRows=1)
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 6.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1)]))
    SimpleDocTemplate(str(OUT / "broaching_trials.pdf"), pagesize=landscape(A4), topMargin=28, bottomMargin=28, leftMargin=20, rightMargin=20).build(
        [Paragraph("Broaching trials (synthetic test data)", getSampleStyleSheet()["Title"]), t])


if __name__ == "__main__":
    d = make()
    write(d)
    print(d.shape, "written to", OUT)
    print(d.describe().T[["min", "mean", "max"]].round(3).to_string())
    print(d["Broach type"].value_counts().to_string())
