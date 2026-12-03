"""Pure engineering equations. Every function states its units and is unit-tested.

Sources: Groover, Fundamentals of Modern Manufacturing; Kalpakjian & Schmid, Manufacturing Engineering and
Technology; Kienzle specific cutting force model; Malkin & Guo, Grinding Technology; Rosato, Injection Molding
Handbook; Rauwendaal, Polymer Extrusion; ISO/TR 18491 (arc energy).
"""
from math import cos, exp, log, pi, radians, sin, sqrt, tan


def _pos(**kw):
    for k, v in kw.items():
        if not v > 0:
            raise ValueError(f"{k} must be greater than zero")


# --- machining -------------------------------------------------------------
def feed_vector_3d(x, y, z):
    """|F| = sqrt(X^2 + Y^2 + Z^2), same unit as inputs."""
    return sqrt(x * x + y * y + z * z)


def cutting_speed(diameter_mm, rpm):
    """vc [m/min] = pi D n / 1000"""
    return pi * diameter_mm * rpm / 1000


def turning_time_min(length_mm, feed_mm_rev, rpm):
    """t [min] = L / (f n)"""
    _pos(feed=feed_mm_rev, rpm=rpm)
    return length_mm / (feed_mm_rev * rpm)


def drilling_time_min(depth_mm, feed_mm_rev, rpm):
    """t [min] = effective depth / (f n)"""
    _pos(feed=feed_mm_rev, rpm=rpm)
    return depth_mm / (feed_mm_rev * rpm)


def drill_point_allowance(diameter_mm, point_angle_deg=118):
    """A [mm] = 0.5 D tan(90 - theta/2)"""
    return 0.5 * diameter_mm * tan(radians(90 - point_angle_deg / 2))


def milling_feed_mm_min(feed_per_tooth, teeth, rpm):
    """vf = fz z n"""
    return feed_per_tooth * teeth * rpm


def kienzle_kc(kc11, mc, h_mm):
    """kc [N/mm2] = kc1.1 h^-mc, chip thickness h in mm"""
    _pos(h=h_mm)
    return kc11 * h_mm ** (-mc)


def milling_mean_chip(fz, ae, d):
    """Mean chip thickness for peripheral engagement: hm ~ fz sqrt(ae/D), capped at fz."""
    return fz * min(1.0, sqrt(ae / d))


def cutting_power_kw(mrr_mm3_min, kc):
    """Pc [kW] = Q kc / 60e6 with Q in mm3/min and kc in N/mm2"""
    return mrr_mm3_min * kc / 60e6


def taylor_life_min(vc, c, n):
    """T [min] = (C / vc)^(1/n)"""
    _pos(vc=vc, n=n)
    return (c / vc) ** (1 / n)


def ideal_roughness_ra_um(feed_mm_rev, nose_radius_mm):
    """Ra [um] ~ f^2 / (32 r) x 1000"""
    return feed_mm_rev ** 2 / (32 * nose_radius_mm) * 1000


# --- grinding ---------------------------------------------------------------
def grinding_mrr_mm3_s(depth_mm, width_mm, work_speed_m_min):
    return depth_mm * width_mm * work_speed_m_min * 1000 / 60


# --- sheet metal ------------------------------------------------------------
def v_bend_force_n(uts_mpa, length_mm, thickness_mm, die_opening_mm, k=1.33):
    """F = k UTS L t^2 / V (Groover, V-bending k = 1.33)"""
    return k * uts_mpa * length_mm * thickness_mm ** 2 / die_opening_mm


def shear_force_n(shear_mpa, perimeter_mm, thickness_mm):
    """F = tau p t"""
    return shear_mpa * perimeter_mm * thickness_mm


# --- welding ----------------------------------------------------------------
def arc_time_s(length_mm, travel_mm_s, passes):
    _pos(travel_speed=travel_mm_s)
    return passes * length_mm / travel_mm_s


def heat_input_kj_mm(voltage, current, travel_mm_s, efficiency):
    """HI = eta U I / (1000 v)"""
    _pos(travel_speed=travel_mm_s)
    return efficiency * voltage * current / (1000 * travel_mm_s)


# --- polymers ---------------------------------------------------------------
def cooling_time_s(wall_mm, diffusivity_mm2_s, melt_c, mould_c, eject_c):
    """t = s^2 / (pi^2 a) ln( (4/pi) (Tm - Tw)/(Te - Tw) ), one-dimensional plate"""
    if not melt_c > eject_c > mould_c:
        raise ValueError("Temperatures must satisfy melt > ejection > mould.")
    return wall_mm ** 2 / (pi ** 2 * diffusivity_mm2_s) * log(4 / pi * (melt_c - mould_c) / (eject_c - mould_c))


def clamp_force_kn(cavity_pressure_bar, projected_area_cm2):
    """F [kN]: 1 bar x 1 cm2 = 10 N"""
    return cavity_pressure_bar * projected_area_cm2 / 100


def heating_kj(mass_kg, cp_kj_kgk, delta_t, fusion_kj_kg=0.0):
    return mass_kg * (cp_kj_kgk * delta_t + fusion_kj_kg)


def extruder_drag_flow_m3_s(screw_d_mm, channel_mm, rpm, helix_deg=17.66):
    """Qd = 0.5 pi^2 D^2 N h sin(a) cos(a) (metering zone, zero back-pressure)"""
    d, h, n, a = screw_d_mm / 1000, channel_mm / 1000, rpm / 60, radians(helix_deg)
    return 0.5 * pi ** 2 * d ** 2 * n * h * sin(a) * cos(a)


# --- mixing -----------------------------------------------------------------
def mixing_power_w(np_, density, rps, impeller_d_m):
    """P = Np rho N^3 D^5 (turbulent, Re > 1e4)"""
    return np_ * density * rps ** 3 * impeller_d_m ** 5


def impeller_reynolds(density, rps, d_m, viscosity_pa_s):
    return density * rps * d_m ** 2 / viscosity_pa_s


# --- hydraulics -------------------------------------------------------------
def ram_force_kn(pressure_bar, ram_d_mm):
    """F = p A"""
    return pressure_bar * 0.1 * pi * ram_d_mm ** 2 / 4 / 1000


def deep_draw_force_kn(cup_d_mm, blank_d_mm, thickness_mm, uts_mpa):
    """F = pi Dp t UTS (Db/Dp - 0.7) (Groover)"""
    return pi * cup_d_mm * thickness_mm * uts_mpa * (blank_d_mm / cup_d_mm - 0.7) / 1000


# --- energy -----------------------------------------------------------------
def energy_kwh(kw, seconds):
    return kw * seconds / 3600
