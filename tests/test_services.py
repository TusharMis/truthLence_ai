"""
TruthLens AI - Tests for FactCheckService
=========================================
Unit tests for the backend application service layer.
"""

import pytest
from unittest.mock import MagicMock, patch
from PIL import Image
import io

from backend.services.fact_check_service import FactCheckService
from backend.core.models import FactCheckReport, ConfidenceAssessment


@pytest.fixture
def mock_dependencies():
    mock_llm = MagicMock()
    mock_search = MagicMock()
    mock_scraper = MagicMock()
    mock_orchestrator = MagicMock()
    return mock_llm, mock_search, mock_scraper, mock_orchestrator


def test_fact_check_service_get_status(mock_dependencies):
    mock_llm, mock_search, mock_scraper, mock_orchestrator = mock_dependencies
    service = FactCheckService(
        gemini_client=mock_llm,
        search_engine=mock_search,
        scraper=mock_scraper,
        orchestrator=mock_orchestrator
    )
    status = service.get_status()
    assert isinstance(status, dict)
    assert "gemini_connected" in status
    assert "gemini_model" in status
    assert "tavily_connected" in status
    assert "active_search_engine" in status


def test_fact_check_service_investigate_validation_error(mock_dependencies):
    mock_llm, mock_search, mock_scraper, mock_orchestrator = mock_dependencies
    service = FactCheckService(
        gemini_client=mock_llm,
        search_engine=mock_search,
        scraper=mock_scraper,
        orchestrator=mock_orchestrator
    )
    with pytest.raises(ValueError, match="too short"):
        service.investigate("short")


def test_fact_check_service_investigate_success(mock_dependencies):
    mock_llm, mock_search, mock_scraper, mock_orchestrator = mock_dependencies
    mock_report = MagicMock(spec=FactCheckReport)
    mock_report.claim = "Carrots give humans infrared night vision"
    mock_report.verdict = "DEBUNKED / FALSE"
    mock_orchestrator.run_investigation.return_value = mock_report

    service = FactCheckService(
        gemini_client=mock_llm,
        search_engine=mock_search,
        scraper=mock_scraper,
        orchestrator=mock_orchestrator
    )

    report = service.investigate("Carrots give humans infrared night vision")
    assert report == mock_report
    mock_orchestrator.run_investigation.assert_called_once()


def test_fact_check_service_extract_claim_from_image(mock_dependencies):
    mock_llm, mock_search, mock_scraper, mock_orchestrator = mock_dependencies
    mock_llm.extract_claim_from_image.return_value = "Extracted claim from image"

    service = FactCheckService(
        gemini_client=mock_llm,
        search_engine=mock_search,
        scraper=mock_scraper,
        orchestrator=mock_orchestrator
    )

    # Test with PIL image
    img = Image.new("RGB", (64, 64), color="blue")
    claim = service.extract_claim_from_image(img, context="News headline")
    assert claim == "Extracted claim from image"
    mock_llm.extract_claim_from_image.assert_called_once()


def test_fact_check_service_extract_claim_from_url(mock_dependencies):
    mock_llm, mock_search, mock_scraper, mock_orchestrator = mock_dependencies
    mock_scraper.fetch_page_text.return_value = (
        "Breaking news: Researchers at an international university have announced a discovery regarding solar flares."
    )
    mock_llm.extract_claim_from_url_content.return_value = "Solar flare discovery announced by researchers"

    service = FactCheckService(
        gemini_client=mock_llm,
        search_engine=mock_search,
        scraper=mock_scraper,
        orchestrator=mock_orchestrator
    )

    claim = service.extract_claim_from_url("https://example.com/article", context="Verify findings")
    assert claim == "Solar flare discovery announced by researchers"
    mock_scraper.fetch_page_text.assert_called_once_with("https://example.com/article")
    mock_llm.extract_claim_from_url_content.assert_called_once()
