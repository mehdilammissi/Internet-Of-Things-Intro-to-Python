# SMART NIGHT LIGHT

Team: Mehdi Lammissi, Alexander Maclean
Course: 420-302-VA Internet of Things, Fall 2026
Based on Quick Guide recipe: PROJECT 1 — SMART NIGHT LIGHT
Board: ESP32

## What it does
Reads ambient light level from the sensor and uses threshold-with-margin hysteresis to turn the night light ON when dark and OFF when bright. 
Supports a manual lock toggle button (cycling AUTO, LOCKED_ON, and LOCKED_OFF) and an adjustable night-dim brightness level (0 to 100%) controlled via a dashboard rotary knob or numeric input. 
The dashboard displays live sensor/output tiles, override status, and a real-time light history chart.

## Wiring
LDR / Light sensor input: GPIO34 (or your wired ADC pin)
Night light LED / PWM output: GPIO25 (or your wired lamp pin)
A PHOTO: docs/photo.jpg

## How to run it
    cd ~/iot-labs/project
    source .venv/bin/activate
    python app.py          (terminal A)
    python project.py      (terminal B)
Then open http://THE-PI-ADDRESS:5000/

## What we changed
1. Manual override / lock toggle button (`lock_lamp` in `buttons` and `override` status tile in `project.py` + `templates/dashboard.html`): latches the lamp ON or OFF across cycles until toggled again, showing `AUTO`, `LOCKED_ON`, or `LOCKED_OFF` on the dashboard.
2. Adjustable night-dim brightness (`brightness` in `controls` and `output` tile in `project.py`, paired with a rotary knob and numeric input in `templates/dashboard.html`): scales lamp output from `0` to `100%` when active.

## Acceptance table
| ID | Test | Expected | Observed | OK |
|----|------|----------|----------|----|
| M1 | target 60, wait | light in 57..63, reach ok | light reached 59.4 in 9 s | yes |
| M2 | shade the sensor with paper | duty rises, light returns | lamp turned on at 31.0, back above 45 in 5 s | yes |
| M3 | target 100 in a dim room | duty 100, reach MAX | lamp stayed on at 100% brightness in dim room | yes |
| M4 | leave alone 10 s | duty does not change | lamp and light stayed steady for 10 s | yes |
| C1 | Click `lock_lamp` to cycle AUTO -> LOCKED_ON -> LOCKED_OFF -> AUTO | `override` tile updates and lamp latches ON/OFF until toggled again | | |
| C2 | Adjust brightness knob / input (e.g. 100 -> 25 -> 80) while lamp is ON | `brightness` and `output` tiles update and LED dims/brightens accordingly | | |

## Limits and what we learned
ONE HONEST LIMIT OF THE SYSTEM. ONE THING EACH MEMBER LEARNED.
Honest limit: When the lamp is placed close to the light sensor, the LED's own glow can raise the sensor reading enough to cause brief oscillation near the threshold if the margin is set too small.

What we learned: Alexander learned how adding a hysteresis margin prevents rapid LED flickering when ambient light hovers right around the threshold, while Mehdi learned how dashboard controls and buttons communicate asynchronously with project.py through Link polling.