"""
TruthLens AI - Web Scraper Tools
================================
Provides lightweight HTTP fetching and HTML text extraction using BeautifulSoup
to retrieve full article context when search snippets are insufficient.
"""

from typing import Optional
import requests
from bs4 import BeautifulSoup


class WebScraper:
    """Lightweight web scraper with safety limits and text sanitization."""

    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 TruthLensBot/1.0"
    )

    def __init__(self, timeout: int = 10, max_chars: int = 4000):
        self.timeout = timeout
        self.max_chars = max_chars

    def fetch_page_text(self, url: str) -> Optional[str]:
        """
        Fetches web page content, parses HTML, and extracts readable text paragraphs.
        
        Args:
            url: Target URL to extract.
            
        Returns:
            Sanitized text string truncated to max_chars, or None if extraction fails.
        """
        try:
            headers = {"User-Agent": self.DEFAULT_USER_AGENT}
            response = requests.get(url, headers=headers, timeout=self.timeout)
            if response.status_code != 200:
                return None
            
            soup = BeautifulSoup(response.text, "html.parser")
            # Decompose script, style, navigation, and footer elements
            for element in soup(["script", "style", "nav", "footer", "header", "noscript"]):
                element.decompose()

            # Extract readable stripped text
            paragraphs = [p.get_text().strip() for p in soup.find_all(["p", "article", "section"])]
            text = " ".join([p for p in paragraphs if p])
            if not text:
                text = " ".join(soup.stripped_strings)

            return text[:self.max_chars] if text else None
        except Exception:
            return None
