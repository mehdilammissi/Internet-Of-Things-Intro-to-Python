# Project 1: Smart Night Light (ESP32) — 420-302-VA LIA

## Overview
An automated smart night light using an **ESP32 DevKit** connected via USB to a **Raspberry Pi**. The ESP32 reads ambient light via an LDR voltage divider and controls an LED via PWM. The Pi runs the decision logic with a hysteresis deadband (`threshold ± margin`) and serves a live web dashboard.

## Hardware Wiring (ESP32 DevKit)
* **LDR Sensor:** `3V3` -> `LDR` -> `GPIO34` -> `10 kΩ resistor` -> `GND`
* **LED Actuator:** `GPIO25` -> `330 Ω resistor` -> `LED (long leg)` -> `GND`
* **Optional Button:** `GPIO26` -> `Push button` -> `GND`

## Setup & Run Instructions
1. Flash `firmware/esp32_main.py` onto the ESP32 as `main.py` using Thonny or `mpremote`:
   ```bash
   mpremote connect /dev/ttyUSB0 cp firmware/esp32_main.py :main.py
   mpremote connect /dev/ttyUSB0 reset
   ```
2. Create and activate the Python virtual environment on the Raspberry Pi:
   ```bash
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   pip install "flask>=3" "paho-mqtt>=2" pyserial
   ```
3. Run the system in three terminals:
   * **Terminal A:** `python app.py`
   * **Terminal B:** `python project.py`
   * **Terminal C:** `python check.py | tee docs/checkpoint.txt`

## Acceptance Tests
| Test | Action | Expected Result | Status |
| :--- | :--- | :--- | :--- |
| **T1** | Cover LDR sensor completely | `light` drops below `threshold - margin`, LED turns ON (`100%`) | Pending |
| **T2** | Shine phone flashlight on LDR | `light` rises above `threshold + margin`, LED turns OFF (`0%`) | Pending |
| **T3** | Hold light inside hysteresis band (`threshold ± margin`) | LED maintains its previous state without flickering | Pending |
| **T4** | Change `threshold` or `margin` on the web dashboard | New limits take effect immediately on next loop cycle | Pending |
