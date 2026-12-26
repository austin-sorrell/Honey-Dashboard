"""Use the active release's launcher while keeping the data root stable."""

import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.environ["DASHBOARD_INSTALL_ROOT"] = str(root)
from start_session import active_release

app = active_release()
if not (app / "backend/services.py").exists():
    app = root
sys.path.insert(0, str(app / "backend"))
# Reload release-specific modules with the original installation root.
for module in ("start_session", "session_updates"):
    sys.modules.pop(module, None)
runpy.run_path(str(app / "backend/wizard.pyw"), run_name="__main__")
