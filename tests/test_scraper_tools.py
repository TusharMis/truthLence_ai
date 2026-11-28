"""
TruthLens AI - Tests for Web Scraper Tools
==========================================
"""

import pytest
from unittest.mock import MagicMock, patch
from tools.scraper_tools import WebScraper


def test_scraper_init():
    scraper = WebScraper(timeout=5, max_chars=1000)
    assert scraper.timeout == 5
    assert scraper.max_chars == 1000
    assert "TruthLensBot" in scraper.DEFAULT_USER_AGENT


def test_scraper_fetch_page_text_success():
    scraper = WebScraper(max_chars=2000)
    html_content = """
    <html>
        <head><title>Test Article</title></head>
        <style>.ad { color: red; }</style>
        <script>console.log("tracking");</script>
        <body>
            <header><nav>Home | About</nav></header>
            <article>
                <p>This is the first substantive paragraph detailing empirical research.</p>
                <p>This is the second paragraph discussing results and conclusions.</p>
            </article>
            <footer>Copyright 2026</footer>
        </body>
    </html>
    """

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = html_content

    with patch("requests.get", return_value=mock_resp):
        text = scraper.fetch_page_text("https://example.com/article")
        assert text is not None
        assert "first substantive paragraph" in text
        assert "second paragraph discussing results" in text
        # Script, style, nav, and footer must be decomposed
        assert "console.log" not in text
        assert "Home | About" not in text
        assert "Copyright" not in text


def test_scraper_fetch_page_text_truncation():
    scraper = WebScraper(max_chars=50)
    long_text = "<p>" + ("A" * 200) + "</p>"

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = long_text

    with patch("requests.get", return_value=mock_resp):
        text = scraper.fetch_page_text("https://example.com/long")
        assert text is not None
        assert len(text) == 50


def test_scraper_fetch_page_text_error_handling():
    scraper = WebScraper()

    # HTTP 404
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    with patch("requests.get", return_value=mock_resp):
        assert scraper.fetch_page_text("https://example.com/404") is None

    # Connection Exception
    with patch("requests.get", side_effect=Exception("Connection refused")):
        assert scraper.fetch_page_text("https://example.com/down") is None
