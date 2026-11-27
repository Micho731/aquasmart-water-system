"""Compute every number in the README and draw the irrigation figure.

    python calc/run.py      -> prints the results, writes results.json and media/irrigation_hysteresis.png
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from aquasmart import (PANEL, Irrigation, LevelIndicator, SourcePump,  # noqa: E402
                       relay_base_current, watering_run)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    lvl, pump, irr = LevelIndicator(), SourcePump(), Irrigation()
    wet_ohms, dry_ohms = irr.thresholds_ohms()
    v_up, v_down = irr.thresholds_v()
    with_h, without_h = watering_run(True), watering_run(False)

    res = {
        "level_indicator": {
            "led_current_mA": {f"{p}% ({PANEL[p]})": round(i * 1e3, 1)
                               for p, i in lvl.led_currents().items()},
            "max_water_resistance_kohm": round(lvl.max_water_resistance() / 1e3, 1),
            "base_current_if_probes_touch_mA": {
                "with 1 kOhm": round(lvl.shorted_probe_base_current() * 1e3, 2),
                "without (as built)": "unlimited"},
        },
        "source_pump": {
            "relay_coil_current_mA": round(pump.coil_current() * 1e3, 1),
            "max_water_resistance_kohm": round(pump.max_water_resistance() / 1e3, 1),
        },
        "irrigation": {
            "sensor_threshold_V": {"turns wet": round(v_up, 2), "turns dry": round(v_down, 2)},
            "soil_threshold_kohm": {"wet below": round(wet_ohms / 1e3, 2),
                                    "dry above": round(dry_ohms / 1e3, 2)},
            "relay_base_current_mA_when_output_low": {
                "LM358 (about 0 V)": round(relay_base_current(0.0) * 1e3, 2),
                "741 on 5 V (1.5 V)": round(relay_base_current(1.5) * 1e3, 2),
                "741 on 5 V (2.0 V)": round(relay_base_current(2.0) * 1e3, 2)},
            "pump_starts_24h": {"with hysteresis": with_h["starts"],
                                "without hysteresis": without_h["starts"]},
        },
    }
    (ROOT / "results.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    plot(irr, with_h, without_h)


def plot(irr, with_h, without_h):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, grid = "#1f2328", "#59636e", "#d8dee4"
    blue, orange = "#2a6fdb", "#e0782f"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink,
                         "xtick.color": muted, "ytick.color": muted})
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1, 1.6]})

    # left: comparator output vs soil resistance, sweeping up then down
    import numpy as np
    r = np.linspace(4e3, 16e3, 400)
    out, up, down = True, [], []
    for x in r:                       # soil drying: resistance rising
        out = irr.step(x, out); up.append(irr.pump_on(out))
    for x in r[::-1]:                 # watering: resistance falling
        out = irr.step(x, out); down.append(irr.pump_on(out))
    a.plot(r / 1e3, up, color=orange, lw=2, label="soil drying")
    a.plot(r[::-1] / 1e3, np.array(down) - 0.03, color=blue, lw=2, label="watering")
    wet, dry = irr.thresholds_ohms()
    for x in (wet, dry):
        a.axvline(x / 1e3, color=grid, lw=1, zorder=0)
    a.text(dry / 1e3 + 0.2, 0.5, f"starts at\n{dry/1e3:.1f} kΩ", color=orange, va="center")
    a.text(wet / 1e3 - 0.2, 0.5, f"stops at\n{wet/1e3:.1f} kΩ", color=blue, va="center", ha="right")
    a.set_yticks([0, 1], ["off", "on"])
    a.set_xlabel("soil resistance between the probes (kΩ)")
    a.set_ylabel("irrigation pump")
    a.set_title("Comparator with hysteresis", loc="left", color=ink)
    a.legend(frameon=False, loc="lower right")
    a.spines[["top", "right"]].set_visible(False)

    # right: one hour around the first watering, pump state with and without hysteresis
    t1, _, p1 = map(np.array, zip(*with_h["trace"]))
    t2, _, p2 = map(np.array, zip(*without_h["trace"]))
    t0 = t1[np.argmax(p1)] - 0.25                      # 15 min before the first start
    w1, w2 = (t1 >= t0) & (t1 <= t0 + 1), (t2 >= t0) & (t2 <= t0 + 1)
    b.step((t1[w1] - t0) * 60, 1.3 + p1[w1] * 0.8, where="post", color=blue, lw=1.5)
    b.step((t2[w2] - t0) * 60, p2[w2] * 0.8, where="post", color=orange, lw=1)
    n2 = int(np.sum(np.diff(p2[w2].astype(int)) == 1))
    b.set_yticks([0.4, 1.7], [f"without\n({n2} starts)", "with hysteresis\n(1 start)"])
    b.set_xlabel("minutes")
    b.set_xlim(0, 60)
    b.set_title("Pump over one hour of the same noisy probe readings", loc="left", color=ink)
    b.spines[["top", "right", "left"]].set_visible(False)
    b.tick_params(axis="y", length=0)

    fig.tight_layout()
    fig.savefig(ROOT / "media" / "irrigation_hysteresis.png", dpi=150)


if __name__ == "__main__":
    main()
