"""AquaSmart: design checks for the three circuits.

1. Tank level indicator: 4 probes, 4 transistors, 4 LEDs (25/50/75/100 %).
2. Source pump: one probe at the top of the tank switches a relay; the pump is
   wired to the relay's normally closed (NC) contact, so it runs until the
   tank is full.
3. Irrigation: soil probes feed a comparator with hysteresis; the irrigation
   pump (also on an NC contact) runs while the soil is dry.

Every function is plain arithmetic on the component values in the schematics,
so the numbers in the README can be re-derived with `python calc/run.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------- parts ----
V_LOGIC = 5.0        # indicator and comparator supply (V)
V_PUMP = 12.0        # relay and pump supply (V)
VBE_ON = 0.75        # 2N3904 base-emitter voltage when saturated (V)
VCE_SAT = 0.1        # 2N3904 collector-emitter voltage when saturated (V)
BETA_MIN = 30        # 2N3904 worst-case current gain at 30-50 mA (datasheet hFE min)
BETA_LED = 100       # 2N3904 minimum current gain at 10 mA (datasheet hFE min)

LED_VF = {"red": 2.0, "yellow": 2.0, "green": 2.1, "blue": 3.0}   # typical, at ~10 mA
PANEL = {25: "blue", 50: "green", 75: "yellow", 100: "red"}        # as on the build's panel

RELAY_COIL_OHMS = 400.0   # typical 12 V 5-pin relay coil (30 mA)


def led_current(vs: float, vf: float, r: float, vce: float = VCE_SAT) -> float:
    """Current through an LED + series resistor switched by a saturated transistor (A)."""
    return max(0.0, (vs - vf - vce) / r)


def max_probe_resistance(vs: float, r_base: float, r_pulldown: float,
                         i_load: float, beta: float, vbe: float = VBE_ON) -> float:
    """Largest water (or soil) resistance between the probes that still saturates the transistor.

    The probe path (water + r_base) must supply the base current i_load/beta
    plus the current taken by the base pull-down resistor.
    """
    i_needed = i_load / beta + vbe / r_pulldown
    return (vs - vbe) / i_needed - r_base


# ------------------------------------------------------ 1. level indicator --
@dataclass
class LevelIndicator:
    r_led: float = 220.0
    r_base: float = 1e3          # fix: limits base current if a probe touches the common probe
    r_pulldown: float = 100e3    # fix: keeps a dry probe's transistor off
    probes: tuple = (25, 50, 75, 100)

    def leds(self, level_pct: float) -> dict:
        """Which LEDs are lit for a water level (percent of tank height)."""
        return {p: level_pct >= p for p in self.probes}

    def led_currents(self) -> dict:
        return {p: led_current(V_LOGIC, LED_VF[PANEL[p]], self.r_led) for p in self.probes}

    def max_water_resistance(self) -> float:
        i_led = max(self.led_currents().values())
        return max_probe_resistance(V_LOGIC, self.r_base, self.r_pulldown, i_led, BETA_LED)

    def shorted_probe_base_current(self) -> float:
        """Base current if a probe touches the common probe directly (A)."""
        if self.r_base == 0:
            return float("inf")
        return (V_LOGIC - VBE_ON) / self.r_base


# ----------------------------------------------------------- 2. source pump --
@dataclass
class SourcePump:
    r_base: float = 1e3
    r_pulldown: float = 100e3    # fix: dry probe = floating base without it
    r_coil: float = RELAY_COIL_OHMS

    def coil_current(self) -> float:
        return (V_PUMP - VCE_SAT) / self.r_coil

    def max_water_resistance(self) -> float:
        return max_probe_resistance(V_PUMP, self.r_base, self.r_pulldown,
                                    self.coil_current(), BETA_MIN)

    @staticmethod
    def pump_on(tank_full: bool) -> bool:
        """Probe in water -> transistor on -> relay pulls in -> NC opens -> pump off."""
        relay_energised = tank_full
        return not relay_energised


# ------------------------------------------------------------ 3. irrigation --
@dataclass
class Irrigation:
    """Soil probe divider -> LM358 comparator with hysteresis -> relay -> pump (NC).

    Soil divider: +5 V -> soil (R_soil) -> node S -> r_pd -> GND.
    Comparator A: IN- = threshold (pot wiper), IN+ = S through r_in, with
    r_fb from the output back to IN+ (positive feedback = hysteresis).
    """
    r_pd: float = 10e3
    r_in: float = 10e3
    r_fb: float = 100e3
    v_ref: float = 2.5           # threshold pot wiper (V)
    v_oh: float = 3.5            # LM358 output high on 5 V with the LED and base loads (V)
    v_ol: float = 0.0

    def sensor_voltage(self, r_soil: float) -> float:
        return V_LOGIC * self.r_pd / (self.r_pd + r_soil)

    def v_plus(self, v_s: float, v_out: float) -> float:
        return (v_s * self.r_fb + v_out * self.r_in) / (self.r_in + self.r_fb)

    def thresholds_v(self) -> tuple[float, float]:
        """Sensor voltage at which the output goes high (soil turns wet) and low (turns dry)."""
        k = (self.r_in + self.r_fb) / self.r_fb
        v_up = self.v_ref * k - self.v_ol * self.r_in / self.r_fb
        v_down = self.v_ref * k - self.v_oh * self.r_in / self.r_fb
        return v_up, v_down

    def thresholds_ohms(self) -> tuple[float, float]:
        """Soil resistance below which it counts as wet, and above which it counts as dry."""
        v_up, v_down = self.thresholds_v()
        to_r = lambda v: self.r_pd * (V_LOGIC / v - 1)
        return to_r(v_up), to_r(v_down)

    def step(self, r_soil: float, out_high: bool) -> bool:
        """Comparator output after one update (True = high = soil wet)."""
        v_out = self.v_oh if out_high else self.v_ol
        return self.v_plus(self.sensor_voltage(r_soil), v_out) > self.v_ref

    @staticmethod
    def pump_on(out_high: bool) -> bool:
        """Output high (wet) -> transistor on -> relay pulls in -> NC opens -> pump off."""
        return not out_high


def relay_base_current(v_out: float, r_base: float = 1e3, r_pulldown: float = 10e3,
                       vbe: float = VBE_ON) -> float:
    """Base current into the relay transistor from a comparator output (A); 0 if it stays off."""
    i = (v_out - vbe) / r_base - vbe / r_pulldown
    return max(0.0, i)


def watering_run(hysteresis: bool, hours: float = 24, noise_ohms: float = 300.0,
                 seed: int = 1) -> dict:
    """Soil dries slowly and is watered while the pump runs; count pump starts.

    The soil probe reading has a small random fluctuation (`noise_ohms`), as a
    real probe in moist soil does. Without hysteresis the pump starts and stops
    many times each time the soil crosses the threshold.
    """
    import random

    rng = random.Random(seed)
    irr = Irrigation() if hysteresis else Irrigation(r_fb=1e12)
    r_soil, out_high = 5e3, True
    trace, starts, pump_prev = [], 0, False
    for t in range(int(hours * 360)):                   # 10 s steps
        reading = r_soil + rng.uniform(-noise_ohms, noise_ohms)
        out_high = irr.step(reading, out_high)
        pump = irr.pump_on(out_high)
        if pump and not pump_prev:
            starts += 1
        pump_prev = pump
        # soil model: resistance rises 0.03 % per step while drying (a few hours
        # per cycle) and falls 1 % per step while watering (a few minutes)
        r_soil = r_soil * (0.99 if pump else 1.0003)
        trace.append((t / 360, reading, pump))
    return {"starts": starts, "trace": trace}
