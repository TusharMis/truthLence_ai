"""
TruthLens AI - Evidence Quality, Source Verification & Confidence Engine Tests
==============================================================================
Comprehensive automated suite covering all 17 upgrade verification requirements:
1. Primary source preference
2. Source credibility categories
3. URL canonicalization
4. Duplicate URL detection
5. Near-duplicate detection
6. Independent evidence grouping
7. Supporting / opposing / neutral classification
8. Zero opposing sources handling
9. Missing primary-source handling
10. Confidence reduction for weak evidence
11. Confidence reduction for duplicate evidence
12. Confidence behavior with insufficient sources
13. Contradictory evidence handling
14. Gemini / search failure handling
15. Existing 4-agent pipeline compatibility
16. Existing ML integration compatibility
17. UI rendering of source-quality & audit information
"""

from unittest.mock import MagicMock, patch
import pytest

from backend.core.models import (
    EvidenceItem,
    FactCheckState,
    FactCheckReport,
    MLPredictionSignal,
    SourceAuditSummary,
    SubClaim,
    SubClaimVerification,
)
from backend.agents.research_agent import ResearchAgent
from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.verification_agent import VerificationAgent
from backend.agents.report_agent import ReportAgent
from backend.agents.orchestrator import AgentOrchestrator
from backend.tools.source_quality import (
    HEURISTIC_CONFIDENCE_LABEL,
    analyze_sources_and_independence,
    assess_source_credibility,
    canonicalize_url,
    compute_deterministic_confidence,
)
from frontend.components.presentation import (
    render_confidence_assessment_card,
    render_references_list,
    render_separated_evidence_lists,
    render_source_reliability_card,
    render_verdict_card,
)


# ---------------------------------------------------------------------------
# 1. Primary Source Preference
# ---------------------------------------------------------------------------

def test_primary_source_preference_in_research_agent(mock_gemini_client):
    mock_gemini_client.generate_json.return_value = [
        {
            "id": "C1",
            "statement": "ISRO Chandrayaan-3 soft-landed near the lunar south pole.",
            "entities": ["ISRO", "Chandrayaan-3"],
            "search_queries": ["Chandrayaan-3 news summary"],
        }
    ]

    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {
            "title": "Forum post on Moon mission",
            "url": "https://reddit.com/r/space/post1",
            "snippet": "Users discussing Chandrayaan-3 landing.",
            "domain": "reddit.com",
            "is_trusted": False,
        },
        {
            "title": "News aggregator reprint",
            "url": "https://msn.com/en-in/news/chandrayaan-3",
            "snippet": "Chandrayaan-3 report reprinted from wire.",
            "domain": "msn.com",
            "is_trusted": False,
        },
        {
            "title": "ISRO Official Chandrayaan-3 Mission Release",
            "url": "https://www.isro.gov.in/Chandrayaan3.html",
            "snippet": "Official ISRO telemetry confirms Vikram lander soft landing.",
            "domain": "isro.gov.in",
            "is_trusted": True,
        },
    ]

    agent = ResearchAgent(mock_gemini_client, mock_search)
    state = FactCheckState(raw_claim="Chandrayaan-3 landed near lunar south pole.")
    subclaims = agent.analyze_and_search(state.raw_claim, state)

    # Ensure primary-source query was added automatically
    assert any("official" in q.lower() for q in subclaims[0].search_queries)
    # Primary official source must be prioritized first in raw_search_results
    assert state.raw_search_results[0]["domain"] == "isro.gov.in"
    assert state.raw_search_results[0]["source_tier"] == "PRIMARY"
    assert state.source_audit is not None
    assert state.source_audit.primary_sources_count == 1
    assert state.source_audit.missing_primary_source is False


# ---------------------------------------------------------------------------
# 2. Source Credibility Categories
# ---------------------------------------------------------------------------

