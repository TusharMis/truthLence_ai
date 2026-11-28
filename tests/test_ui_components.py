"""
TruthLens AI - Tests for UI Components & Theme Engine
=====================================================
"""

import pytest
from unittest.mock import patch, MagicMock
from ui.styles import get_theme_css, DARK_THEME_CSS, LIGHT_THEME_CSS
from ui.components import safe_html
from app import validate_input


def test_theme_css_generation():
    dark_css = get_theme_css("dark")
    light_css = get_theme_css("light")

    assert "#0B0B0C" in dark_css  # Enterprise dark canvas
    assert "#18181B" in dark_css  # Enterprise card surface
    assert DARK_THEME_CSS is not None
    assert LIGHT_THEME_CSS is not None


def test_safe_html_strips_indents():
    raw_html = """
        <div>
            <p>    Indented text that could trigger 4-space code block    </p>
        </div>
    """
    with patch("streamlit.markdown") as mock_markdown:
        safe_html(raw_html)
        mock_markdown.assert_called_once()
        args, kwargs = mock_markdown.call_args
        rendered_str = args[0]
        # Lines should not start with 4 spaces
        for line in rendered_str.splitlines():
            assert not line.startswith("    ")
        assert kwargs.get("unsafe_allow_html") is True


def test_validate_input():
    # Empty query
    is_valid, msg = validate_input("")
    assert is_valid is False
    assert "Please enter a research question" in msg

    # Too short (< 10 chars)
    is_valid, msg = validate_input("Short")
    assert is_valid is False
    assert "too short" in msg

    # Too few words (< 3 words)
    is_valid, msg = validate_input("OneTwoThreeFourFive")
    assert is_valid is False
    assert "at least 3 words" in msg

    # Valid query
    is_valid, msg = validate_input("Eating carrots improves night vision.")
    assert is_valid is True
    assert msg == ""
