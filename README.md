# AquaSmart: Water Level Indicator, Tank Pump and Soil-Moisture Irrigation

A small water-management model built from basic analog parts, with no microcontroller:
- four LEDs show how full a tank is
- a pump refills the tank and stops when it is full
- a second pump waters a plant pot until the soil is wet

Three hand-etched PCBs, one 5 V and one 12 V supply.

**Built:** May 2024 · Circuit Analysis I Lab course project

<p align="center">
  <img src="media/model.jpg" width="80%" alt="The model: control panel on the left, source jar and tank jar with tubing, plant pot with soil probe">
</p>

**Demo video:** the model running, with the level LEDs, both pumps and the soil sensor.



https://github.com/user-attachments/assets/2c846c29-1314-4d34-a231-0909cf473d94



| | |
| --- | --- |
| <img src="media/control_panel.jpg" alt="Control panel: water level LEDs 25 to 100 %, source pump and water pump LEDs, soil wet and dry LEDs"> | <img src="media/pcb_etched.jpg" alt="One of the hand-etched PCBs"> |
| Control panel: water level 25–100 %, the two pumps, soil wet / dry | One of the hand-etched PCBs |

## How it works

Water conducts a little. A probe (a bare wire) in the tank connects to a common probe at the bottom through the water, and that small current switches a transistor.

| Circuit | Input | Output |
| --- | --- | --- |
| Level indicator | 4 probes at 25, 50, 75 and 100 % of the tank height | 4 LEDs (blue, green, yellow, red) |
| Tank pump | 1 probe at the full level | relay K1: pump runs until the water reaches the probe |
| Irrigation | 2 probes in the soil | comparator, relay K2: pump runs while the soil is dry |

Both pumps are wired to the relay's normally closed (NC) contact. The pump runs while the relay is released and stops when the sensor energises the relay.

**Level indicator.** Each probe drives the base of a 2N3904. When the water reaches a probe, the transistor turns on and lights its LED from 5 V through 220 Ω.

<p align="center"><img src="media/sch_level.png" width="100%" alt="Level indicator schematic"></p>

**Tank pump.** The full-level probe drives a transistor that switches the 12 V relay coil, with a 1N4007 across the coil to absorb the voltage spike when it turns off. Below the probe, nothing conducts, the relay is released and the pump runs. When the water reaches the probe, the relay pulls in and the pump stops.

<p align="center"><img src="media/sch_source_pump.png" width="85%" alt="Tank pump schematic"></p>

**Irrigation.**
- The soil between two probes and a 10 kΩ resistor form a voltage divider: wet soil has low resistance and gives a high voltage.
- A comparator checks that voltage against a threshold set by a potentiometer. A high output means wet: the green LED lights and the relay pulls in, so the pump stops.
- A low output means dry: the relay is released, so the pump and the red DRY LED (wired across the pump) are on.

<p align="center"><img src="media/sch_irrigation.png" width="100%" alt="Irrigation schematic"></p>

## Fixes made to the build's circuits

The schematics above are the build's circuits with these corrections (orange in the drawings):

| Problem in the build | Fix | Why |
| --- | --- | --- |
| Probes wired straight to the transistor bases | 1 kΩ in series with each base | If a probe touches the common probe, the base current is no longer unlimited: it is capped at 4.25 mA. |
| A dry probe leaves the base floating | 100 kΩ from base to ground | Stray pickup or leakage can no longer light an LED dimly or half-energise a relay. |
| 741 op-amp on a single 5 V supply | LM358 | The 741 needs about 2 V of headroom on each side. On 0–5 V its output stays 1.5–2 V above ground when "low", which still pushes 0.7–1.2 mA into the relay transistor and can hold the relay in. The LM358 works down to 0 V. |
| Soil input floats when the soil is dry | 10 kΩ from the sensor node to ground | The comparator now sees a defined voltage, not an open wire. |
| No hysteresis: the pump starts and stops repeatedly near the threshold | 100 kΩ from the output back to IN+ | The pump starts at 10.8 kΩ (dry) and stops only at 8.2 kΩ (wet). |
| Relay transistor base could drift on with a weak low output | 10 kΩ base pull-down | The transistor needs at least 0.83 V at the comparator output to turn on. |

## Results (calculated)

All numbers come from `python calc/run.py` (written to [`results.json`](results.json)); they are calculations from the component values, not measurements on the build.

| Check | Result |
| --- | --- |
| LED current per level (5 V, 220 Ω) | 8.6 mA blue, 12.7 mA green, 13.2 mA yellow and red: all under the usual 20 mA rating |
| Level probes still work through water up to | 29.5 kΩ (transistor gain 100 at 10 mA) |
| Relay coil current (12 V, typical 400 Ω coil) | 29.8 mA |
| Tank-pump probe still pulls the relay in through water up to | 10.3 kΩ (worst-case gain 30) |
| Irrigation thresholds | Pump starts when the soil reads over 10.8 kΩ, stops under 8.2 kΩ (sensor 2.40 V / 2.75 V, threshold pot at 2.5 V) |
| Relay transistor base current with the output low | 0 mA with the LM358; 0.68–1.18 mA with a 741 on 5 V (enough to hold the relay) |
| Pump starts over 24 h, same noisy probe readings | 7 with hysteresis, 187 without |

<p align="center"><img src="media/irrigation_hysteresis.png" width="100%" alt="Left: pump on/off against soil resistance with hysteresis. Right: one hour of pump activity, one clean start with hysteresis and repeated chattering without"></p>

The 24 h run is a simple model: the soil dries slowly, the pump waters it quickly, and the probe reading wobbles by ±300 Ω. Without hysteresis, every time the soil crosses the threshold the pump chatters on and off; with it, each watering is one clean start and stop.

## Repository layout

```
calc/aquasmart.py           circuit models: LED currents, probe limits, comparator thresholds, 24 h watering run
calc/run.py                 computes everything above, writes results.json and media/irrigation_hysteresis.png
schematics/draw.py          draws the three schematics (schemdraw)
tests/test_aquasmart.py     10 checks on the circuits
media/                      photos, demo video, schematics, figure
```

## Run it

Python 3.10+.

```
pip install -r requirements.txt
python calc/run.py          # results and figure
python schematics/draw.py   # schematics
pytest -q                   # 10 tests
```

GitHub Actions runs the tests on every push.

## Limitations and next steps

- The numbers are calculations with typical datasheet values, not measurements. Water and soil resistance depend on the probes, their spacing and the water, so the irrigation threshold pot is there to set the switching point on the real soil.
- The probes run on DC, which slowly corrodes them (electrolysis). Next: drive the probes with AC or pulse them only when reading.
- The tank pump uses a single probe, so it can also chatter when the surface ripples at the probe. Next: add a low-level probe and latch the relay so the pump restarts only when the level falls below it.

## Author

**Michel Salame** — [LinkedIn](https://www.linkedin.com/in/michel-salame)
