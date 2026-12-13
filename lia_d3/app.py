"""Flask dashboard server for IoT bench projects.

project.py writes state.json (values, controls). This server writes commands.json
(clicks and settings from the dashboard). Neither file is written by both programs,
so a command can no longer be wiped by the project's next save.
"""

import contextlib
import json
import os
import threading
import time

from flask import Flask, jsonify, render_template, request

from bench import COMMANDS_PATH, STATE_PATH, atomic_write_json

try:
    import fcntl
except ImportError:  # not Linux
    fcntl = None

app = Flask(__name__)

ONLINE_WINDOW = 3.0  # seconds: project.py counts as online if state.json is this fresh
_thread_lock = threading.Lock()


@contextlib.contextmanager
def commands_lock():
    """Serialise read-modify-write of commands.json across requests and processes."""
    with _thread_lock:
        if fcntl is None:
            yield
            return
        with open(COMMANDS_PATH + ".lock", "w") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lf, fcntl.LOCK_UN)


def read_commands():
    try:
        with open(COMMANDS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"last_seq": 0, "commands": []}


def load_state():
    offline = {
        "title": "Smart Night Light",
        "board": "OFFLINE",
        "online": False,
        "updated": "--:--:--",
        "controls": {},
        "buttons": [],
        "values": {},
    }
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return offline
    data["online"] = (time.time() - data.get("updated_ts", 0)) < ONLINE_WINDOW
    return data


@app.route("/")
def index():
    if os.path.exists(os.path.join(app.template_folder, "dashboard.html")):
        return render_template("dashboard.html")
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    return jsonify(load_state())


@app.route("/api/set", methods=["POST"])
def api_set():
    payload = request.get_json(force=True, silent=True) or {}
    name = payload.get("name")
    if not name:
        return jsonify({"ok": False, "error": "missing name"}), 400

    with commands_lock():
        data = read_commands()
        cmds = data.get("commands", [])
        seq = max([data.get("last_seq", 0)] + [c.get("seq", 0) for c in cmds]) + 1
        cmds.append({"seq": seq, "name": name, "value": payload.get("value")})
        atomic_write_json(COMMANDS_PATH, {"last_seq": seq, "commands": cmds[-50:]})

    online = load_state()["online"]
    if not online:
        app.logger.warning("command %s=%r queued, but project.py is not running "
                           "(state.json is stale)", name, payload.get("value"))
    return jsonify({"ok": True, "seq": seq, "project_online": online})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
