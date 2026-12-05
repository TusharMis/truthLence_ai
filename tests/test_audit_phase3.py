"""
TruthLens AI - Source Classification, Event-State Relevance & Report Language Audit Tests
========================================================================================
Regression tests covering:
1. Reuters publisher identity vs actual wire syndication.
2. MyGov official platform vs secondary editorial content.
3. Scheduled launch vs completed launch.
4. Landing evidence vs direct launch evidence.
5. Irrelevant 2026 articles for a 2023 launch claim.
6. Compound claim decomposition & independent subclaim verification.
7. Report language guards & consistency between evidence matrix, audit counts, and report.
"""

from unittest.mock import MagicMock, patch
import pytest

from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.orchestrator import AgentOrchestrator
from backend.agents.report_agent import ReportAgent
from backend.agents.research_agent import ResearchAgent
from backend.core.models import (
    EvidenceItem,
    FactCheckState,
    SubClaim,
    SubClaimVerification,
)
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    assess_source_credibility,
    calibrate_claim_evidence_relevance,
)


def test_reuters_publisher_identity_vs_wire_syndication():
    # Two separately authored articles published directly on reuters.com
    direct_articles = [
        {
            "title": "European central bank reviews digital currency timeline",
            "url": "https://www.reuters.com/markets/ecb-digital-euro-timeline",
            "snippet": "Reuters staff reported policymakers reviewed technical milestones on Tuesday.",
            "published_date": "2025-04-01",
        },
        {
            "title": "Battery mineral supply chains expand across northern mines",
            "url": "https://www.reuters.com/business/energy/battery-minerals-expansion",
            "snippet": "Mining firms increased lithium refining capacity across three regional hubs.",
            "published_date": "2025-05-12",
        },
    ]
    analyzed_direct = analyze_sources_and_independence(direct_articles)
    items_direct = analyzed_direct["items"]
    assert items_direct[0]["independence_status"] == "INDEPENDENT"
    assert items_direct[1]["independence_status"] == "INDEPENDENT"
    assert items_direct[0]["independence_group_id"] != items_direct[1]["independence_group_id"]
    assert "Reuters" in (items_direct[0]["publisher_identity"] or "")
    assert analyzed_direct["audit"]["shared_origin_groups"] == 0

    # Two separate secondary outlets explicitly syndicated via Reuters wire
    syndicated_articles = [
        {
            "title": "Port freight volumes rebound in third quarter",
            "url": "https://www.msn.com/en-us/money/port-freight-rebound",
            "snippet": "Maritime cargo volume climbed 6% in Q3 (via Reuters).",
            "published_date": "2025-06-01",
        },
        {
            "title": "Shipping cargo volumes climb in Q3 report",
            "url": "https://www.yahoo.com/news/shipping-cargo-q3",
            "snippet": "Reuters reported maritime freight rose 6% across major terminals.",
            "published_date": "2025-06-01",
        },
    ]
    analyzed_syn = analyze_sources_and_independence(syndicated_articles)
    items_syn = analyzed_syn["items"]
    assert items_syn[0]["independence_status"] == "SHARED_ORIGIN"
    assert items_syn[1]["independence_status"] == "SHARED_ORIGIN"
    assert items_syn[0]["independence_group_id"] == items_syn[1]["independence_group_id"]


def test_mygov_official_platform_vs_secondary_editorial_and_primary_record():
    blog_res = assess_source_credibility(
        "https://blog.mygov.in/chandrayaan-3-a-proud-moment/",
        title="Chandrayaan-3: A Proud Moment for Citizen Engagement",
        snippet="Editorial blog post reflecting on citizen participation and space outreach.",
        published_date="2023-08-25",
    )
    assert "MyGov" in blog_res["publisher_identity"]
    assert blog_res["credibility_category"] == "Official Government-Hosted Platform"
    assert blog_res["source_tier"] == "SECONDARY"
    assert 72 <= blog_res["credibility_score"] <= 88

    record_res = assess_source_credibility(
        "https://www.mygov.in/documents/gazette-official-notification.pdf",
        title="Official Notification on Space Policy Record",
        snippet="Gazette notification and official record issued by the department.",
        published_date="2023-08-25",
    )
    assert record_res["source_tier"] == "PRIMARY"
    assert record_res["credibility_category"] == "Official Primary Source"


