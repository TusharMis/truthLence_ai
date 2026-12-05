"""
TruthLens AI - Backend Tools Package
"""

from .search_tools import SearchEngine, is_trusted_domain, extract_domain
from .scraper_tools import WebScraper
from .source_quality import (
    canonicalize_url,
    assess_source_credibility,
    analyze_sources_and_independence,
    compute_deterministic_confidence,
    calibrate_claim_evidence_relevance,
    SOURCE_CREDIBILITY_CATEGORIES,
    HEURISTIC_CONFIDENCE_LABEL,
)

__all__ = [
    "SearchEngine",
    "is_trusted_domain",
    "extract_domain",
    "WebScraper",
    "canonicalize_url",
    "assess_source_credibility",
    "analyze_sources_and_independence",
    "compute_deterministic_confidence",
    "calibrate_claim_evidence_relevance",
    "SOURCE_CREDIBILITY_CATEGORIES",
    "HEURISTIC_CONFIDENCE_LABEL",
]