def test_source_credibility_categories_and_ranges():
    official = assess_source_credibility(
        "https://www.isro.gov.in/mission/chandrayaan3",
        title="Official Mission Report",
        snippet="ISRO official mission documentation.",
        published_date="2023-08-23",
    )
    assert 95 <= official["credibility_score"] <= 100
    assert official["credibility_category"] == "Official Primary Source"
    assert official["source_tier"] == "PRIMARY"

    specialist = assess_source_credibility(
        "https://www.nature.com/articles/s41586-024-00001",
        title="Peer-reviewed paper",
        snippet="Experimental findings.",
    )
    assert 95 <= specialist["credibility_score"] <= 100

    specialist_mag = assess_source_credibility(
        "https://www.scientificamerican.com/article/test/",
        title="Science report",
        snippet="Analysis of study.",
    )
    assert 75 <= specialist_mag["credibility_score"] <= 90

    news = assess_source_credibility(
        "https://www.reuters.com/world/article-123",
        title="Reuters dispatch",
        snippet="Independent reporting.",
    )
    assert 70 <= news["credibility_score"] <= 85
    assert news["source_tier"] == "SECONDARY"

    edu = assess_source_credibility(
        "https://www.britannica.com/science/moon",
        title="Moon overview",
        snippet="Reference encyclopedia.",
    )
    assert 50 <= edu["credibility_score"] <= 70

    agg = assess_source_credibility(
        "https://www.msn.com/en-us/news/story",
        title="Reprinted story",
        snippet="Via Reuters: syndicated report.",
    )
    assert 35 <= agg["credibility_score"] <= 60
    assert agg["source_tier"] == "SECONDARY"

    social = assess_source_credibility(
        "https://www.reddit.com/r/science/comments/xyz",
        title="Reddit thread",
        snippet="Comment discussion.",
    )
    assert 10 <= social["credibility_score"] <= 40
    assert social["credibility_reason"]


# ---------------------------------------------------------------------------
# 3. URL Canonicalization
# ---------------------------------------------------------------------------

def test_url_canonicalization_strips_tracking_and_normalizes():
    u1 = "https://WWW.Reuters.com/world/story/?utm_source=twitter&fbclid=abc123&id=42#top"
    u2 = "http://reuters.com/world/story?id=42&gclid=xyz"
    c1 = canonicalize_url(u1)
    c2 = canonicalize_url(u2)
    assert c1 == "https://reuters.com/world/story?id=42"
    assert c2 == "http://reuters.com/world/story?id=42"
    assert "utm_source" not in c1
    assert "fbclid" not in c1
    assert "gclid" not in c2

    # Same scheme canonical match across tracking variations
    u3 = "https://reuters.com/world/story/?id=42&mc_cid=999"
    assert canonicalize_url(u1) == canonicalize_url(u3)


# ---------------------------------------------------------------------------
# 4 & 5. Duplicate URL Detection & Near-Duplicate Detection
# ---------------------------------------------------------------------------

def test_duplicate_url_and_near_duplicate_detection():
    sources = [
        {
            "title": "Central bank holds interest rates steady amid inflation moderation",
            "url": "https://www.reuters.com/markets/rates-steady?utm_source=x",
            "snippet": "The central bank kept its benchmark policy rate unchanged on Thursday following easing inflation data.",
        },
        {
            # Exact canonical URL duplicate
            "title": "Central bank holds interest rates steady",
            "url": "https://reuters.com/markets/rates-steady/?fbclid=999",
            "snippet": "Different snippet preview.",
        },
        {
            # Near-duplicate headline & excerpt on a different aggregator domain
            "title": "Central bank holds interest rates steady amid inflation moderation - MSN",
            "url": "https://www.msn.com/en-us/money/rates-steady-copy",
            "snippet": "The central bank kept its benchmark policy rate unchanged on Thursday following easing inflation data.",
        },
    ]

    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]
    audit = analyzed["audit"]

    assert audit["total_retrieved"] == 3
    assert audit["unique_sources"] == 1
    assert audit["duplicate_count"] == 2
    assert items[0]["is_duplicate"] is False
    assert items[1]["is_duplicate"] is True
    assert items[2]["is_duplicate"] is True
    assert items[1]["independence_status"] == "DUPLICATE"
    assert items[2]["independence_status"] == "DUPLICATE"


# ---------------------------------------------------------------------------
# 6. Independent Evidence Grouping (Retains Same-Domain Distinct Articles)
# ---------------------------------------------------------------------------

