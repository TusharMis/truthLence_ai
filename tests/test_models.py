"""
TruthLens AI - Tests for Core Data Models & Schema Contracts
============================================================
"""

import pytest
from pydantic import ValidationError
from datetime import datetime
from core.models import (
    SubClaim,
    EvidenceItem,
    SubClaimVerification,
    ConfidenceAssessment,
    FactCheckReport,
    FactCheckState
)


def test_subclaim_creation():
    sc = SubClaim(
        id="C1",
        statement="Carrots improve vision.",
        entities=["carrots", "vision"],
        search_queries=["carrots vision query"]
    )
    assert sc.id == "C1"
    assert sc.statement == "Carrots improve vision."
    assert len(sc.entities) == 2
    assert len(sc.search_queries) == 1


def test_evidence_item_creation():
    item = EvidenceItem(
        title="Vision Health",
        url="https://nih.gov/vision",
        snippet="Vitamin A excerpt",
        domain="nih.gov",
        is_trusted_domain=True,
        stance_tag="SUPPORTING"
    )
    assert item.is_trusted_domain is True
    assert item.stance_tag == "SUPPORTING"


def test_evidence_item_invalid_stance():
    with pytest.raises(ValidationError):
        EvidenceItem(
            title="Title",
            url="https://example.com",
            snippet="Snippet",
            domain="example.com",
            stance_tag="INVALID_STANCE"  # Must be SUPPORTING, OPPOSING, or CONTEXT
        )


def test_subclaim_verification_bounds():
    # Valid bounds
    v = SubClaimVerification(
        subclaim_id="C1",
        subclaim_statement="Statement",
        stance="SUPPORTS",
        confidence_score=0.85,
        reasoning="Valid reasoning",
        supporting_urls=["https://example.com"]
    )
    assert v.confidence_score == 0.85

    # Out-of-bounds confidence score (> 1.0)
    with pytest.raises(ValidationError):
        SubClaimVerification(
            subclaim_id="C1",
            subclaim_statement="Statement",
            stance="SUPPORTS",
            confidence_score=1.5,
            reasoning="Reasoning",
            supporting_urls=[]
        )

    # Out-of-bounds confidence score (< 0.0)
    with pytest.raises(ValidationError):
        SubClaimVerification(
            subclaim_id="C1",
            subclaim_statement="Statement",
            stance="SUPPORTS",
            confidence_score=-0.1,
            reasoning="Reasoning",
            supporting_urls=[]
        )


def test_confidence_assessment_structure(sample_confidence_assessment):
    assert sample_confidence_assessment.qualitative_level == "MODERATE"
    assert 0.0 <= sample_confidence_assessment.calculated_score <= 1.0
    assert 0.0 <= sample_confidence_assessment.source_reliability_score <= 1.0


def test_fact_check_report_lifecycle(sample_report):
    assert sample_report.verdict == "MIXED / HALF TRUE"
    assert len(sample_report.subclaims) == 2
    assert len(sample_report.verifications) == 2
    assert isinstance(sample_report.created_at, datetime)
    assert sample_report.confidence_assessment is not None


def test_fact_check_state_progression():
    state = FactCheckState(raw_claim="Test Claim")
    assert state.current_step == "INITIALIZED"
    assert len(state.agent_logs) == 0

    state.agent_logs.append("[RESEARCH] Query dispatched")
    state.current_step = "RESEARCH"
    assert len(state.agent_logs) == 1
    assert state.current_step == "RESEARCH"