def test_scheduled_launch_vs_completed_launch(mock_gemini_client):
    claim = "ISRO launched Chandrayaan-3 in 2023."
    cal = calibrate_claim_evidence_relevance(
        claim=claim,
        title="ISRO announces Chandrayaan-3 launch schedule",
        snippet="Chandrayaan-3 is scheduled to launch on July 14, 2023 from Sriharikota.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.95,
    )
    assert cal["evidence_directness"] == "INDIRECT"
    assert cal["stance_tag"] == "NEUTRAL"
    assert cal["relevance_score"] <= 0.45
    assert "scheduled" in cal["relevance_explanation"].lower()


def test_landing_evidence_vs_direct_launch_evidence():
    claim = "Chandrayaan-3 was launched in July 2023."
    cal = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 completes historic lunar south pole landing",
        snippet="The Vikram lander soft-landed on the lunar surface on August 23, 2023.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=1.0,
    )
    assert cal["evidence_directness"] == "INDIRECT"
    assert cal["relevance_score"] <= 0.65
    assert cal["relevance_score"] < 1.0
    assert "indirectly" in cal["relevance_explanation"].lower()


def test_irrelevant_2026_article_for_2023_launch_claim(mock_gemini_client):
    claim = "The Indian government launched Chandrayaan-3 in 2023."
    mock_gemini_client.generate_json.return_value = [
        {
            "source_index": 0,
            "stance_tag": "SUPPORTING",
            "evidence_directness": "DIRECT",
            "relevance_score": 0.90,
            "relevance_explanation": "Mentions Chandrayaan mission.",
            "key_excerpt": "ISRO outlined Chandrayaan-4 sample return plans for 2026-2027.",
        }
    ]
    raw_results = [
        {
            "title": "ISRO outlines 2026 roadmap for upcoming Chandrayaan-4 mission",
            "url": "https://www.space.com/chandrayaan-4-2026-roadmap",
            "snippet": "ISRO outlined Chandrayaan-4 sample return plans for 2026-2027.",
            "published_date": "2026-01-10",
        }
    ]
    agent = EvidenceAgent(mock_gemini_client)
    state = FactCheckState(raw_claim=claim)
    items = agent.evaluate_evidence(claim, [], raw_results, state)

    assert len(items) == 1
    assert items[0].evidence_directness == "IRRELEVANT"
    assert items[0].stance_tag == "NEUTRAL"
    assert items[0].relevance_score <= 0.15


def test_compound_claim_decomposition_separates_launch_and_attribution():
    failing_llm = MagicMock()
    failing_llm.generate_json.side_effect = RuntimeError("LLM fallback test")
    mock_search = MagicMock()
    mock_search.max_results = 3
    mock_search.search.return_value = []

    agent = ResearchAgent(failing_llm, mock_search)
    state = FactCheckState(raw_claim="The Indian government launched Chandrayaan-3 in 2023.")
    subclaims = agent.analyze_and_search(state.raw_claim, state)

    assert len(subclaims) == 2
    statements_lower = " | ".join(sc.statement.lower() for sc in subclaims)
    assert "2023" in statements_lower
    assert "launched" in statements_lower
    assert "indian government" in statements_lower


def test_report_language_guards_and_matrix_audit_consistency(mock_gemini_client):
    mock_gemini_client.generate_json.return_value = {
        "verdict": "MOSTLY TRUE",
        "executive_summary": (
            "There is overwhelming evidence with no credible evidence contradicting the claim, "
            "yielding a calibrated probability."
        ),
        "historical_nuance_analysis": "Standard context.",
        "source_reliability_analysis": "Overwhelming evidence from secondary outlets.",
        "potential_biases": "Minimal bias observed across sources.",
        "limitations": "Standard limits.",
    }

    evidence = [
        EvidenceItem(
            title="Reuters Report",
            url="https://www.reuters.com/science/c3-launch",
            snippet="Chandrayaan-3 launched on July 14, 2023.",
            domain="reuters.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.85,
            evidence_directness="DIRECT",
            published_date="2023-07-14",
        ),
        EvidenceItem(
            title="MyGov Blog",
            url="https://blog.mygov.in/c3-reflection",
            snippet="Editorial reflection on the 2023 mission.",
            domain="blog.mygov.in",
            is_trusted_domain=False,
            stance_tag="NEUTRAL",
            relevance_score=0.50,
            evidence_directness="CONTEXT",
            published_date="2023-08-25",
        ),
    ]

    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="The Indian government launched Chandrayaan-3 in 2023.")
    report = agent.generate_report(
        raw_claim=state.raw_claim,
        subclaims=[SubClaim(id="C1", statement="Chandrayaan-3 launched in 2023.")],
        evidence=evidence,
        verifications=[
            SubClaimVerification(
                subclaim_id="C1",
                subclaim_statement="Chandrayaan-3 launched in 2023.",
                stance="SUPPORTS",
                confidence_score=0.72,
                reasoning="Supported by independent reporting.",
                supporting_urls=[evidence[0].url],
            )
        ],
        state=state,
    )

    # Language guards applied deterministically
    assert "overwhelming evidence" not in report.executive_summary.lower()
    assert "no credible evidence contradicting" not in report.executive_summary.lower()
    assert "calibrated probability" not in report.executive_summary.lower()
    assert "minimal bias" not in (report.potential_biases or "").lower()

    # Exact consistency between evidence matrix, source_audit, and references
    assert report.source_audit is not None
    assert len(report.supporting_evidence) == report.source_audit.supporting_count
    assert len(report.opposing_evidence) == report.source_audit.opposing_count
    assert len(report.neutral_evidence) == report.source_audit.neutral_count
    assert len(report.references) == report.source_audit.unique_sources


