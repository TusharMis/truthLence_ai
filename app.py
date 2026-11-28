"""
TruthLens AI - Root Application Proxy
=====================================
Backwards-compatible entrypoint forwarding to `frontend/app.py`.
Allows running both `streamlit run app.py` and `streamlit run run.py`.
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.app import main, validate_input, init_session_state

__all__ = ["main", "validate_input", "init_session_state"]

if __name__ == "__main__":
    main()
