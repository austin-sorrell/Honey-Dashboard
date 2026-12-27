"""Run inside the prepared venv. The wizard owns this helper's stdin pipe."""

from pathlib import Path
import sys
import threading
import pystray
from PIL import Image


def action(name):
    def send(icon, item):
        print(name, flush=True)

    return send


def ready(icon):
    icon.visible = True
    print("ready", flush=True)

    def listen():
        try:
            for line in sys.stdin:
                icon.title = line.strip()[:62]
        finally:
            icon.stop()

    threading.Thread(target=listen, daemon=True).start()


if __name__ == "__main__":
    logo = Path(__file__).resolve().parents[1] / "frontend/public/dashboard.png"
    item = pystray.MenuItem
    menu = pystray.Menu(
        item("Open Dashboard", action("open"), default=True),
        item("Show status", action("show")),
        item("Change account or EXE…", action("account")),
        item("Auto Update", action("auto-update")),
        item("Install update ZIP…", action("update")),
        item("View log", action("log")),
        pystray.Menu.SEPARATOR,
        item("Exit Dashboard", action("quit")),
    )
    pystray.Icon("Dashboard", Image.open(logo), "Dashboard", menu).run(ready)
