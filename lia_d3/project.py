"""Smart Night Light (Project 1 - Final)
Changes beyond starter/checkpoint:
- C1: Manual override / lock toggle button (`lock_lamp`) that latches lamp ON or OFF
      until toggled again, reporting status via `link.send("override", ...)`.
- C2: Adjustable night-dim brightness (`brightness` 0..100) in `controls`, paired
      with a dashboard rotary knob + numeric input and sent via `link.send("brightness", ...)`.
Also: when the board gives no valid reading, the light tile shows NO DATA and the lamp
keeps its last decision instead of acting on an invented number.
"""

import argparse
import time
from bench import Board, Link


def clamp(val, low, high):
    return max(low, min(high, val))


def run(sim=False):
    board = Board(sim=sim)
    link = Link(title="Smart Night Light", board=board)

    controls = {
        "threshold": 40,
        "margin": 5,
        "brightness": 100,
    }
    buttons = ["lock_lamp"]

    # Hysteresis state: True = lamp active in AUTO mode, False = off in AUTO mode
    auto_lamp_on = False

    # C1: Manual override state machine:
    # "AUTO" -> "LOCKED_ON" -> "LOCKED_OFF" -> "AUTO"
    override_mode = "AUTO"

    last_tick = 0.0
    try:
        while True:
            now = time.monotonic()
            if now - last_tick < 0.2:
                time.sleep(0.02)
                continue
            last_tick = now

            link.poll(controls=controls, buttons=buttons)

            threshold = clamp(float(link.get("threshold", controls["threshold"])), 0.0, 100.0)
            margin = clamp(float(link.get("margin", controls["margin"])), 0.0, 50.0)
            brightness = int(round(clamp(float(link.get("brightness", controls["brightness"])), 0.0, 100.0)))

            # C1: Toggle override mode when button is clicked
            if link.clicked("lock_lamp"):
                if override_mode == "AUTO":
                    override_mode = "LOCKED_ON"
                elif override_mode == "LOCKED_ON":
                    override_mode = "LOCKED_OFF"
                else:
                    override_mode = "AUTO"

            light = board.read_light()      # a number, or None when the board gave no valid reply
            sensor_ok = light is not None

            # Base light-sensor hysteresis logic (threshold +/- margin).
            # With no reading the previous decision is kept.
            if sensor_ok:
                light = float(light)
                if light < (threshold - margin):
                    auto_lamp_on = True
                elif light > (threshold + margin):
                    auto_lamp_on = False

            # Apply C1 override on top of AUTO hysteresis
            if override_mode == "LOCKED_ON":
                lamp_active = True
            elif override_mode == "LOCKED_OFF":
                lamp_active = False
            else:
                lamp_active = auto_lamp_on

            # C2: Apply brightness (0..100%) when lamp is active, 0 when off
            output_level = brightness if lamp_active else 0
            board.set_lamp(output_level)

            link.send("light", round(light, 1) if sensor_ok else "NO DATA")
            link.send("threshold", threshold)
            link.send("margin", margin)
            link.send("brightness", brightness)
            link.send("lamp", 1 if lamp_active else 0)
            link.send("output", output_level)
            link.send("override", override_mode)

    except KeyboardInterrupt:
        board.set_lamp(0)
        print("\nStopped Smart Night Light cleanly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Smart Night Light Final")
    parser.add_argument("--sim", action="store_true", help="Run in simulator mode")
    args = parser.parse_args()
    try:
        run(sim=args.sim)
    except RuntimeError as e:
        raise SystemExit(f"project.py: {e}")