def test_independent_evidence_grouping_shared_origin_and_same_domain():
    sources = [
        {
            "title": "India launches solar observatory Aditya-L1",
            "url": "https://www.thehindu.com/sci-tech/aditya-launch/article1.ece",
            "snippet": "Press Trust of India (PTI) reported that ISRO launched Aditya-L1 successfully.",
            "published_date": "2023-09-02",
        },
        {
            "title": "Aditya-L1 mission enters halo orbit at L1 point",
            "url": "https://www.indianexpress.com/article/technology/aditya-orbit/",
            "snippet": "According to PTI, the spacecraft completed its final maneuver.",
            "published_date": "2024-01-06",
        },
        {
            # Second distinct article from same domain (thehindu.com) — retained, NOT discarded
            "title": "Solar corona spectrograph begins science calibration",
            "url": "https://www.thehindu.com/sci-tech/aditya-calibration/article2.ece",
            "snippet": "Researchers calibrated the onboard spectrometer instruments.",
            "published_date": "2024-02-10",
        },
        {
            # Undated unknown blog -> UNCERTAIN independence
            "title": "Blog note",
            "url": "https://unknown-blog-example.xyz/post",
            "snippet": "Short note.",
        },
    ]

    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]
    audit = analyzed["audit"]

    # All 4 distinct articles are retained (no domain-dropping)
    assert audit["unique_sources"] == 4
    assert audit["duplicate_count"] == 0
    # Shared PTI origin items share a group rather than inflating independence
    assert items[0]["independence_group_id"] == items[1]["independence_group_id"]
    assert items[0]["independence_status"] == "SHARED_ORIGIN"
    assert items[1]["independence_status"] == "SHARED_ORIGIN"
    # Unclassified undated source with minimal context marked UNCERTAIN
    assert items[3]["independence_status"] == "UNCERTAIN"
    assert audit["uncertain_independence_count"] >= 1


# ---------------------------------------------------------------------------
# 7 & 8. Supporting / Opposing / Neutral Classification & Zero Opposing
# ---------------------------------------------------------------------------

def test_evidence_agent_supporting_opposing_neutral_and_zero_opposing(mock_gemini_client):
    # Case A: Mixed supporting, opposing, and topic-mention-only neutral
    mock_gemini_client.generate_json.return_value = [
        {
            "source_index": 0,
            "stance_tag": "SUPPORTING",
            "evidence_directness": "DIRECT",
            "relevance_score": 0.92,
            "relevance_explanation": "Directly confirms policy impact.",
            "key_excerpt": "Official dataset confirms policy reduced emissions by 12%.",
        },
        {
            "source_index": 1,
            "stance_tag": "NEUTRAL",
            "evidence_directness": "INDIRECT",
            "relevance_score": 0.40,
            "relevance_explanation": "Mentions the topic generally without affirming or refuting the claim.",
            "key_excerpt": "Overview of historical energy policy debates.",
        },
    ]

    raw_results = [
        {
            "title": "EPA Official Report",
            "url": "https://www.epa.gov/climate/report-2024",
            "snippet": "Official dataset confirms policy reduced emissions by 12%.",
            "domain": "epa.gov",
            "is_trusted": True,
        },
        {
            "title": "General Topic Background",
            "url": "https://www.britannica.com/science/climate",
            "snippet": "Overview of historical energy policy debates.",
            "domain": "britannica.com",
            "is_trusted": True,
        },
    ]

    agent = EvidenceAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Policy reduced emissions by 12%.")
    evidence = agent.evaluate_evidence(state.raw_claim, [], raw_results, state)

    assert len(evidence) == 2
    assert evidence[0].stance_tag == "SUPPORTING"
    assert evidence[0].evidence_directness == "DIRECT"
    assert evidence[1].stance_tag == "NEUTRAL"
    assert evidence[1].evidence_directness == "INDIRECT"
    assert state.source_audit is not None
    assert state.source_audit.opposing_count == 0
    assert state.source_audit.opposing_evidence_note == "No opposing evidence found in the retrieved sources."


