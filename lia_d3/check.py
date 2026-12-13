"""Seven-point verification check for project submission."""

import json
import os
import platform
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(ROOT, "state.json")


def main():
    checks = []

    # 1. project.py exists
    checks.append(("project.py exists", os.path.isfile(os.path.join(ROOT, "project.py"))))

    # 2. bench.py exists
    checks.append(("bench.py exists", os.path.isfile(os.path.join(ROOT, "bench.py"))))

    # 3. app.py exists
    checks.append(("app.py exists", os.path.isfile(os.path.join(ROOT, "app.py"))))

    # 4. dashboard template exists
    has_tmpl = os.path.isfile(os.path.join(ROOT, "templates", "dashboard.html")) or os.path.isfile(
        os.path.join(ROOT, "templates", "index.html")
    )
    checks.append(("dashboard template exists", has_tmpl))

    # 5. README.md exists
    checks.append(("README.md exists", os.path.isfile(os.path.join(ROOT, "README.md"))))

    # 6. docs/photo.jpg exists
    checks.append(("docs/photo.jpg exists", os.path.isfile(os.path.join(ROOT, "docs", "photo.jpg"))))

    # 7. live state.json updated recently
    live_ok = False
    title = "Smart Night Light"
    board_info = "unknown"
    if os.path.isfile(STATE_PATH):
        age = time.time() - os.path.getmtime(STATE_PATH)
        live_ok = age < 15.0
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                st = json.load(f)
            title = st.get("title", title)
            board_info = st.get("board", board_info)
        except Exception:
            pass
    checks.append(("live state active", live_ok))

    passed = sum(1 for _, ok in checks if ok)
    for label, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")

    host = socket.gethostname()
    date_str = time.strftime("%Y-%m-%d")
    print(f'RESULT {passed}/7  project "{title}"  board: {board_info}  host {host}  {date_str}')
    sys.exit(0 if passed == 7 else 1)


if __name__ == "__main__":
    main()
