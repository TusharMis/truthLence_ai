"""
TruthLens AI - Phase 4: Evidence Matrix & Audit Consistency Regression Tests
============================================================================
Covers:
1. Preparation/scheduled launch (e.g. Scribd "is preparing to launch") cannot count
   as SUPPORTING for a completed-launch claim.
2. Launch-date announcement vs retrospective launch confirmation (Vedantu/Wikipedia).
3. Uncertain groups excluded from confirmed independent group totals (10 vs 22).
4. SourceAuditSummary counts match UI card, confidence audit, and report counts.
5. No-primary-source audit prevents "Official data and media reporting confirm..." claims.
6. Firstpost leadership & TechCircle 2022-target timeline classified CONTEXT (not IRRELEVANT),
   while unrelated 2026 Chandrayaan-4 article stays IRRELEVANT.
7. Duplicate evidence does not inflate confidence; ML signal remains isolated.
"""

from unittest.mock import patch
import pytest

from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.orchestrator import AgentOrchestrator
from backend.agents.report_agent import ReportAgent
from backend.core.models import (
    EvidenceItem,
    FactCheckState,
    SubClaim,
    SubClaimVerification,
)
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    calibrate_claim_evidence_relevance,
    compute_deterministic_confidence,
)
from frontend.components.presentation import render_source_reliability_card


def test_preparation_scribd_evidence_cannot_be_supporting(mock_gemini_client):
    claim = "The Indian government launched Chandrayaan-3 in 2023."
    mock_gemini_client.generate_json.return_value = [
        {
            "source_index": 0,
            "stance_tag": "SUPPORTING",
            "evidence_directness": "DIRECT",
            "relevance_score": 0.90,
            "relevance_explanation": "Mentions July 13 launch date.",
            "key_excerpt": "ISRO is preparing to launch Chandrayaan-3 on July 13th from Sriharikota.",
        }
    ]
    raw_results = [
        {
            "title": "Chandrayaan 3 Mission Document",
            "url": "https://www.scribd.com/document/12345/chandrayaan-3",
            "snippet": "ISRO is preparing to launch Chandrayaan-3 on July 13th from Sriharikota.",
        }
    ]

    agent = EvidenceAgent(mock_gemini_client)
    state = FactCheckState(raw_claim=claim)
    items = agent.evaluate_evidence(claim, [], raw_results, state)

    assert len(items) == 1
    assert items[0].stance_tag == "NEUTRAL"
    assert items[0].evidence_directness != "DIRECT"
    assert items[0].relevance_score <= 0.45
    assert state.source_audit.supporting_count == 0


def test_announcement_vs_retrospective_launch_confirmation():
    claim = "The Indian government launched Chandrayaan-3 in 2023."

    # Announcement of launch date (non-retrospective)
    announced = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 Launch Date Announced — Vedantu",
        snippet="ISRO announced launch date for Chandrayaan-3 on July 14, 2023.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.90,
    )
    assert announced["stance_tag"] == "NEUTRAL"
    assert announced["evidence_directness"] != "DIRECT"
    assert announced["relevance_score"] <= 0.45

    # Retrospective confirmation of actual launch
    retrospective = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 — Wikipedia",
        snippet="Chandrayaan-3 was launched on 14 July 2023 at 2:35 pm IST from Sriharikota.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=1.0,
    )
    assert retrospective["stance_tag"] == "SUPPORTING"
    assert retrospective["evidence_directness"] == "DIRECT"
    assert retrospective["relevance_score"] <= 0.95


