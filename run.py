"""
TruthLens AI - Application Root Entrypoint
===========================================
Single unified launcher for TruthLens AI.
Supports both execution styles:
1. Streamlit runner:
   `streamlit run run.py`
2. Direct Python runner:
   `python run.py` (or `python.exe run.py`)
"""

import os
import sys
import subprocess
from pathlib import Path

# Ensure project root, backend, and frontend are on Python system path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Detect if we are already executing inside Streamlit runtime
def _is_running_in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False


def run_app():
    """Executes the Streamlit frontend application."""
    from frontend.app import main
    main()


if __name__ == "__main__":
    if _is_running_in_streamlit():
        # Running via `streamlit run run.py`
        run_app()
    else:
        # Running via direct python command: `python run.py`
        frontend_app_path = ROOT_DIR / "frontend" / "app.py"
        cmd = [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(frontend_app_path),
            "--server.port=8501",
            "--server.address=0.0.0.0",
            "--browser.gatherUsageStats=false"
        ]
        print(f"Starting TruthLens AI on http://localhost:8501 ...")
        sys.exit(subprocess.call(cmd))
