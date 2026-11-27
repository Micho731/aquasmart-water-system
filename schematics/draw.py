"""Draw the three AquaSmart schematics (with the fixes) into media/.

    pip install schemdraw
    python schematics/draw.py
"""
import pathlib

import schemdraw
import schemdraw.elements as elm

OUT = pathlib.Path(__file__).resolve().parent.parent / "media"
schemdraw.config(fontsize=11, lw=1.2, bgcolor="white")  # solid background: readable in GitHub dark mode
FIX = "#c2410c"   # parts added or changed compared with the build


def level_indicator():
    levels = [("25 %", "blue"), ("50 %", "green"), ("75 %", "yellow"), ("100 %", "red")]
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.2)
        top = 0
        xs = [i * 7.2 for i in range(4)]
        elm.Line().at((xs[0] - 6.0, top)).to((xs[-1], top))
        elm.Vdd().at((xs[0] - 6.0, top)).label("+5 V")
        for i, (x, (lvl, colour)) in enumerate(zip(xs, levels)):
            elm.Dot().at((x, top))
            elm.Resistor().at((x, top)).down().label("220 Ω", loc="bottom")
            elm.LED().down().label(colour, loc="bottom")
            q = elm.BjtNpn(circle=True).right().anchor("collector").label(f"Q{i+1}\n2N3904", loc="right")
            elm.Ground().at(q.emitter)
            elm.Line().at(q.base).left().length(0.7)
            nb = d.here
            elm.Dot()
            elm.Resistor().left().length(2.2).label("1 kΩ", loc="top").color(FIX)
            elm.Dot(open=True).label(f"probe\n{lvl}", loc="left")
            elm.Resistor().at(nb).down().length(2.2).label("100 kΩ", loc="top").color(FIX)
            elm.Ground()
        # common probe at the bottom of the tank, tied to +5 V
        elm.Line().at((xs[0] - 6.0, top)).down().length(7.6)
        elm.Dot(open=True).label("common probe\n(tank bottom)", loc="bottom")
        elm.Label().at((xs[0] - 6.0, -9.8)).label(
            "Water between the common probe and a level probe turns that transistor on.   "
            "Orange: added (base resistor, base pull-down).", loc="right", fontsize=10, halign="left")
        d.save(OUT / "sch_level.png", dpi=170, transparent=False)


def source_pump():
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.2)
        elm.Vdd().at((0, 0)).label("+12 V")
        elm.Line().right().length(6)
        top = d.here
        coil = elm.Inductor2(loops=3).at(top).down().label("relay K1\ncoil", loc="bottom")
        elm.Line().down().length(0.6)
        q = elm.BjtNpn(circle=True).right().anchor("collector").label("Q1\n2N3904", loc="right")
        elm.Ground().at(q.emitter)
        # flyback diode across the coil
        elm.Line().at(top).right().length(3.0)
        elm.Diode().down().reverse().toy(coil.end).label("1N4007", loc="bottom")
        elm.Line().left().tox(coil.end)
        elm.Dot().at(coil.end)
        elm.Dot().at(top)
        # probe input
        elm.Line().at(q.base).left().length(0.7)
        nb = d.here
        elm.Dot()
        elm.Resistor().left().length(2.4).label("1 kΩ", loc="top")
        p = d.here
        elm.Dot(open=True).label("probe at the\nfull level", loc="left")
        elm.Resistor().at(nb).down().length(2.2).label("100 kΩ", loc="top").color(FIX)
        elm.Ground()
        elm.Line().at((0, 0)).down().length(abs(p[1]) + 2.2)
        elm.Dot(open=True).label("common probe\n(tank bottom)", loc="bottom")
        # pump side: 12 V -> COM, NC -> pump -> GND
        x0 = 13
        elm.Vdd().at((x0, 0)).label("+12 V")
        elm.Line().down().length(0.8)
        elm.Switch(nc=True).down().label("K1\nNC contact", loc="bottom")
        elm.Line().down().length(0.6)
        elm.Motor().down().label("source\npump", loc="bottom")
        elm.Ground()
        elm.Label().at((-1, -8.4)).label(
            "Tank not full: Q1 off, relay released, NC closed, pump on.   "
            "Full: water reaches the probe, relay pulls in, pump off.   Orange: added.",
            loc="right", fontsize=10, halign="left")
        d.save(OUT / "sch_source_pump.png", dpi=170, transparent=False)


