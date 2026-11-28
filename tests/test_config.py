"""
TruthLens AI - Tests for Configuration & Secret Protection
==========================================================
"""

import os
import pytest
from unittest.mock import patch
from config import Settings, _get_secret, settings


def test_get_secret_env_fallback():
    with patch.dict(os.environ, {"TEST_KEY_TRUTHLENS": "test_value_123"}):
        val = _get_secret("TEST_KEY_TRUTHLENS", default="default_fallback")
        assert val == "test_value_123"


def test_get_secret_default():
    val = _get_secret("NON_EXISTENT_KEY_XYZ_123", default="default_val")
    assert val == "default_val"


def test_settings_connection_checks():
    s = Settings()
    
    # Test valid key format
    assert s.is_gemini_configured("AIzaSyB_MockValidKey12345") is True
    assert s.is_tavily_configured("tvly-mock-valid-key-12345") is True
    
    # Test placeholder or empty keys
    assert s.is_gemini_configured("") is False
    assert s.is_gemini_configured("your_gemini_api_key_here") is False
    assert s.is_gemini_configured("short") is False
    
    assert s.is_tavily_configured("") is False
    assert s.is_tavily_configured("your_tavily_api_key_here") is False
    assert s.is_tavily_configured("tiny") is False


def test_settings_repr_never_leaks_secrets():
    s = Settings()
    repr_str = repr(s)
    str_str = str(s)
    
    assert repr_str == str_str
    assert "Settings" in repr_str
    # Must not contain actual raw key patterns
    assert "AIza" not in repr_str
    assert "tvly-" not in repr_str
    assert "gemini_status=" in repr_str
    assert "tavily_status=" in repr_str


def test_settings_predefined_verdicts():
    assert "VERIFIED TRUE" in Settings.VERDICTS
    assert "MOSTLY TRUE" in Settings.VERDICTS
    assert "MIXED / HALF TRUE" in Settings.VERDICTS
    assert "MOSTLY FALSE" in Settings.VERDICTS
    assert "DEBUNKED / FALSE" in Settings.VERDICTS
    assert "UNVERIFIED / INSUFFICIENT EVIDENCE" in Settings.VERDICTS
