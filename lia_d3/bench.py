"""Board and Link helpers for IoT bench projects (serial board / simulator).

Changes from the first version:
- Board.read_light() returns None when the board gives no clean number. It no longer
  invents a value of 50.0.
- Serial replies are parsed tolerantly: stale bytes are dropped before each request and
  non-numeric lines (boot banner, echo, tracebacks) are skipped.
- The port is opened exclusively, so a second program cannot steal replies.
- project.py writes state.json, app.py writes commands.json. Nobody overwrites the
  other's data any more, so dashboard commands cannot be wiped.
- Only one project.py can run at a time.
- `python bench.py probe` shows exactly what the board answers.
"""

import glob
import json
import os
import random
import sys
import tempfile
import threading
import time

try:
    import serial
except ImportError:
    serial = None

try:
    import fcntl
except ImportError:  # not Linux
    fcntl = None

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "state.json")        # written by project.py only
COMMANDS_PATH = os.path.join(HERE, "commands.json")  # written by app.py only


def atomic_write_json(path, payload):
    """Write a JSON file so readers never see half a file and writers never share a temp file."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class Board:
    def __init__(self, sim=False, port=None, baud=115200):
        self.sim = sim
        self.port = port or os.environ.get("BENCH_PORT")
        self.baud = baud
        self._sim_light = 55.0
        self._lamp_duty = 0
        self._ser = None
        self.last_good = None   # last valid light reading
        self.misses = 0         # failed reads in a row
        self._last_warn = 0.0

        if not self.sim:
            self._connect_serial()

    # ---------- serial plumbing ----------
    def _warn(self, msg):
        now = time.monotonic()
        if now - self._last_warn > 5.0:
            self._last_warn = now
            print(f"[bench] {msg}", flush=True)

    def _connect_serial(self):
        if serial is None:
            raise RuntimeError("pyserial not installed; run with --sim or: pip install pyserial")
        target = self.port
        if not target:
            candidates = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
            if not candidates:
                raise RuntimeError(
                    "No serial board found (/dev/ttyACM* or /dev/ttyUSB*). "
                    "Is it plugged in? Use --sim to test without it."
                )
            target = candidates[0]
            if len(candidates) > 1:
                print(f"[bench] several serial ports {candidates}; using {target}. "
                      f"Set BENCH_PORT=/dev/... to pick another.")
        try:
            self._ser = serial.Serial(target, self.baud, timeout=0.3, exclusive=True)
        except TypeError:  # very old pyserial without exclusive=
            self._ser = serial.Serial(target, self.baud, timeout=0.3)
        except serial.SerialException as e:
            raise RuntimeError(
                f"Cannot open {target}: {e}. Another program (a second project.py, "
                f"Thonny, mpremote, screen) is probably holding the port."
            ) from e
        self.port = target

        time.sleep(2.0)                 # many boards reset when the port opens
        self._ser.reset_input_buffer()  # drop boot banner and stray bytes

        for _ in range(5):              # handshake
            v = self.read_light()
            if v is not None:
                self.misses = 0
                print(f"[bench] board on {target} answers READ_LIGHT: {v}")
                return
        print(f"[bench] WARNING: nothing usable came back from {target}. The dashboard will show "
              f"NO DATA. Stop project.py and run: python bench.py probe")

    def board_label(self):
        if self.sim:
            return "SIMULATOR"
        return f"SERIAL BOARD ({self.port})"

    # ---------- sensor and lamp ----------
    def read_light(self):
        """Light level 0..100, or None when the board did not give a clean number."""
        if self.sim:
            delta = random.uniform(-2.0, 2.0)
            self._sim_light = max(0.0, min(100.0, self._sim_light + delta))
            return round(self._sim_light, 1)

        try:
            self._ser.reset_input_buffer()          # forget replies that arrived late
            self._ser.write(b"READ_LIGHT\n")
            deadline = time.monotonic() + 0.6
            while time.monotonic() < deadline:
                raw = self._ser.readline()
                if not raw:
                    continue                        # timed out, keep waiting until the deadline
                text = raw.decode("utf-8", errors="ignore").strip()
                try:
                    value = float(text)
                except ValueError:
                    continue                        # banner, echo, traceback: skip it
                if 0.0 <= value <= 100.0:
                    self.last_good = value
                    self.misses = 0
                    return value
        except (OSError, AttributeError) as e:      # unplugged, closed
            self._warn(f"serial error: {e}")

        self.misses += 1
        self._warn(f"no valid READ_LIGHT reply ({self.misses} in a row). "
                   f"Check the wiring and firmware, or run: python bench.py probe")
        return None

    def set_lamp(self, duty):
        duty = max(0, min(100, int(round(duty))))
        self._lamp_duty = duty
        if self.sim:
            # Simulated feedback: a brighter lamp nudges the ambient sensor up
            self._sim_light = max(0.0, min(100.0, self._sim_light + (duty - 50) * 0.015))
            return
        try:
            self._ser.write(f"SET_LAMP {duty}\n".encode("utf-8"))
        except (OSError, AttributeError) as e:
            self._warn(f"serial error on SET_LAMP: {e}")


class Link:
    def __init__(self, title="IoT Project", board=None, state_path=None, commands_path=None):
        self.title = title
        self.board = board
        self.state_path = state_path or STATE_PATH
        self.commands_path = commands_path or COMMANDS_PATH
        self._lock = threading.Lock()
        self._controls = {}
        self._buttons = []
        self._clicked = set()
        self._values = {}
        self._claim_state_file()
        # Ignore dashboard clicks queued before this program started
        self._last_cmd_seq = self._read_commands().get("last_seq", 0)
        self._write_state()

    def _claim_state_file(self):
        """Only one project.py may own state.json."""
        self._lockfile = None
        if fcntl is None:
            return
        self._lockfile = open(self.state_path + ".lock", "w")
        try:
            fcntl.flock(self._lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError(
                "another project.py is already running and owns state.json. "
                "Stop it first (pkill -f project.py), then start this one."
            ) from None
        self._lockfile.write(str(os.getpid()))
        self._lockfile.flush()

    def _read_commands(self):
        try:
            with open(self.commands_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
        return {"last_seq": 0, "commands": []}

    def _write_state(self):
        payload = {
            "title": self.title,
            "board": self.board.board_label() if self.board else "UNKNOWN",
            "online": True,
            "updated": time.strftime("%H:%M:%S"),
            "updated_ts": time.time(),
            "controls": self._controls,
            "buttons": self._buttons,
            "values": self._values,
            "cmd_seq": self._last_cmd_seq,
            "pid": os.getpid(),
        }
        atomic_write_json(self.state_path, payload)

    def poll(self, controls=None, buttons=None):
        """Apply dashboard commands, then publish the current values. Call once per loop."""
        with self._lock:
            if controls is not None:
                for k, v in controls.items():
                    self._controls.setdefault(k, v)
            if buttons is not None:
                self._buttons = list(buttons)

            data = self._read_commands()
            if data.get("last_seq", 0) < self._last_cmd_seq:
                self._last_cmd_seq = data.get("last_seq", 0)   # queue was reset
            for cmd in sorted(data.get("commands", []), key=lambda c: c.get("seq", 0)):
                seq = cmd.get("seq", 0)
                if seq <= self._last_cmd_seq:
                    continue
                self._last_cmd_seq = seq
                name = cmd.get("name")
                val = cmd.get("value")
                if name in self._controls:
                    self._controls[name] = val
                elif name in self._buttons:
                    self._clicked.add(name)
            self._write_state()

    def get(self, name, default=None):
        with self._lock:
            return self._controls.get(name, default)

    def clicked(self, name):
        with self._lock:
            if name in self._clicked:
                self._clicked.remove(name)
                return True
            return False

    def send(self, name, value):
        """Store a value; it reaches the dashboard at the next poll()."""
        with self._lock:
            self._values[name] = value


# ---------------------------------------------------------------------------
# python bench.py probe [port]   shows exactly what the board says
# ---------------------------------------------------------------------------
def probe(port=None):
    if serial is None:
        sys.exit("pyserial not installed: pip install pyserial")
    ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    print("serial ports found:", ports or "none")
    port = port or os.environ.get("BENCH_PORT") or (ports[0] if ports else None)
    if not port:
        sys.exit("nothing to probe: plug the board in")
    print(f"opening {port} at 115200 (stop project.py first)...")
    try:
        ser = serial.Serial(port, 115200, timeout=0.5, exclusive=True)
    except (serial.SerialException, TypeError) as e:
        sys.exit(f"cannot open {port}: {e}")
    time.sleep(2.5)
    boot = ser.read(ser.in_waiting or 1)
    print("bytes waiting after reset:", repr(boot) if boot else "none")
    for i in range(1, 6):
        ser.reset_input_buffer()
        ser.write(b"READ_LIGHT\n")
        time.sleep(0.6)
        reply = ser.read(ser.in_waiting or 1)
        print(f"READ_LIGHT {i}: {reply!r}" if reply else f"READ_LIGHT {i}: no reply")
    for duty in (100, 0):
        ser.write(f"SET_LAMP {duty}\n".encode())
        print(f"sent SET_LAMP {duty}: the LED should {'light' if duty else 'go dark'}")
        time.sleep(1.5)
    ser.close()
    print("\nGood: replies like b'38.2\\r\\n'. Empty or text replies mean wrong firmware, "
          "wrong port, wiring, or the board is stuck in its REPL.")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "probe":
        probe(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        print("usage: python bench.py probe [port]")
