"""bench.py: the two helpers every Quick Guide project uses.
    Board   talks to the UNO R4 WiFi or the ESP32 over the USB cable
            (or to a simulator when you have no board at hand)
    Link    talks to the dashboard through the MQTT broker on the Pi
This file is given to you. Read it, use it, do not rewrite it.
Test your board with it:    python bench.py          (real board)
                            python bench.py --sim    (simulator)
"""

import atexit
import glob
import json
import math
import os
import random
import sys
import threading
import time
import paho.mqtt.client as mqtt

STATION = os.environ.get("BENCH_STATION", "s01")


class Board:
    """The board on the USB cable. It sends readings ten times per second."""

    def __init__(self, port=None, sim=None, invert=False, couple=0.3):
        if sim is None:
            sim = "--sim" in sys.argv or os.environ.get("BENCH_SIM") == "1"
        self.sim = sim
        self.invert = invert            # True if your reading falls when light rises
        self.name = "SIMULATOR"
        self._raw = None                # last light reading, 0..1023
        self._held = False              # is the button down right now
        self._press = False             # was it pressed since you last asked
        self._led = -1
        self._ser = None
        self._lock = threading.Lock()
        self._couple = couple           # simulator only: how much the LED lights the sensor
        self._stop = False
        if sim:
            self._raw = 300
            threading.Thread(target=self._simulate, daemon=True).start()
        else:
            self._open(port)
        atexit.register(self.close)

    # ---- what your project calls ------------------------------------------

    def raw(self):
        """The light reading as the board sends it: 0 (dark) to 1023 (bright)."""
        return self._raw

    def light(self):
        """The light level in percent, 0.0 (dark) to 100.0 (bright)."""
        pct = self._raw / 1023 * 100
        return round(100 - pct if self.invert else pct, 1)

    def button(self):
        """True while the board's button is held down."""
        return self._held

    def pressed(self):
        """True once for each new press of the board's button."""
        was, self._press = self._press, False
        return was

    def led(self, percent):
        """Set the board's LED brightness: 0 (off) to 100 (full)."""
        percent = max(0, min(100, float(percent)))
        if percent != self._led:
            self._led = percent
            self._write(f"led {round(percent * 2.55)}")

    def matrix(self, percent):
        """UNO R4 WiFi only: show a bar on the LED matrix, 0 to 100. -1 clears it."""
        self._write(f"matrix {round(max(-1, min(100, percent)))}")

    def close(self):
        if self._stop:
            return
        self._write("led 0")
        self._write("matrix -1")
        self._stop = True
        time.sleep(0.15)
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass

    # ---- the machinery ------------------------------------------------------

    def _open(self, port):
        import serial                    # pyserial
        port = port or os.environ.get("BENCH_PORT")
        if not port:
            found = sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyUSB*"))
            if not found:
                sys.exit("No board found on USB. Plug it in (data cable), "
                         "or add --sim to run without a board.")
            port = found[0]
        try:
            self._ser = serial.Serial(port, 115200, timeout=1)
        except Exception as e:
            sys.exit(f"Cannot open {port}: {e}\n"
                     "Is Thonny or another script still using the board? Close it and try again.")
        self.name = f"board on {port}"
        threading.Thread(target=self._read, args=(port,), daemon=True).start()
        end = time.time() + 8
        while self._raw is None and time.time() < end:
            self._write("hello")
            time.sleep(0.5)
        if self._raw is None:
            sys.exit(f"{port} opened, but no readings arrived in 8 s.\n"
                     "The bench firmware is probably not on the board yet: see the Board page.")
        self._write("hello")
        time.sleep(0.3)

    def _read(self, port):
        names = {"bench-r4": "UNO R4 WiFi", "bench-esp32": "ESP32"}
        while not self._stop:
            try:
                line = self._ser.readline().decode("ascii", "ignore").strip()
            except Exception:
                if not self._stop:
                    print(f"\n*** the board on {port} stopped answering (unplugged?) ***", flush=True)
                return
            if line.startswith("L="):
                try:
                    left, right = line.split()
                    self._raw = int(left[2:])
                    held = right[2:] == "1"
                except ValueError:
                    continue
                if held and not self._held:
                    self._press = True
                self._held = held
            elif line.startswith("ID "):
                parts = line.split()
                self.name = f"{names.get(parts[1], parts[1])} on {port}"

    def _write(self, text):
        if self._ser and not self._stop:
            with self._lock:
                try:
                    self._ser.write((text + "\n").encode())
                except Exception:
                    pass

    def _simulate(self):
        t0 = time.time()
        while not self._stop:
            t = time.time() - t0
            room = 35 + 20 * math.sin(2 * math.pi * t / 60)
            pct = room + self._couple * max(self._led, 0) + random.uniform(-0.5, 0.5)
            self._raw = int(max(0, min(100, pct)) / 100 * 1023)
            time.sleep(0.1)


