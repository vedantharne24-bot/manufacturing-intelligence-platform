"""Raw files -> tidy modelling tables. Raw files are only ever read."""
import glob, io, re, zipfile
import numpy as np
import pandas as pd
from ml.paths import RAW


def cnc_umich():
    d = RAW / "cnc_umich_smart"
    meta = pd.read_csv(d / "train.csv")
    out = []
    for _, m in meta[meta.machining_finalized == "yes"].iterrows():
        t = pd.read_csv(d / f"experiment_{int(m.No):02d}.csv")
        run = (t.Machining_Process != t.Machining_Process.shift()).cumsum()
        for _, s in t.groupby(run):
            stage = s.Machining_Process.iloc[0]
            if not re.match(r"Layer \d (Up|Down)$", stage) or len(s) < 10:
                continue
            vx, vy, vz = (s[f"{a}1_CommandVelocity"].abs() for a in "XYZ")
            rps = s.S1_CommandVelocity.abs()
            out.append(dict(
                experiment=int(m.No), stage=stage.split()[1], direction=stage.split()[2],
                feed_rate_mm_s=float(m.feedrate), clamp_pressure_bar=float(m.clamp_pressure), tool_condition=m.tool_condition,
                spindle_max_rps=rps.max(), spindle_mean_rps=rps.mean(),
                feed_x_mean=vx.mean(), feed_y_mean=vy.mean(), feed_z_mean=vz.mean(),
                feed_vector_3d=float(np.sqrt(vx**2 + vy**2 + vz**2).mean()),
                duration_s=len(s) * 0.1, spindle_power_kw=s.S1_OutputPower.mean()))
    return pd.DataFrame(out)