# ---------------------------------------------------------------------------
# 9. Missing Primary-Source Handling
# ---------------------------------------------------------------------------

def test_missing_primary_source_reported_in_confidence_and_report(mock_gemini_client):
    evidence = [
        EvidenceItem(
            title="News Article 1",
            url="https://www.reuters.com/world/a1",
            snippet="Secondary reporting of claim.",
            domain="reuters.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.85,
            evidence_directness="DIRECT",
        ),
        EvidenceItem(
            title="News Article 2",
            url="https://www.bbc.com/news/a2",
            snippet="Another independent news outlet reporting on the claim.",
            domain="bbc.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.85,
            evidence_directness="DIRECT",
        ),
    ]

    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="Test claim")
    report = agent.generate_report(
        raw_claim="Test claim",
        subclaims=[SubClaim(id="C1", statement="Test claim")],
        evidence=evidence,
        verifications=[
            SubClaimVerification(
                subclaim_id="C1",
                subclaim_statement="Test claim",
                stance="SUPPORTS",
                confidence_score=0.75,
                reasoning="Supported by news outlets.",
                supporting_urls=[evidence[0].url],
            )
        ],
        state=state,
    )

    assert report.source_audit is not None
    assert report.source_audit.missing_primary_source is True
    assert "primary" in (report.limitations or "").lower()


# ---------------------------------------------------------------------------
# 10, 11, 12, 13. Deterministic Confidence Rules
# ---------------------------------------------------------------------------

def test_confidence_reduction_for_weak_evidence():
    weak_items = [
        {
            "title": "Reddit post",
            "url": "https://reddit.com/r/news/1",
            "snippet": "Random user says this is true.",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "Random blog",
            "url": "https://unverified-blog-alpha.xyz/post",
            "snippet": "Another unverified opinion post claiming it is true.",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
    ]
    conf = compute_deterministic_confidence(weak_items)
    assert conf["qualitative_level"] == "LOW"
    assert conf["calculated_score"] <= 0.49
    assert HEURISTIC_CONFIDENCE_LABEL in conf["confidence_label_note"]


def test_confidence_reduction_for_duplicate_evidence():
    # 9 URLs pointing to duplicates/near-duplicates of the same article must NOT yield high confidence
    nine_duplicates = [
        {
            "title": "Spacecraft anomaly reported by local outlet",
            "url": f"https://www.reuters.com/science/anomaly?utm_source=feed{i}",
            "snippet": "The spacecraft experienced a brief telemetry interruption on Tuesday afternoon.",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.95,
            "evidence_directness": "DIRECT",
        }
        for i in range(9)
    ]
    analyzed = analyze_sources_and_independence(nine_duplicates)
    assert analyzed["audit"]["total_retrieved"] == 9
    assert analyzed["audit"]["unique_sources"] == 1
    assert analyzed["audit"]["duplicate_count"] == 8

    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])
    assert conf["qualitative_level"] == "LOW"
    assert conf["sufficiency_status"] == "INSUFFICIENT"
    assert conf["calculated_score"] <= 0.48
    assert conf["evidence_quantity_score"] <= 0.25


def test_confidence_behavior_with_insufficient_sources():
    conf_empty = compute_deterministic_confidence([])
    assert conf_empty["qualitative_level"] == "INCONCLUSIVE"
    assert conf_empty["sufficiency_status"] == "INSUFFICIENT"
    assert conf_empty["calculated_score"] is None

    single_source = [
        {
            "title": "Single Official Document",
            "url": "https://www.nasa.gov/mission/single-doc",
            "snippet": "Direct official telemetry confirmation.",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.95,
            "evidence_directness": "DIRECT",
        }
    ]
    conf_single = compute_deterministic_confidence(single_source)
    assert conf_single["qualitative_level"] == "LOW"
    assert conf_single["sufficiency_status"] == "INSUFFICIENT"
    assert conf_single["calculated_score"] <= 0.48