def irrigation():
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.2)
        # soil probe divider
        elm.Vdd().at((-2.5, 0)).label("+5 V")
        elm.Line().down().length(0.8)
        elm.Dot(open=True).label("soil probe A", loc="left")
        elm.Line().down().length(1.0).linestyle(":")
        elm.Dot(open=True).label("soil probe B", loc="left")
        elm.Line().down().length(0.8)
        node_s = d.here
        elm.Dot()
        elm.Resistor().down().label("10 kΩ", loc="bottom").color(FIX)
        elm.Ground()
        # comparator with hysteresis
        elm.Resistor().at(node_s).right().length(5.5).label("10 kΩ", loc="top").color(FIX)
        n_plus = d.here
        elm.Dot()
        oa = elm.Opamp(leads=True).right().anchor("in2").label("½ LM358", loc="center", ofst=(0.1, 0)).color(FIX)
        # threshold pot: +5 V -> pot -> GND, wiper to IN-
        jx = oa.in1[0] - 0.5
        elm.Line().at(oa.in1).left().tox(jx)
        elm.Line().up().length(1.3)
        tap_y = d.here[1]
        px = jx - 1.6
        pot = elm.Potentiometer().down().at((px, tap_y + 1.1))
        elm.Label().at((px - 0.6, tap_y)).label("10 kΩ\nthreshold", loc="left", halign="right")
        elm.Vdd().at(pot.start).label("+5 V")
        elm.Ground().at(pot.end)
        elm.Line().at(pot.tap).tox(jx)
        # hysteresis resistor from the output back to IN+
        elm.Line().at(n_plus).down().length(1.6)
        elm.Resistor().right().tox(oa.out[0] + 0.8).label("100 kΩ (hysteresis)", loc="bottom").color(FIX)
        elm.Line().up().toy(oa.out[1])
        elm.Line().at(oa.out).right().length(0.8)
        out = d.here
        elm.Dot()
        elm.Line().right().length(1.4)
        w = d.here
        elm.Dot()
        # WET LED, sourced by the comparator output
        elm.Resistor().at(w).down().length(1.8).label("330 Ω", loc="bottom")
        elm.LED().down().label("WET\ngreen", loc="bottom")
        elm.Ground()
        # relay driver
        elm.Resistor().at(w).right().length(3.2).label("1 kΩ", loc="top")
        nb = d.here
        elm.Dot()
        elm.Line().right().length(0.7)
        q = elm.BjtNpn(circle=True).right().anchor("base").label("Q2\n2N3904", loc="right")
        elm.Resistor().at(nb).down().length(1.8).label("10 kΩ", loc="bottom").color(FIX)
        elm.Ground()
        elm.Ground().at(q.emitter)
        elm.Line().at(q.collector).up().length(0.4)
        cbot = d.here
        elm.Dot()
        elm.Inductor2(loops=3).up().label("relay K2\ncoil", loc="bottom")
        ctop = d.here
        elm.Dot()
        elm.Line().up().length(0.5)
        elm.Vdd().label("+12 V")
        elm.Line().at(cbot).right().length(2.6)
        elm.Diode().up().toy(ctop).label("1N4007", loc="bottom")
        elm.Line().left().tox(ctop[0])
        # pump on the NC contact, DRY LED across the pump
        x0 = q.collector[0] + 7
        elm.Vdd().at((x0, ctop[1] + 0.5)).label("+12 V")
        elm.Line().down().length(0.6)
        elm.Switch(nc=True).down().label("K2\nNC contact", loc="bottom")
        elm.Line().down().length(0.6)
        pt = d.here
        elm.Dot()
        elm.Motor().down().label("irrigation\npump", loc="bottom")
        pb = d.here
        elm.Dot()
        elm.Ground()
        elm.Line().at(pt).right().length(2.2)
        elm.Resistor().down().length(1.6).label("1 kΩ", loc="bottom")
        elm.LED().down().toy(pb[1]).label("DRY\nred", loc="bottom")
        elm.Line().left().tox(pb[0])
        elm.Label().at((-4.5, node_s[1] - 6.4)).label(
            "Dry soil: high resistance, low voltage at IN+, output low, relay released, NC closed, pump and DRY LED on.   "
            "Orange: added or changed (LM358 replaces the 741).",
            loc="right", fontsize=10, halign="left")
        d.save(OUT / "sch_irrigation.png", dpi=170, transparent=False)


if __name__ == "__main__":
    level_indicator()
    source_pump()
    irrigation()
    print("schematics written to", OUT)
