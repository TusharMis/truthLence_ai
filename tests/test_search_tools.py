"""
TruthLens AI - Tests for Web Search Engine & Domain Credibility Auditor
========================================================================
"""

import pytest
from unittest.mock import MagicMock, patch
from tools.search_tools import extract_domain, is_trusted_domain, SearchEngine


def test_extract_domain():
    assert extract_domain("https://www.reuters.com/world/article") == "reuters.com"
    assert extract_domain("http://bbc.co.uk/news") == "bbc.co.uk"
    assert extract_domain("https://WWW.NASA.GOV/missions") == "nasa.gov"
    assert extract_domain("invalid-url-string") == "unknown"


def test_is_trusted_domain():
    # Government & Educational domains
    assert is_trusted_domain("https://www.cdc.gov/flu") is True
    assert is_trusted_domain("https://stanford.edu/research") is True
    
    # Established list domains
    assert is_trusted_domain("https://www.nature.com/articles/123") is True
    assert is_trusted_domain("https://www.reuters.com/business") is True
    assert is_trusted_domain("https://snopes.com/fact-check") is True
    
    # Untrusted / unknown domains
    assert is_trusted_domain("https://random-unverified-blog.xyz/post") is False
    assert is_trusted_domain("https://fake-news-network.co/") is False


def test_search_engine_tavily_success():
    engine = SearchEngine(tavily_key="tvly-mock-valid-key")
    
    mock_tavily_resp = {
        "results": [
            {
                "title": "NASA Mars Finding",
                "url": "https://www.nasa.gov/news/mars",
                "content": "NASA scientists confirmed new analysis.",
                "score": 0.95
            }
        ]
    }

    mock_tavily_mod = MagicMock()
    mock_instance = MagicMock()
    mock_instance.search.return_value = mock_tavily_resp
    mock_tavily_mod.TavilyClient.return_value = mock_instance

    with patch.dict("sys.modules", {"tavily": mock_tavily_mod}):
        results = engine.search("NASA Mars research", max_results=2)
        assert len(results) == 1
        assert results[0]["title"] == "NASA Mars Finding"
        assert results[0]["domain"] == "nasa.gov"
        assert results[0]["is_trusted"] is True
        assert results[0]["score"] == 0.95


def test_search_engine_fallback_to_ddg_when_tavily_fails():
    engine = SearchEngine(tavily_key="tvly-failing-key")

    mock_ddg_hits = [
        {
            "title": "DDG Fallback Title",
            "href": "https://www.bbc.com/news/test",
            "body": "Fallback snippet body from DuckDuckGo"
        }
    ]

    mock_tavily_mod = MagicMock()
    mock_tavily_mod.TavilyClient.side_effect = Exception("Tavily API Quota Exceeded")

    mock_ddgs_mod = MagicMock()
    mock_ddgs_inst = MagicMock()
    mock_ddgs_inst.__enter__.return_value = mock_ddgs_inst
    mock_ddgs_inst.text.return_value = mock_ddg_hits
    mock_ddgs_mod.DDGS.return_value = mock_ddgs_inst

    with patch.dict("sys.modules", {
        "tavily": mock_tavily_mod,
        "ddgs": mock_ddgs_mod,
        "duckduckgo_search": mock_ddgs_mod
    }):
        results = engine.search("Test query", max_results=3)
        assert len(results) == 1
        assert results[0]["title"] == "DDG Fallback Title"
        assert results[0]["domain"] == "bbc.com"
        assert results[0]["is_trusted"] is True