def test_contradictory_evidence_reduces_confidence():
    conflicting = [
        {
            "title": "Official Study A",
            "url": "https://www.nih.gov/study-a",
            "snippet": "Trial A observed measurable benefit.",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "Official Study B",
            "url": "https://www.cdc.gov/study-b",
            "snippet": "Trial B found no statistically significant benefit and refuted claim.",
            "stance_tag": "OPPOSING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "Independent News Review",
            "url": "https://www.reuters.com/health/conflict-review",
            "snippet": "Experts disagree across studies.",
            "stance_tag": "OPPOSING",
            "relevance_score": 0.85,
            "evidence_directness": "DIRECT",
        },
    ]
    conf = compute_deterministic_confidence(conflicting)
    assert conf["consensus_agreement_score"] <= 0.50
    assert conf["qualitative_level"] != "HIGH"
    assert conf["calculated_score"] <= 0.68


# ---------------------------------------------------------------------------
# 14. Gemini / Search Failure Handling
# ---------------------------------------------------------------------------

def test_pipeline_resilience_when_search_and_gemini_fail():
    failing_llm = MagicMock()
    failing_llm.generate_json.side_effect = RuntimeError("Gemini quota exhausted")

    failing_search = MagicMock()
    failing_search.max_results = 5
    failing_search.search.side_effect = ConnectionError("Search network down")

    orchestrator = AgentOrchestrator(
        gemini_client=failing_llm,
        search_engine=failing_search,
    )
    report = orchestrator.run_investigation("Chandrayaan-3 landed on the lunar south pole.")

    assert isinstance(report, FactCheckReport)
    assert report.verdict == "UNVERIFIED / INSUFFICIENT EVIDENCE"
    assert report.confidence_assessment is not None
    assert report.confidence_assessment.qualitative_level == "INCONCLUSIVE"
    assert report.source_audit is not None
    assert report.source_audit.total_retrieved == 0


# ---------------------------------------------------------------------------
# 15 & 16. Four-Agent Pipeline & ML Integration Compatibility
# ---------------------------------------------------------------------------

def test_four_agent_pipeline_and_ml_isolation(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [
            {
                "id": "C1",
                "statement": "ISRO Chandrayaan-3 landed on the Moon in August 2023.",
                "entities": ["ISRO", "Chandrayaan-3"],
                "search_queries": ["ISRO Chandrayaan-3 official release", "Chandrayaan-3 fact check"],
            }
        ],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.95, "relevance_explanation": "Official ISRO release", "key_excerpt": "Soft landing confirmed."},
            {"source_index": 1, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "relevance_explanation": "Reuters confirmation", "key_excerpt": "India became fourth nation to soft-land."},
            {"source_index": 2, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.88, "relevance_explanation": "BBC confirmation", "key_excerpt": "Touchdown near lunar south pole."},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.92,
            "relevance": 0.92,
            "agreement": 0.95,
            "quantity": 0.75,
            "calculated_confidence": 0.90,
            "reasoning": "Corroborated by official ISRO documentation and independent news outlets.",
            "supporting_urls": ["https://www.isro.gov.in/Chandrayaan3.html"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "executive_summary": "Official ISRO and independent reporting confirm the landing.",
            "historical_nuance_analysis": "First soft landing near the lunar south pole region.",
            "source_reliability_analysis": "Primary ISRO release plus independent Reuters and BBC dispatches.",
            "potential_biases": "None detected.",
            "limitations": "No opposing evidence found.",
        },
    ]

    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {"title": "ISRO Mission Page", "url": "https://www.isro.gov.in/Chandrayaan3.html", "snippet": "Official ISRO release.", "domain": "isro.gov.in", "is_trusted": True},
        {"title": "Reuters Landing Report", "url": "https://www.reuters.com/science/chandrayaan3", "snippet": "India landed on the Moon.", "domain": "reuters.com", "is_trusted": True},
        {"title": "BBC News Report", "url": "https://www.bbc.com/news/world-asia-india-chandrayaan", "snippet": "Chandrayaan-3 touched down.", "domain": "bbc.com", "is_trusted": True},
    ]

    forced_ml = {
        "available": True,
        "predicted_label": "pants-fire",
        "subject_used": "Other",
        "speaker_used": "Other",
        "model_name": "LinearSVC",
        "dataset": "LIAR",
        "test_accuracy": 0.2644,
        "disclaimer": "Experimental signal only.",
        "error": None,
    }

    with patch("backend.agents.orchestrator.predict_claim_signal", return_value=forced_ml):
        orchestrator = AgentOrchestrator(gemini_client=mock_gemini_client, search_engine=mock_search)
        stages = []
        report = orchestrator.run_investigation(
            "Chandrayaan-3 successfully soft-landed near the lunar south pole.",
            progress_callback=lambda s, m: stages.append(s),
        )

    assert stages == ["RESEARCH", "EVIDENCE", "VERIFICATION", "REPORT", "DONE"]
    assert report.verdict == "VERIFIED TRUE"
    assert report.confidence_assessment is not None
    assert report.confidence_assessment.qualitative_level == "HIGH"
    assert report.ml_signal is not None
    assert report.ml_signal.predicted_label == "pants-fire"


