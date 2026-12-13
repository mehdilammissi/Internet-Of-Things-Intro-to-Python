"""app.py: Project dashboard server for Quick Guide projects.
Connects to local Mosquitto MQTT broker on bench/s01/# and serves live state
and control endpoints on port 5000.
"""

import json
import time
import paho.mqtt.client as mqtt
from flask import Flask, jsonify, render_template, request

STATION = "s01"
BASE = f"bench/{STATION}"

state = {
    "station": STATION,
    "title": "No project is running yet",
    "chart": "",
    "line": "",
    "controls": {},
    "buttons": [],
    "board": "unknown",
    "status": "offline",
    "values": {},
    "history": [],
    "updated": 0,
}

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)


def on_connect(client, userdata, flags, reason_code, properties):
    client.subscribe(f"{BASE}/#")


def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode("utf-8", errors="ignore")
    suffix = topic[len(BASE) + 1:]

    if suffix == "ui":
        try:
            ui = json.loads(payload)
            state["title"] = ui.get("title", state["title"])
            state["chart"] = ui.get("chart", "")
            state["line"] = ui.get("line", "")
            state["controls"] = ui.get("controls", {})
            state["buttons"] = ui.get("buttons", [])
        except Exception:
            pass
    elif suffix == "board":
        state["board"] = payload
    elif suffix == "status":
        state["status"] = payload
    elif suffix != "cmd":
        try:
            val = float(payload)
            if val.is_integer():
                val = int(val)
        except ValueError:
            val = payload
        state["values"][suffix] = val
        state["updated"] = time.time()
        if suffix == state["chart"] and isinstance(val, (int, float)):
            state["history"].append({"t": round(state["updated"], 1), "v": val})
            if len(state["history"]) > 120:
                state["history"].pop(0)


mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.connect("localhost", 1883, 60)
mqtt_client.loop_start()

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    return jsonify(state)


@app.route("/api/set", methods=["POST"])
def api_set():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "")
    value = data.get("value", "")
    if name:
        if name in state["controls"]:
            try:
                state["controls"][name] = float(value)
            except ValueError:
                state["controls"][name] = value
        mqtt_client.publish(f"{BASE}/cmd", f"{name}:{value}")
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
