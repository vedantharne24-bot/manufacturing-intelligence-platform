"""Hand-worked reference values."""
from math import pi
import pytest
from backend.app.processes import equations as eq


def near(v, rel=1e-4): return pytest.approx(v, rel=rel)


def test_feed_vector(): assert eq.feed_vector_3d(3, 4, 12) == near(13)
def test_turning_time(): assert eq.turning_time_min(160, .2, 800) == near(1.0)
def test_drilling_time(): assert eq.drilling_time_min(36, .2, 600) == near(.3)
def test_point_allowance(): assert eq.drill_point_allowance(10, 118) == near(3.00430)
def test_cutting_speed(): assert eq.cutting_speed(100, 1000) == near(314.159)
def test_cutting_power(): assert eq.cutting_power_kw(60000, 2000) == near(2.0)
def test_kienzle(): assert eq.kienzle_kc(1700, .25, 1) == near(1700) and eq.kienzle_kc(1600, .25, .0625) == near(3200)
def test_taylor(): assert eq.taylor_life_min(150, 300, .25) == near(16)
def test_roughness(): assert eq.ideal_roughness_ra_um(.2, .8) == near(1.5625)
def test_v_bend(): assert eq.v_bend_force_n(400, 1000, 2, 16) == near(1.33 * 400 * 1000 * 4 / 16)
def test_shear(): assert eq.shear_force_n(310, 100, 2) == near(62000)
def test_heat_input(): assert eq.heat_input_kj_mm(25, 200, 5, .8) == near(.8)
def test_arc_time(): assert eq.arc_time_s(300, 5, 2) == near(120)
def test_clamp(): assert eq.clamp_force_kn(400, 100) == near(400)
def test_cooling(): assert eq.cooling_time_s(2, .1, 220, 40, 90) == near(4 / (pi ** 2 * .1) * 1.5230, 1e-3)
def test_ram(): assert eq.ram_force_kn(200, 220) == near(20 * pi * 220 ** 2 / 4000)
def test_draw(): assert eq.deep_draw_force_kn(100, 180, 1.5, 400) == near(pi * 100 * 1.5 * 400 * 1.1 / 1000)
def test_mixing(): assert eq.mixing_power_w(5, 1000, 2, .3) == near(5 * 1000 * 8 * .00243)
def test_reynolds(): assert eq.impeller_reynolds(1000, 2, .3, .001) == near(180000)
def test_energy(): assert eq.energy_kwh(10, 1800) == near(5)


@pytest.mark.parametrize("f", [lambda: eq.turning_time_min(10, 0, 100), lambda: eq.turning_time_min(10, .1, 0), lambda: eq.drilling_time_min(10, -.1, 100),
                               lambda: eq.arc_time_s(10, 0, 1), lambda: eq.taylor_life_min(0, 300, .25), lambda: eq.cooling_time_s(2, .1, 90, 40, 90)])
def test_invalid_physics_rejected(f):
    with pytest.raises(ValueError):
        f()
