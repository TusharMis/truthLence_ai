"""
TruthLens AI - Tests for Specialized Cognitive Agents
=====================================================
Tests the 4 autonomous agents: Research, Evidence, Verification, and Report.
"""

import pytest
from unittest.mock import MagicMock
from core.models import FactCheckState, SubClaim, EvidenceItem, SubClaimVerification
from agents.research_agent import ResearchAgent
from agents.evidence_agent import EvidenceAgent
from agents.verification_agent import VerificationAgent
from agents.report_agent import ReportAgent


def test_research_agent_decomposition(mock_gemini_client, mock_search_engine):
    mock_gemini_client.generate_json.return_value = [
        {
            "id": "C1",
            "statement": "Carrots prevent night blindness.",
            "entities": ["carrots", "vitamin A"],
            "search_queries": ["carrots vitamin A vision", "carrots night blindness"]
        }
    ]
    agent = ResearchAgent(mock_gemini_client, mock_search_engine)
    state = FactCheckState(raw_claim="Eating carrots improves vision.")

    subclaims = agent.analyze_and_search("Eating carrots improves vision.", state)
    assert len(subclaims) == 1
    assert subclaims[0].id == "C1"
    assert len(state.raw_search_results) > 0
    assert len(state.agent_logs) > 0


def test_evidence_agent_categorization(mock_gemini_client):
    mock_gemini_client.generate_json.return_value = [
        {"source_index": 0, "stance_tag": "SUPPORTING", "key_excerpt": "Vitamin A supports eyesight."},
        {"source_index": 1, "stance_tag": "OPPOSING", "key_excerpt": "Carrots do not confer night vision."}
    ]
    agent = EvidenceAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Claim")

    raw_results = [
        {"title": "Source 1", "url": "https://nih.gov/s1", "domain": "nih.gov", "snippet": "Snippet 1", "is_trusted": True},
        {"title": "Source 2", "url": "https://smithsonian.com/s2", "domain": "smithsonian.com", "snippet": "Snippet 2", "is_trusted": True}
    ]

    evidence = agent.evaluate_evidence("Claim", [], raw_results, state)
    assert len(evidence) == 2
    assert evidence[0].stance_tag == "SUPPORTING"
    assert evidence[1].stance_tag == "OPPOSING"
    assert evidence[0].is_trusted_domain is True


def test_verification_agent_cross_check(mock_gemini_client, sample_subclaims, sample_evidence_items):
    mock_gemini_client.generate_json.return_value = {
        "stance": "SUPPORTS",
        "reliability": 0.9,
        "relevance": 0.8,
        "agreement": 0.85,
        "quantity": 0.7,
        "calculated_confidence": 0.83,
        "reasoning": "Empirical evidence affirms proposition.",
        "supporting_urls": [sample_evidence_items[0].url]
    }
    agent = VerificationAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Claim")

    verifications = agent.verify_subclaims(sample_subclaims[:1], sample_evidence_items, state)
    assert len(verifications) == 1
    assert verifications[0].stance == "SUPPORTS"
    assert verifications[0].confidence_score == 0.83
    # Check URL verification filter preserved genuine URL
    assert sample_evidence_items[0].url in verifications[0].supporting_urls


def test_verification_agent_blocks_hallucinated_urls(mock_gemini_client, sample_subclaims, sample_evidence_items):
    # LLM hallucinates a URL not in sample_evidence_items
    mock_gemini_client.generate_json.return_value = {
        "stance": "SUPPORTS",
        "reliability": 0.8,
        "relevance": 0.8,
        "agreement": 0.8,
        "quantity": 0.8,
        "calculated_confidence": 0.8,
        "reasoning": "Affirmed.",
        "supporting_urls": ["https://hallucinated-fake-url.com/fake-news"]
    }
    agent = VerificationAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Claim")

    verifications = agent.verify_subclaims(sample_subclaims[:1], sample_evidence_items, state)
    assert len(verifications) == 1
    # Hallucinated URL must NOT be in supporting_urls; fallback to genuine evidence[0].url
    assert "https://hallucinated-fake-url.com/fake-news" not in verifications[0].supporting_urls
    assert verifications[0].supporting_urls[0] == sample_evidence_items[0].url


def test_report_agent_synthesis(
    mock_gemini_client,
    sample_subclaims,
    sample_evidence_items,
    sample_verifications
):
    mock_gemini_client.generate_json.return_value = {
        "verdict": "MIXED / HALF TRUE",
        "reliability": 0.88,
        "relevance": 0.85,
        "agreement": 0.80,
        "quantity": 0.75,
        "qualitative_level": "MODERATE",
        "score_explanation": "Transparent multi-factor computation.",
        "executive_summary": "Comprehensive executive findings.",
        "historical_nuance_analysis": "Distinguishes folklore from science.",
        "source_reliability_analysis": "Peer-reviewed sources evaluated.",
        "potential_biases": "None detected.",
        "limitations": "Current web retrieval bounds."
    }
    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Carrots Claim")

    report = agent.generate_report(
        raw_claim="Carrots Claim",
        subclaims=sample_subclaims,
        evidence=sample_evidence_items,
        verifications=sample_verifications,
        state=state
    )

    assert report.verdict == "MIXED / HALF TRUE"
    assert report.confidence_assessment is not None
    assert report.confidence_assessment.qualitative_level == "MODERATE"
    assert len(report.supporting_evidence) == 1
    assert len(report.opposing_evidence) == 1
    assert len(report.references) == 3
