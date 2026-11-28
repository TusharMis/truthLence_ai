"""
TruthLens AI - Central Configuration Proxy
==========================================
Re-exports settings from `backend.config` for backward compatibility.
"""

from backend.config import Settings, settings, _get_secret

__all__ = ["Settings", "settings", "_get_secret"]
