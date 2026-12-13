"""project.py: Project 1 — Smart Night Light (with Hysteresis Deadband).
Reads light percentage from the ESP32 via Board, decides LED state using
threshold +/- margin hysteresis so it never flickers at dusk, and publishes
live telemetry to the dashboard via Link.
"""

import time
from bench import Board, Link

board = Board()
link = Link(
    title="Smart night light",
    chart="light",
    line="threshold",
    controls={"threshold": 40, "margin": 5},
    buttons=["test_led"],
    board=board,
)

lamp_on = False

try:
    while True:
        light = board.light()
        threshold = link.get("threshold")
        margin = link.get("margin")

        # Hysteresis deadband: turns ON below (threshold - margin), OFF above (threshold + margin)
        if not lamp_on and light < (threshold - margin):
            lamp_on = True
        elif lamp_on and light > (threshold + margin):
            lamp_on = False

        # Manual test button override on dashboard
        if link.clicked("test_led"):
            lamp_on = not lamp_on

        board.led(100 if lamp_on else 0)

        link.send("light", light)
        link.send("threshold", threshold)
        link.send("margin", margin)
        link.send("lamp", "ON" if lamp_on else "OFF")

        time.sleep(0.25)
except KeyboardInterrupt:
    pass
finally:
    board.close()
    link.close()