def test_full_pipeline_consistency_and_ml_isolation(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [
            {
                "id": "C1",
                "statement": "Chandrayaan-3 was actually launched in 2023.",
                "entities": ["Chandrayaan-3", "2023"],
                "search_queries": ["Chandrayaan-3 launch 2023 official release"],
            },
            {
                "id": "C2",
                "statement": "The mission was conducted by ISRO under India's government space programme.",
                "entities": ["ISRO", "Indian government"],
                "search_queries": ["Chandrayaan-3 ISRO Indian government space programme"],
            },
        ],
        [
            {
                "source_index": 0,
                "stance_tag": "SUPPORTING",
                "evidence_directness": "DIRECT",
                "relevance_score": 0.92,
                "key_excerpt": "ISRO official mission release confirms Chandrayaan-3 launched on July 14, 2023.",
            },
            {
                "source_index": 1,
                "stance_tag": "SUPPORTING",
                "evidence_directness": "DIRECT",
                "relevance_score": 0.88,
                "key_excerpt": "Reuters reported Chandrayaan-3 lifted off in 2023 under ISRO.",
            },
            {
                "source_index": 2,
                "stance_tag": "SUPPORTING",
                "evidence_directness": "DIRECT",
                "relevance_score": 0.90,
                "key_excerpt": "2026 roadmap for upcoming Chandrayaan-4 sample return mission.",
            },
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.9,
            "relevance": 0.9,
            "agreement": 0.85,
            "quantity": 0.7,
            "calculated_confidence": 0.86,
            "reasoning": "Launch in 2023 verified by ISRO release and Reuters.",
            "supporting_urls": ["https://www.isro.gov.in/mission/chandrayaan3"],
        },
        {
            "stance": "SUPPORTS",
            "reliability": 0.9,
            "relevance": 0.9,
            "agreement": 0.85,
            "quantity": 0.7,
            "calculated_confidence": 0.86,
            "reasoning": "ISRO conducted the mission under India's space programme.",
            "supporting_urls": ["https://www.isro.gov.in/mission/chandrayaan3"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "executive_summary": "Retrieved evidence confirms the 2023 launch by ISRO.",
            "historical_nuance_analysis": "N/A",
            "source_reliability_analysis": "Primary ISRO record and independent Reuters dispatch.",
            "potential_biases": "Minimal bias detected.",
            "limitations": "No opposing evidence retrieved.",
        },
    ]

    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {
            "title": "ISRO Official Mission Page",
            "url": "https://www.isro.gov.in/mission/chandrayaan3",
            "snippet": "ISRO official mission release confirms Chandrayaan-3 launched on July 14, 2023.",
            "published_date": "2023-07-14",
        },
        {
            "title": "Reuters Launch Coverage",
            "url": "https://www.reuters.com/science/chandrayaan3-liftoff-2023",
            "snippet": "Reuters reported Chandrayaan-3 lifted off in 2023 under ISRO.",
            "published_date": "2023-07-14",
        },
        {
            "title": "Chandrayaan-4 2026 Mission Plan",
            "url": "https://www.space.com/chandrayaan-4-2026-plan",
            "snippet": "2026 roadmap for upcoming Chandrayaan-4 sample return mission.",
            "published_date": "2026-01-20",
        },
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

    assert len(report.verifications) == 2
    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal.predicted_label == "pants-fire"
    assert "minimal bias" not in (report.potential_biases or "").lower()
    # 2026 article was calibrated to IRRELEVANT/NEUTRAL, leaving 2 SUPPORTING and 1 NEUTRAL
    assert report.source_audit.supporting_count == 2
    assert report.source_audit.neutral_count == 1
    assert len(report.supporting_evidence) == report.source_audit.supporting_count
    assert len(report.neutral_evidence) == report.source_audit.neutral_count
