"""
TruthLens AI - Backend Validation Utilities
===========================================
Safe input validation and sanitization functions.
"""

from urllib.parse import urlparse


def validate_query(query: str) -> tuple[bool, str]:
    """
    Validates user query input.
    Returns (is_valid, error_message).
    """
    clean = (query or "").strip()
    if not clean:
        return False, "Please enter a research question or factual statement to verify."
    if len(clean) < 10:
        return False, "The query is too short. Please provide at least 10 characters for substantive research."
    if len(clean.split()) < 3:
        return False, "Please enter at least 3 words to allow meaningful claim extraction."
    return True, ""


def validate_url(url: str) -> tuple[bool, str]:
    """
    Validates webpage URL format.
    Returns (is_valid, error_message).
    """
    clean = (url or "").strip()
    if not clean:
        return False, "Please enter a valid webpage URL."
    if not clean.startswith("http://") and not clean.startswith("https://"):
        return False, "URL must begin with http:// or https://"
    try:
        parsed = urlparse(clean)
        if not parsed.netloc:
            return False, "Invalid URL hostname."
        return True, ""
    except Exception:
        return False, "Malformed URL format."
