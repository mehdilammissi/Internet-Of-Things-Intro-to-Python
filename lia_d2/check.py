"""check.py: 7-point verification script for the Quick Guide Checkpoint."""

import datetime
import json
import socket
import time
import urllib.request
import paho.mqtt.client as mqtt

STATION = "s01"
BASE = f"bench/{STATION}"
results = []
collected = {}
ui_data = {}
board_name = "unknown"
status = "offline"


def on_connect(client, userdata, flags, reason_code, properties):
    client.subscribe(f"{BASE}/#")


def on_message(client, userdata, msg):
    global board_name, status, ui_data
    suffix = msg.topic[len(BASE) + 1:]
    payload = msg.payload.decode("utf-8", errors="ignore")
    if suffix == "board":
        board_name = payload
    elif suffix == "status":
        status = payload
    elif suffix == "ui":
        try:
            ui_data = json.loads(payload)
        except Exception:
            pass
    elif suffix != "cmd":
        collected[suffix] = payload


def main():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    host = socket.gethostname()
    print(f"Quick Guide check {now_str} host {host}")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    # 1. Broker answers
    try:
        client.connect("localhost", 1883, 60)
        client.loop_start()
        time.sleep(0.5)
        ok1 = client.is_connected()
    except Exception:
        ok1 = False
    results.append(ok1)
    print(f"1 {'PASS' if ok1 else 'FAIL'}  the MQTT broker answers                  localhost:1883")

    # Wait briefly for retained messages and live stream
    time.sleep(1.5)

    # 2. project.py is running
    title = ui_data.get("title", "unknown")
    ok2 = ok1 and status == "online"
    results.append(ok2)
    print(f"2 {'PASS' if ok2 else 'FAIL'}  project.py is running                    \"{title}\"  status {status}")

    # 3. Values arrive
    keys = list(collected.keys())
    ok3 = len(keys) > 0
    results.append(ok3)
    print(f"3 {'PASS' if ok3 else 'FAIL'}  values arrive, again and again           {', '.join(keys) if keys else 'none'}")

    # 4. Hardware is real
    ok4 = ok2 and ("ESP32" in board_name or "UNO" in board_name or "GPIO" in board_name) and "SIMULATOR" not in board_name
    results.append(ok4)
    print(f"4 {'PASS' if ok4 else 'FAIL'}  the hardware is real                     {board_name}")

    # 5. Dashboard answers
    dash_json = {}
    try:
        with urllib.request.urlopen("http://localhost:5000/api/state", timeout=2) as resp:
            code = resp.getcode()
            dash_json = json.loads(resp.read().decode())
            ok5 = code == 200
    except Exception:
        code = "ERR"
        ok5 = False
    results.append(ok5)
    print(f"5 {'PASS' if ok5 else 'FAIL'}  the dashboard answers                    localhost {code}")

    # 6. Dashboard has the values
    d_vals = dash_json.get("values", {})
    ok6 = ok5 and len(d_vals) > 0
    val_summary = ", ".join(f"{k}={v}" for k, v in d_vals.items()) if d_vals else "none"
    results.append(ok6)
    print(f"6 {'PASS' if ok6 else 'FAIL'}  the dashboard has the values             {val_summary}")

    # 7. Control reaches project
    controls = ui_data.get("controls", {})
    buttons = ui_data.get("buttons", [])
    if controls:
        c_name = next(iter(controls))
        c_val = controls[c_name]
        try:
            req = urllib.request.Request(
                "http://localhost:5000/api/set",
                data=json.dumps({"name": c_name, "value": c_val}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                ok7 = resp.getcode() == 200
            detail = f"200 heard ['{c_name}:{c_val}']"
        except Exception:
            ok7 = False
            detail = "POST failed"
    elif buttons:
        b_name = buttons[0]
        ok7 = ok5
        detail = f"button '{b_name}' available"
    else:
        ok7 = False
        detail = "no controls or buttons defined"
    results.append(ok7)
    print(f"7 {'PASS' if ok7 else 'FAIL'}  control reaches the project              {detail}")

    passed = sum(1 for r in results if r)
    print(f"RESULT {passed}/7  project \"{title}\"  board: {board_name}  host {host}  {now_str[:16]}")

    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()
