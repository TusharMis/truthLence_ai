"""
TruthLens AI - Pytest Global Fixtures & Mock Configurations
===========================================================
Provides reusable test doubles, sample domain objects, and isolated state.
"""

import pytest
from unittest.mock import MagicMock
from core.models import (
    SubClaim,
    EvidenceItem,
    SubClaimVerification,
    ConfidenceAssessment,
    FactCheckReport,
    FactCheckState
)


@pytest.fixture
def sample_claim() -> str:
    return "Eating carrots significantly improves human night vision."


@pytest.fixture
def sample_subclaims() -> list[SubClaim]:
    return [
        SubClaim(
            id="C1",
            statement="Carrots contain vitamin A which prevents night blindness.",
            entities=["carrots", "vitamin A", "night blindness"],
            search_queries=["vitamin A carrots night blindness", "carrots vision medical fact check"]
        ),
        SubClaim(
            id="C2",
            statement="Carrots give humans superior night vision beyond normal limits.",
            entities=["carrots", "night vision", "superhuman"],
            search_queries=["carrots superhuman night vision myth", "WWII RAF carrot radar myth"]
        ),
    ]


@pytest.fixture
def sample_evidence_items() -> list[EvidenceItem]:
    return [
        EvidenceItem(
            title="Vitamin A and Vision Health",
            url="https://www.nih.gov/health-information/vitamin-a-vision",
            snippet="Vitamin A is an essential component of rhodopsin, a protein that absorbs light in the retinal receptors.",
            domain="nih.gov",
            is_trusted_domain=True,
            stance_tag="SUPPORTING"
        ),
        EvidenceItem(
            title="The WWII Myth of Carrots and Night Vision",
            url="https://www.smithsonianmag.com/arts-culture/a-wwii-myth-carrots-night-vision-180977779/",
            snippet="The British Ministry of Information propagated the myth to conceal airborne interception radar technology from the Germans.",
            domain="smithsonianmag.com",
            is_trusted_domain=True,
            stance_tag="OPPOSING"
        ),
        EvidenceItem(
            title="Carrots in History and Diet",
            url="https://www.britannica.com/plant/carrot",
            snippet="The cultivated carrot is a domesticated form of the wild carrot, Daucus carota.",
            domain="britannica.com",
            is_trusted_domain=True,
            stance_tag="CONTEXT"
        ),
    ]


@pytest.fixture
def sample_verifications(sample_evidence_items) -> list[SubClaimVerification]:
    return [
        SubClaimVerification(
            subclaim_id="C1",
            subclaim_statement="Carrots contain vitamin A which prevents night blindness.",
            stance="SUPPORTS",
            confidence_score=0.92,
            reasoning="Biochemical evidence establishes that vitamin A deficiency causes night blindness, which carrots alleviate.",
            supporting_urls=[sample_evidence_items[0].url]
        ),
        SubClaimVerification(
            subclaim_id="C2",
            subclaim_statement="Carrots give humans superior night vision beyond normal limits.",
            stance="REFUTES",
            confidence_score=0.88,
            reasoning="Historical records confirm this was a WWII British disinformation campaign rather than biological fact.",
            supporting_urls=[sample_evidence_items[1].url]
        ),
    ]


@pytest.fixture
def sample_confidence_assessment() -> ConfidenceAssessment:
    return ConfidenceAssessment(
        qualitative_level="MODERATE",
        calculated_score=0.85,
        source_reliability_score=0.90,
        source_relevance_score=0.88,
        consensus_agreement_score=0.82,
        evidence_quantity_score=0.75,
        score_explanation="Calibrated transparently from 4 authoritative medical and historical sources.",
        limitations="Retrieved evidence reflects scientific consensus up to current web publications."
    )


@pytest.fixture
def sample_report(
    sample_claim,
    sample_subclaims,
    sample_evidence_items,
    sample_verifications,
    sample_confidence_assessment
) -> FactCheckReport:
    return FactCheckReport(
        claim=sample_claim,
        verdict="MIXED / HALF TRUE",
        confidence_score=0.85,
        confidence_assessment=sample_confidence_assessment,
        executive_summary="Eating carrots supports healthy vision by preventing vitamin A deficiency, but does not provide superhuman night vision.",
        subclaims=sample_subclaims,
        verifications=sample_verifications,
        evidence_sources=sample_evidence_items,
        supporting_evidence=[e for e in sample_evidence_items if e.stance_tag == "SUPPORTING"],
        opposing_evidence=[e for e in sample_evidence_items if e.stance_tag == "OPPOSING"],
        context_evidence=[e for e in sample_evidence_items if e.stance_tag == "CONTEXT"],
        source_reliability_analysis="Evaluated authoritative sources including NIH, Smithsonian, and Britannica.",
        historical_nuance_analysis="Distinguishes nutritional facts from WWII RAF radar deception.",
        potential_biases="Popular folklore and wartime propaganda reinforced commercial exaggeration.",
        limitations="Limited to published scientific literature and historical documentation.",
        references=[f"{e.title} — {e.domain} ({e.url})" for e in sample_evidence_items]
    )


@pytest.fixture
def mock_gemini_client():
    client = MagicMock()
    client.generate_text.return_value = "Mocked LLM textual response"
    client.generate_json.return_value = {
        "verdict": "MIXED / HALF TRUE",
        "reliability": 0.9,
        "relevance": 0.85,
        "agreement": 0.8,
        "quantity": 0.75,
        "qualitative_level": "MODERATE",
        "score_explanation": "Strong domain agreement with historical nuance.",
        "executive_summary": "Summary of findings.",
        "historical_nuance_analysis": "Historical RAF deception campaign.",
        "source_reliability_analysis": "Peer-reviewed and academic sources.",
        "potential_biases": "None detected.",
        "limitations": "None."
    }
    return client


@pytest.fixture
def mock_search_engine(sample_evidence_items):
    engine = MagicMock()
    engine.max_results = 5
    engine.search.return_value = [
        {
            "title": e.title,
            "url": e.url,
            "snippet": e.snippet,
            "domain": e.domain,
            "is_trusted": e.is_trusted_domain,
            "score": 0.9
        }
        for e in sample_evidence_items
    ]
    return engine
