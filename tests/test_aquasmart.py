import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "calc"))
from aquasmart import (Irrigation, LevelIndicator, SourcePump,  # noqa: E402
                       relay_base_current, watering_run)


def test_level_leds_follow_water():
    lvl = LevelIndicator()
    assert lvl.leds(10) == {25: False, 50: False, 75: False, 100: False}
    assert lvl.leds(60) == {25: True, 50: True, 75: False, 100: False}
    assert all(lvl.leds(100).values())


def test_led_currents_within_rating():
    for p, i in LevelIndicator().led_currents().items():
        assert 5e-3 < i < 20e-3, (p, i)


def test_base_resistor_limits_short():
    assert LevelIndicator().shorted_probe_base_current() == pytest.approx(4.25e-3)
    assert LevelIndicator(r_base=0).shorted_probe_base_current() == float("inf")


def test_probes_work_through_water():
    # tap water between nearby probes is usually a few kOhm; the circuits must tolerate more
    assert LevelIndicator().max_water_resistance() > 20e3
    assert SourcePump().max_water_resistance() > 5e3


def test_source_pump_runs_until_full():
    assert SourcePump.pump_on(tank_full=False) is True
    assert SourcePump.pump_on(tank_full=True) is False


def test_irrigation_thresholds_have_a_gap():
    wet, dry = Irrigation().thresholds_ohms()
    assert wet == pytest.approx(8182, rel=1e-3)
    assert dry == pytest.approx(10833, rel=1e-3)
    assert dry - wet > 2e3


def test_irrigation_pump_runs_when_dry():
    irr = Irrigation()
    out = irr.step(20e3, out_high=True)          # very dry soil
    assert irr.pump_on(out) is True
    out = irr.step(3e3, out_high=out)            # soaked soil
    assert irr.pump_on(out) is False


def test_inside_the_band_output_holds():
    irr = Irrigation()
    assert irr.step(9.5e3, out_high=True) is True
    assert irr.step(9.5e3, out_high=False) is False


def test_741_low_output_would_hold_the_relay():
    # LM358 output low (about 0 V): transistor off. 741 on a 5 V supply stays 1.5-2 V above ground.
    assert relay_base_current(0.0) == 0.0
    assert relay_base_current(1.5) > 0.5e-3


def test_hysteresis_stops_chattering():
    with_h, without_h = watering_run(True), watering_run(False)
    assert with_h["starts"] < 10
    assert without_h["starts"] > 10 * with_h["starts"]