def test_uncertain_groups_excluded_from_confirmed_independent_totals_and_ui():
    confirmed_domains = [
        "reuters.com", "bbc.com", "nytimes.com", "thehindu.com", "indianexpress.com",
        "cnbctv18.com", "timesofindia.indiatimes.com", "thefederal.com",
        "thenewsminute.com", "space.com",
    ]
    confirmed_topics = [
        "Lunar south pole probe lifted off in July from Sriharikota launchpad.",
        "Spacecraft entered lunar transfer trajectory after orbital burn maneuvers.",
        "Mission propulsion module separated cleanly prior to descent sequence.",
        "Ground tracking stations verified telemetry downlink signals overnight.",
        "Payload spectrometer instruments calibrated during cruise phase operations.",
        "Budget allocations funded deep space tracking antenna upgrades this year.",
        "Propellant mass margins exceeded nominal orbital insertion requirements.",
        "Thermal control shields stabilized instrument temperatures near equator.",
        "Navigation cameras captured high resolution crater imagery during orbit.",
        "International observatories confirmed beacon carrier wave reception.",
    ]
    uncertain_snippets = [
        "Regional agriculture cooperatives expanded grain storage warehouses across rural districts.",
        "Municipal water utilities upgraded filtration plants ahead of summer peak demand.",
        "Coastal fisheries adopted satellite weather beacons for small boat navigation.",
        "District clinics digitized vaccination ledgers across twelve primary health centers.",
        "Highland railway tunnels installed automated seismic vibration monitoring sensors.",
        "Solar irrigation pumps replaced diesel generators across arid farming blocks.",
        "Vocational institutes launched robotics maintenance apprenticeships for graduates.",
        "River port terminals dredged shipping channels to accommodate deeper barges.",
        "Forestry teams deployed acoustic sensors tracking migratory bird corridors.",
        "Urban transit authorities tested hydrogen fuel cells along highway express lanes.",
        "Meteorological stations calibrated barometric buoys across island archipelagos.",
        "Public libraries digitized historical land survey maps from provincial archives.",
    ]
    uncertain_titles = [
        "Grain Warehouse Expansion Update",
        "Water Filtration Upgrade Notice",
        "Fisheries Beacon Rollout Post",
        "Clinic Digitization Summary",
        "Railway Sensor Installation",
        "Solar Pump Transition Brief",
        "Robotics Apprenticeship Memo",
        "River Port Dredging Bulletin",
        "Forestry Acoustic Study Note",
        "Hydrogen Bus Trial Overview",
        "Weather Buoy Calibration Log",
        "Provincial Map Archive Post",
    ]
    sources = [
        {
            "title": f"Confirmed Report {i}",
            "url": f"https://www.{dom}/article-{i}",
            "snippet": confirmed_topics[i],
            "published_date": f"2023-07-{10 + i:02d}",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.85,
            "evidence_directness": "DIRECT",
        }
        for i, dom in enumerate(confirmed_domains)
    ] + [
        {
            "title": uncertain_titles[j],
            "url": f"https://unverified-host-{j}.example.org/entry-{j}",
            "snippet": uncertain_snippets[j],
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.70,
            "evidence_directness": "INDIRECT",
        }
        for j in range(12)
    ]

    analyzed = analyze_sources_and_independence(sources)
    audit = analyzed["audit"]

    assert audit["unique_sources"] == 22
    assert audit["confirmed_independent_groups"] == 10
    assert audit["independent_groups_count"] == 10
    assert audit["shared_origin_groups"] == 0
    assert audit["uncertain_independence_count"] == 12

    conf = compute_deterministic_confidence(analyzed["items"], audit=audit)
    assert "10 confirmed independent group(s)" in conf["score_explanation"]
    assert "12 uncertain-independence source(s)" in conf["score_explanation"]

    from backend.core.models import SourceAuditSummary
    audit_model = SourceAuditSummary(**audit, supporting_count=22, opposing_count=0, neutral_count=0)
    with patch("streamlit.markdown") as mock_md:
        render_source_reliability_card(None, [], audit_model)
        html_out = mock_md.call_args[0][0]
        assert "Confirmed Indep. Groups: <strong style=\"color: #34D399;\">10</strong>" in html_out
        assert "22 confirmed independent group(s)" not in html_out
        assert "10 confirmed independent group(s)" in html_out


def test_no_primary_source_prevents_official_data_confirmation_claims(mock_gemini_client):
    mock_gemini_client.generate_json.return_value = {
        "verdict": "VERIFIED TRUE",
        "executive_summary": (
            "Official data and media reporting confirm that Chandrayaan-3 launched in 2023. "
            "Independent primary confirmation establishes the mission date."
        ),
        "historical_nuance_analysis": "Standard context.",
        "source_reliability_analysis": "Official records confirm the launch.",
        "potential_biases": "Minimal bias.",
        "limitations": "Standard scope.",
    }

    secondary_only = [
        EvidenceItem(
            title="Reuters Report",
            url="https://www.reuters.com/science/c3",
            snippet="Chandrayaan-3 was launched on July 14, 2023.",
            domain="reuters.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.85,
            evidence_directness="DIRECT",
            published_date="2023-07-14",
        ),
        EvidenceItem(
            title="BBC Report",
            url="https://www.bbc.com/news/c3",
            snippet="The spacecraft lifted off from Sriharikota in July 2023.",
            domain="bbc.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.85,
            evidence_directness="DIRECT",
            published_date="2023-07-14",
        ),
    ]

    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="The Indian government launched Chandrayaan-3 in 2023.")
    report = agent.generate_report(
        raw_claim=state.raw_claim,
        subclaims=[SubClaim(id="C1", statement="Chandrayaan-3 launched in 2023.")],
        evidence=secondary_only,
        verifications=[
            SubClaimVerification(
                subclaim_id="C1",
                subclaim_statement="Chandrayaan-3 launched in 2023.",
                stance="SUPPORTS",
                confidence_score=0.75,
                reasoning="Corroborated by news reports.",
                supporting_urls=[secondary_only[0].url],
            )
        ],
        state=state,
    )

    assert report.source_audit.primary_sources_count == 0
    assert report.source_audit.missing_primary_source is True
    assert "official data and media reporting confirm" not in report.executive_summary.lower()
    assert "independent primary confirmation" not in report.executive_summary.lower()
    assert "official records confirm" not in (report.source_reliability_analysis or "").lower()