def turning_h13():
    df = pd.concat([pd.read_csv(RAW / "turning_h13_ita" / f, na_values=["na"]) for f in ("Exp1.csv", "Exp2.csv")])
    num = ["TCond", "Init_diameter", "ap", "vc", "f", "Ra", "F"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    g = df.groupby(["Experiment", "Run_ID"], as_index=False)[num].mean()
    g = g.rename(columns={"TCond": "flank_wear_level", "Init_diameter": "diameter_mm", "ap": "depth_of_cut_mm", "vc": "cutting_speed_m_min",
                          "f": "feed_mm_rev", "Ra": "ra_um", "F": "resultant_force_n"})
    g["chip_area_mm2"] = g.depth_of_cut_mm * g.feed_mm_rev
    g["group"] = g[["cutting_speed_m_min", "feed_mm_rev", "depth_of_cut_mm", "flank_wear_level"]].astype(str).agg("|".join, axis=1)
    return g


def turning_316l():
    raw = pd.read_excel(RAW / "turning_316l_mql" / "experimental.xls", header=None, engine="xlrd")
    cols = ["cutting_speed_m_min", "feed_mm_rev", "lubrication_code", "flank_wear_mm", "ra_um", "force_n"]
    parts = [raw.iloc[2:, 1:7], raw.iloc[2:, 9:15]]
    df = pd.concat([pd.DataFrame(p.values, columns=cols) for p in parts])
    for c in cols:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", "."), errors="coerce")
    df = df.dropna().reset_index(drop=True)
    df["group"] = df[cols[:3]].astype(str).agg("|".join, axis=1)
    return df


def milling_cfaa():
    df = pd.read_csv(RAW / "milling_energy_cfaa" / "IBARMIA_dataset.csv").drop_duplicates()
    df = df.rename(columns={"speed_SPINDLE": "spindle_rpm", "load_X": "load_x_pct", "load_Z": "load_z_pct", "power_Z": "power_z_w",
                              "override_SPINDLE": "spindle_override_pct", "powerDrive_SPINDLE": "spindle_drive_kw"}).drop(columns="power_consumption").reset_index(drop=True)
    # Rows are shuffled and most look resampled by the publisher, so near-twins exist. Keep each neighbourhood on one side of the split.
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    df["group"] = KMeans(120, n_init=3, random_state=42).fit_predict(StandardScaler().fit_transform(df[["spindle_rpm", "load_x_pct", "load_z_pct", "power_z_w"]]))
    return df


def grinding_flute():
    d = pd.read_excel(RAW / "grinding_drill_flute" / "dataToolGrinding.xlsx")
    d["specimen"] = d[["Material", "GrindingWheel", "DoSet", "DcSet", "vf", "vc"]].astype(str).agg("|".join, axis=1)
    return d.rename(columns={"OuterDiameterGrindingWheel": "wheel_diameter_mm", "Material": "material", "GrindingWheel": "wheel",
        "DoSet": "outer_diameter_mm", "DcSet": "core_diameter_mm", "vf": "feed_mm_min", "vc": "wheel_speed_m_s",
        "CoAmount": "cobalt_pct", "GrainSizeWC": "wc_grain_um", "meanDTRQs": "spindle_torque_nm"})[
        ["specimen", "material", "wheel", "wheel_diameter_mm", "outer_diameter_mm", "core_diameter_mm", "feed_mm_min", "wheel_speed_m_s", "cobalt_pct", "wc_grain_um", "spindle_torque_nm"]]


def bending():
    import docx
    tabs = docx.Document(str(RAW / "bending_springback" / "t.docx")).tables
    ht = ["none", "quenched", "normalized", "annealed"]
    out = []
    for k, mat in enumerate(["Al 3003", "AISI 1040", "AISI 304"]):
        for j, kind in enumerate(("load", "hold")):
            for r in tabs[2 + 2 * k + j].rows[3:]:
                c = [x.text.strip() for x in r.cells]
                for i, h in enumerate(ht):
                    out.append(dict(material=mat, heat_treatment=h, load_kn=float(c[0]) if kind == "load" else 5.0,
                                    hold_s=float(c[0]) if kind == "hold" else 30.0, springback_deg=float(c[1 + 2 * i])))
    df = pd.DataFrame(out)
    df["group"] = df[["material", "heat_treatment", "load_kn", "hold_s"]].astype(str).agg("|".join, axis=1)
    return df


def welding_elte():
    z = zipfile.ZipFile(RAW / "welding_elte" / "w.zip")
    out = []
    for n in sorted(z.namelist()):
        m = re.search(r"welding_experiments_v1/(g\d+_(\d+))/(g\d+_s\d+)\.csv$", n)
        if not m:
            continue
        t = pd.read_csv(io.BytesIO(z.read(n)))
        on = t[t.TorchSignal == 1]
        if len(on) < 5:
            continue
        step = np.sqrt(on.X.diff()**2 + on.Y.diff()**2 + on.Z.diff()**2)
        out.append(dict(specimen=m[3], travel_speed_cm_min=float(m[2]), wire_feed_m_min=float(on.WireFeedSpeed.median()),
                        voltage_v=float(on.Voltage.median()), current_a=float(on.Current.median()), path_mm=float(step.sum()),
                        arc_time_s=(on.SysTimeMsecs.iloc[-1] - on.SysTimeMsecs.iloc[0]) / 1000))
    return pd.DataFrame(out)


def _inj():
    d = pd.read_csv(RAW / "injection_pp" / "Dataset.csv").rename(columns={
        "Tinj": "melt_temp_c", "tinj": "injection_time_s", "Pinj": "injection_pressure_bar", "Ph": "holding_pressure_bar",
        "Bp": "back_pressure_bar", "th": "holding_time_s", "energy": "energy_wh", "cycle_time": "cycle_time_s", "weight_avg": "part_weight_g"})
    d["group"] = d[["melt_temp_c", "injection_time_s", "injection_pressure_bar", "holding_pressure_bar", "back_pressure_bar", "holding_time_s"]].astype(str).agg("|".join, axis=1)
    return d


def injection_energy():
    d = _inj().dropna(subset=["energy_wh"])
    q1, q3 = d.energy_wh.quantile([.25, .75])
    return d[d.energy_wh.between(q1 - 3 * (q3 - q1), q3 + 3 * (q3 - q1))].reset_index(drop=True)


def injection_cycle():
    return _inj()


def injection_weight():
    return _inj().dropna(subset=["part_weight_g"]).reset_index(drop=True)


def extrusion_hme():
    d = pd.read_csv(RAW / "extrusion_hme" / "ProcessAndLabData.csv")
    d = d.rename(columns={"Mw(Da)": "mw_da", "Zone1Temp": "zone1_c", "Zone2Temp": "zone2_c", "Zone3Temp": "zone3_c", "Zone4Temp": "zone4_c",
                          "FeedRate": "feed_rate", "pTemp1_3": "melt_temp_c", "Pres2_3": "melt_pressure", "TestName": "trial"})
    d["mw_kda"] = pd.to_numeric(d.mw_da, errors="coerce") / 1000
    for c in ["zone1_c", "zone2_c", "zone3_c", "zone4_c", "feed_rate", "melt_temp_c", "melt_pressure"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.dropna(subset=["mw_kda"])[["trial", "zone1_c", "zone2_c", "zone3_c", "zone4_c", "feed_rate", "melt_temp_c", "melt_pressure", "mw_kda"]].reset_index(drop=True)


def hydraulic():
    z = zipfile.ZipFile(RAW / "hydraulic_uci" / "h.zip")
    mean = lambda f: pd.read_csv(io.BytesIO(z.read(f)), sep="\t", header=None).mean(axis=1)
    d = pd.DataFrame({"pressure1_bar": mean("PS1.txt"), "pressure2_bar": mean("PS2.txt"), "pressure3_bar": mean("PS3.txt"),
                      "flow1_l_min": mean("FS1.txt"), "oil_temp_c": mean("TS1.txt"), "vibration_mm_s": mean("VS1.txt"), "motor_power_w": mean("EPS1.txt")})
    p = pd.read_csv(io.BytesIO(z.read("profile.txt")), sep="\t", header=None)
    d["group"] = p.iloc[:, :4].astype(str).agg("|".join, axis=1)
    return d


BUILDERS = {f.__name__: f for f in (cnc_umich, turning_h13, turning_316l, milling_cfaa, grinding_flute, bending, welding_elte,
                                    injection_energy, injection_cycle, injection_weight, extrusion_hme, hydraulic)}