# ---------------------------------------------------------------------------
# 17. UI Rendering of New Source-Quality & Transparency Information
# ---------------------------------------------------------------------------

def test_ui_renders_source_quality_audit_and_zero_opposing():
    item_primary = EvidenceItem(
        title="ISRO Release",
        url="https://www.isro.gov.in/c3",
        snippet="Official landing confirmation.",
        domain="isro.gov.in",
        is_trusted_domain=True,
        stance_tag="SUPPORTING",
        credibility_score=96,
        credibility_category="Official Primary Source",
        source_tier="PRIMARY",
        relevance_score=0.95,
        relevance_explanation="Directly confirms landing.",
        evidence_directness="DIRECT",
        independence_status="INDEPENDENT",
    )
    item_dup = EvidenceItem(
        title="MSN Reprint",
        url="https://www.msn.com/c3-copy",
        snippet="Reprinted story.",
        domain="msn.com",
        is_trusted_domain=False,
        stance_tag="SUPPORTING",
        credibility_score=45,
        credibility_category="Aggregator / Republication Website",
        source_tier="SECONDARY",
        is_duplicate=True,
        duplicate_reason="Near-duplicate headline/excerpt overlap",
        independence_status="DUPLICATE",
    )
    audit = SourceAuditSummary(
        total_retrieved=2,
        unique_sources=1,
        duplicate_count=1,
        primary_sources_count=1,
        secondary_sources_count=0,
        independent_groups_count=1,
        confirmed_independent_groups=1,
        shared_origin_groups=0,
        uncertain_independence_count=0,
        supporting_count=1,
        opposing_count=0,
        neutral_count=0,
        missing_primary_source=False,
        opposing_evidence_note="No opposing evidence found in the retrieved sources.",
    )

    with patch("streamlit.markdown") as mock_md:
        render_verdict_card("VERIFIED TRUE", 0.72, "MODERATE")
        verdict_html = mock_md.call_args[0][0]
        assert "HEURISTIC ESTIMATE" in verdict_html
        assert "Not a statistically calibrated probability" in verdict_html

    with patch("streamlit.markdown") as mock_md:
        render_source_reliability_card("Audit summary.", [item_primary, item_dup], audit)
        audit_html = mock_md.call_args[0][0]
        assert "Retrieved:" in audit_html
        assert "Duplicates:" in audit_html
        assert "Indep. Groups:" in audit_html
        assert "No opposing evidence found in the retrieved sources." in audit_html

    with patch("streamlit.markdown") as mock_md, patch("streamlit.info") as mock_info:
        render_separated_evidence_lists([item_primary, item_dup], [], [])
        mock_info.assert_any_call("No opposing evidence found in the retrieved sources.")
        rendered_cards = "\n".join(c[0][0] for c in mock_md.call_args_list)
        assert "96/100" in rendered_cards
        assert "Official Primary Source" in rendered_cards
        assert "PRIMARY" in rendered_cards
        assert "Duplicate/Near-Duplicate" in rendered_cards

    with patch("streamlit.markdown") as mock_md:
        render_references_list([], [item_primary])
        ref_html = mock_md.call_args[0][0]
        assert "https://www.isro.gov.in/c3" in ref_html
        assert "96/100" in ref_html