def test_firstpost_leadership_and_techcircle_timeline_classified_context(mock_gemini_client):
    claim = "The Indian government launched Chandrayaan-3 in 2023."
    subclaims = [
        SubClaim(id="C1", statement="Chandrayaan-3 was actually launched in 2023.", entities=["Chandrayaan-3", "2023"]),
        SubClaim(id="C2", statement="The mission was conducted by ISRO under India's government space programme.", entities=["ISRO", "Indian government"]),
    ]

    # Firstpost leadership (no 2023 date in snippet, discusses ISRO Chairman & Department of Space)
    firstpost = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Meet the ISRO Chairman and scientists behind Chandrayaan-3 — Firstpost",
        snippet="ISRO Chairman S. Somanath led the mission director team under the Department of Space.",
        stance_tag="NEUTRAL",
        directness="IRRELEVANT",
        llm_relevance_score=0.15,
        published_date="2024-01-05",
        subclaims=subclaims,
    )
    assert firstpost["evidence_directness"] == "CONTEXT"
    assert firstpost["stance_tag"] == "NEUTRAL"

    # TechCircle 2022 target timeline (discusses earlier 2022 target without confirming 2023 launch)
    techcircle = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 timeline revised after pandemic delays — TechCircle",
        snippet="ISRO's Chandrayaan-3 mission was originally targeted for 2022 before timeline revisions.",
        stance_tag="NEUTRAL",
        directness="IRRELEVANT",
        llm_relevance_score=0.15,
        subclaims=subclaims,
    )
    assert techcircle["evidence_directness"] == "CONTEXT"
    assert techcircle["stance_tag"] == "NEUTRAL"
    assert "2022" in techcircle["relevance_explanation"]

    # Unrelated 2026 Chandrayaan-4 article remains IRRELEVANT
    future_2026 = calibrate_claim_evidence_relevance(
        claim=claim,
        title="ISRO plans Chandrayaan-4 mission in 2026",
        snippet="Upcoming lunar sample return mission targeted for 2026.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.80,
        published_date="2026-01-15",
        subclaims=subclaims,
    )
    assert future_2026["evidence_directness"] == "IRRELEVANT"
    assert future_2026["stance_tag"] == "NEUTRAL"
    assert future_2026["relevance_score"] <= 0.15


def test_duplicate_evidence_and_ml_isolation_end_to_end(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [
            {"id": "C1", "statement": "Chandrayaan-3 launched in 2023.", "entities": ["Chandrayaan-3", "2023"], "search_queries": ["Chandrayaan-3 launch 2023 official report"]},
        ],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.9, "key_excerpt": "Chandrayaan-3 was launched on July 14, 2023."},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.85,
            "relevance": 0.90,
            "agreement": 0.55,
            "quantity": 0.25,
            "calculated_confidence": 0.68,
            "reasoning": "Single unique source repeated across tracking URLs.",
            "supporting_urls": ["https://www.reuters.com/science/c3-launch"],
        },
        {
            "verdict": "MOSTLY TRUE",
            "executive_summary": "Available secondary reporting indicates launch in 2023.",
            "historical_nuance_analysis": "N/A",
            "source_reliability_analysis": "Single unique source after deduplication.",
            "potential_biases": "None detected.",
            "limitations": "Only 1 unique source.",
        },
    ]

    from unittest.mock import MagicMock
    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {"title": "Reuters Launch", "url": f"https://www.reuters.com/science/c3-launch?utm_source=s{i}", "snippet": "Chandrayaan-3 was launched on July 14, 2023.", "published_date": "2023-07-14"}
        for i in range(5)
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
        report = orchestrator.run_investigation("The Indian government launched Chandrayaan-3 in 2023.")

    assert report.source_audit.total_retrieved == 5
    assert report.source_audit.unique_sources == 1
    assert report.source_audit.duplicate_count == 4
    assert report.confidence_assessment.qualitative_level == "LOW"
    assert report.confidence_score <= 0.48
    assert report.verdict == "MOSTLY TRUE"
    assert report.ml_signal.predicted_label == "pants-fire"