class Link:
    """The line to the dashboard. It also tells the dashboard what to show."""

    def __init__(self, title="My project", chart="", line="", controls=None,
                 buttons=None, board="unknown", station=STATION):
        self._base = f"bench/{station}"
        self._controls = dict(controls or {})
        self._buttons = list(buttons or [])
        self._clicks = set()
        self._ui = json.dumps({"title": title, "chart": chart, "line": line,
                               "controls": self._controls, "buttons": self._buttons})
        self._board = board.name if isinstance(board, Board) else str(board)
        self._closed = False
        self._mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._mqtt.will_set(f"{self._base}/status", "offline", retain=True)
        self._mqtt.on_connect = self._on_connect
        self._mqtt.on_message = self._on_message
        try:
            self._mqtt.connect("localhost", 1883)
        except OSError:
            sys.exit("No MQTT broker on this Pi. Run:  sudo systemctl start mosquitto")
        self._mqtt.loop_start()
        end = time.time() + 5
        while not self._mqtt.is_connected() and time.time() < end:
            time.sleep(0.1)
        atexit.register(self.close)

    # ---- what your project calls ------------------------------------------

    def send(self, name, value):
        """Show a value on the dashboard under this name."""
        if isinstance(value, float):
            value = round(value, 2)
        self._mqtt.publish(f"{self._base}/{name}", str(value))

    def get(self, name):
        """The current value of a control (the box on the dashboard)."""
        return self._controls[name]

    def clicked(self, name):
        """True once for each click on a dashboard button."""
        if name in self._clicks:
            self._clicks.discard(name)
            return True
        return False

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self._mqtt.publish(f"{self._base}/status", "offline", retain=True).wait_for_publish(2)
            self._mqtt.disconnect()
            self._mqtt.loop_stop()
        except Exception:
            pass

    # ---- the machinery ------------------------------------------------------

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        client.subscribe(f"{self._base}/cmd")
        client.publish(f"{self._base}/ui", self._ui, retain=True)
        client.publish(f"{self._base}/board", self._board, retain=True)
        client.publish(f"{self._base}/status", "online", retain=True)

    def _on_message(self, client, userdata, msg):
        name, _, value = msg.payload.decode().partition(":")
        if name in self._controls:
            if isinstance(self._controls[name], (int, float)):
                try:
                    self._controls[name] = float(value)
                except ValueError:
                    pass
            else:
                self._controls[name] = value
        elif name in self._buttons:
            self._clicks.add(name)


if __name__ == "__main__":
    board = Board()
    print(f"Found: {board.name}")
    print("Cover the sensor, then light it. The LED fades up and down. Ctrl+C stops.")
    try:
        for i in range(10_000):
            board.led(50 + 50 * math.sin(i / 5))
            board.matrix(board.light())
            print(f"light {board.light():5.1f} %   raw {board.raw():4d}   "
                  f"button {'DOWN' if board.button() else 'up'}", flush=True)
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nBOARD OK" if board.raw() is not None else "\nno readings")
