"""
TruthLens AI - Phase 6: Confidence Level, Sufficiency & Report Claim Consistency Tests
======================================================================================
Covers:
1. PARTIAL sufficiency with a high raw heuristic score (>= 75%): numeric score stays
   mathematically separate while evidence-qualified level is NOT unqualified HIGH.
2. SUFFICIENT sufficiency with >= 1 verifying primary source yields unqualified HIGH.
3. INSUFFICIENT sufficiency blocks HIGH and preserves separate raw vs capped score.
4. No claim-verifying primary source + ISRO agency identity mentioned without implying
   ISRO primary documentation was retrieved.
5. Broad claims like "all identified sources concur" replaced accurately when neutral,
   contextual, irrelevant, or unclassified sources exist.
6. Possible reporting dependency / syndication never presented as confirmed when
   shared_origin_groups == 0; unsupported "unbiased" / "deliberately misleading" blocked.
7. Canonical audit counts reconcile across Executive Summary, Confidence Audit,
   Calculation Audit, Source Audit, Evidence Matrix, Research Constraints, and Markdown Export.
8. Experimental LIAR LinearSVC signal never affects official verdict or confidence.
"""

from unittest.mock import MagicMock, patch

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
    compute_deterministic_confidence,
)
from frontend.components.presentation import (
    build_markdown_dossier,
    render_confidence_assessment_card,
    render_source_reliability_card,
    render_verdict_card,
)


def _secondary_corroboration_pool(count: int = 3):
    domains_and_snippets = [
        ("reuters.com", "Chandrayaan-3 launched from Sriharikota on July 14, 2023 aboard LVM3."),
        ("bbc.com", "Spacecraft lifted off from eastern launchpad in July 2023 toward lunar transfer orbit."),
        ("thehindu.com", "Launch telemetry confirmed clean stage separation following afternoon liftoff in 2023."),
        ("indianexpress.com", "Engineers monitored nominal orbital injection minutes after launch in July 2023."),
    ]
    return [
        {
            "title": f"Launch Report {i}",
            "url": f"https://www.{dom}/science/c3-{i}",
            "snippet": snip,
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        }
        for i, (dom, snip) in enumerate(domains_and_snippets[:count])
    ]


def test_partial_sufficiency_with_high_raw_score_is_not_unqualified_high():
    # 3 confirmed high-credibility supporting secondary groups, 0 primary sources -> high raw score (>=75%), PARTIAL sufficiency
    sources = _secondary_corroboration_pool(3)
    analyzed = analyze_sources_and_independence(sources)
    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])

    assert analyzed["audit"]["primary_sources_count"] == 0
    assert conf["raw_heuristic_score"] >= 0.75
    assert conf["calculated_score"] == conf["raw_heuristic_score"]
    assert conf["sufficiency_status"] == "PARTIAL"
    assert conf["qualitative_level"] != "HIGH"
    assert conf["qualitative_level"] == "MODERATE"
    assert "PARTIAL" in conf["qualified_confidence_label"]


def test_sufficient_with_verifying_primary_source_achieves_unqualified_high():
    sources = [
        {
            "title": "ISRO Official Launch Release",
            "url": "https://www.isro.gov.in/Chandrayaan3_Launch_Release.html",
            "snippet": "Official ISRO press release confirming LVM3-M4 successfully launched Chandrayaan-3 on July 14, 2023.",
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.95,
            "evidence_directness": "DIRECT",
        }
    ] + _secondary_corroboration_pool(2)

    analyzed = analyze_sources_and_independence(sources)
    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])

    assert analyzed["audit"]["primary_verifying_count"] == 1
    assert conf["raw_heuristic_score"] >= 0.75
    assert conf["sufficiency_status"] == "SUFFICIENT"
    assert conf["qualitative_level"] == "HIGH"
    assert "HIGH (SUFFICIENT EVIDENCE" in conf["qualified_confidence_label"]


def test_insufficient_case_blocks_high_and_keeps_raw_score_separate():
    sources = [
        {
            "title": "Background Mission History",
            "url": "https://www.reuters.com/science/lunar-overview",
            "snippet": "Editorial retrospective reviewing decades of robotic lunar exploration.",
            "published_date": "2023-08-01",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.45,
            "evidence_directness": "CONTEXT",
        },
        {
            "title": "Unverified Blog",
            "url": "https://unknown-site.example.org/note",
            "snippet": "Space enthusiasts discussed moon exploration milestones in commentary.",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.40,
            "evidence_directness": "CONTEXT",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])

    assert conf["sufficiency_status"] == "INSUFFICIENT"
    assert conf["qualitative_level"] == "LOW"
    assert conf["calculated_score"] <= 0.42
    assert "INSUFFICIENT" in conf["qualified_confidence_label"]


def test_isro_agency_identity_distinguished_from_primary_document_and_neutral_not_concurring(mock_gemini_client):
    mock_gemini_client.generate_json.return_value = {
        "verdict": "VERIFIED TRUE",
        "executive_summary": (
            "ISRO documentation confirms that the Indian Space Research Organisation launched Chandrayaan-3 in 2023. "
            "All identified sources concur that the July liftoff succeeded."
        ),
        "historical_nuance_analysis": "ISRO conducted the launch in 2023 according to retrieved news reports.",
        "source_reliability_analysis": "Confirmed by official ISRO records across 3 sources.",
        "potential_biases": "Source pool is unbiased and reflects syndication from an initial ISRO press release.",
        "limitations": "No official primary source was retrieved.",
    }

    evidence = [
        EvidenceItem(
            title="Reuters Launch Report",
            url="https://www.reuters.com/science/c3-launch",
            snippet="ISRO launched Chandrayaan-3 on July 14, 2023 from Sriharikota.",
            domain="reuters.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.90,
            evidence_directness="DIRECT",
            published_date="2023-07-14",
        ),
        EvidenceItem(
            title="BBC Launch Dispatch",
            url="https://www.bbc.com/news/c3-launch",
            snippet="Liftoff occurred in July 2023 aboard LVM3 rocket.",
            domain="bbc.com",
            is_trusted_domain=True,
            stance_tag="SUPPORTING",
            relevance_score=0.88,
            evidence_directness="DIRECT",
            published_date="2023-07-14",
        ),
        EvidenceItem(
            title="Vedantu Launch Date Announcement",
            url="https://www.vedantu.com/c3-date",
            snippet="Summary of ISRO's announcement of the launch date for Chandrayaan-3.",
            domain="vedantu.com",
            is_trusted_domain=False,
            stance_tag="NEUTRAL",
            relevance_score=0.45,
            evidence_directness="CONTEXT",
            published_date="2023-07-06",
        ),
    ]

    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(raw_claim="The Indian government launched Chandrayaan-3 in 2023.")
    report = agent.generate_report(
        raw_claim=state.raw_claim,
        subclaims=[SubClaim(id="C1", statement="ISRO launched Chandrayaan-3 in 2023.")],
        evidence=evidence,
        verifications=[
            SubClaimVerification(
                subclaim_id="C1",
                subclaim_statement="ISRO launched Chandrayaan-3 in 2023.",
                stance="SUPPORTS",
                confidence_score=0.75,
                reasoning="Corroborated by independent news dispatches citing ISRO as launch agency.",
                supporting_urls=[evidence[0].url, evidence[1].url],
            )
        ],
        state=state,
    )

    exec_low = report.executive_summary.lower()
    assert "isro documentation confirms" not in exec_low
    assert "all identified sources concur" not in exec_low
    assert "2 of 3 unique retrieved source(s) support this finding" in exec_low
    # Responsible agency attribution in historical nuance stays intact
    assert "isro" in (report.historical_nuance_analysis or "").lower()
    assert "official isro records" not in (report.source_reliability_analysis or "").lower()


def test_possible_syndication_not_confirmed_and_no_unbiased_claims(mock_gemini_client):
    cleaned_speculation = ReportAgent._sanitize_bias_text(
        "Multiple outlets reflect syndication from an initial ISRO press release or social media update.",
        shared_origin_groups=0,
    )
    assert "confirmed syndication" not in cleaned_speculation.lower()
    assert "possible, unconfirmed reporting dependency" in cleaned_speculation.lower()
    assert "0 confirmed shared-origin groups" in cleaned_speculation.lower()

    cleaned_unbiased = ReportAgent._sanitize_bias_text(
        "The retrieved source pool is completely unbiased and contains no deliberately misleading claims.",
        shared_origin_groups=0,
    )
    assert "is completely unbiased" not in cleaned_unbiased.lower()
    assert "deliberately misleading" not in cleaned_unbiased.lower()


def test_canonical_audit_consistency_across_all_sections_and_markdown_export(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [
            {"id": "C1", "statement": "Chandrayaan-3 launched in 2023.", "entities": ["Chandrayaan-3", "ISRO"], "search_queries": ["Chandrayaan-3 official release"]},
        ],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "Chandrayaan-3 launched on July 14, 2023 aboard LVM3."},
            {"source_index": 1, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.88, "key_excerpt": "Spacecraft lifted off in July 2023 toward the Moon."},
            {"source_index": 2, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.86, "key_excerpt": "Launch telemetry confirmed clean stage separation on July 14, 2023."},
            {"source_index": 3, "stance_tag": "NEUTRAL", "evidence_directness": "CONTEXT", "relevance_score": 0.45, "key_excerpt": "ISRO announced the launch date ahead of mission preparations."},
            {"source_index": 4, "stance_tag": "NEUTRAL", "evidence_directness": "CONTEXT", "relevance_score": 0.40, "key_excerpt": "Local astronomy club hosted a public skywatch event."},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.78,
            "relevance": 0.88,
            "agreement": 0.80,
            "quantity": 0.65,
            "calculated_confidence": 0.79,
            "reasoning": "Three independent secondary news outlets confirm the 2023 launch.",
            "supporting_urls": ["https://www.reuters.com/science/c3", "https://www.bbc.com/news/c3", "https://www.thehindu.com/sci-tech/c3"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "executive_summary": "Secondary news dispatches confirm the 2023 launch conducted by ISRO.",
            "historical_nuance_analysis": "Launch initiated lunar cruise phase in July 2023.",
            "source_reliability_analysis": "3 confirmed supporting secondary outlets plus 2 neutral/context items.",
            "potential_biases": "Possible reporting dependency on institutional launch announcements.",
            "limitations": "No official primary document retrieved.",
        },
    ]

    mock_search = MagicMock()
    mock_search.max_results = 6
    mock_search.search.return_value = [
        {"title": "Reuters Launch", "url": "https://www.reuters.com/science/c3", "snippet": "Chandrayaan-3 launched on July 14, 2023 aboard LVM3.", "published_date": "2023-07-14"},
        {"title": "Reuters Duplicate", "url": "https://www.reuters.com/science/c3?utm_source=x", "snippet": "Chandrayaan-3 launched on July 14, 2023 aboard LVM3.", "published_date": "2023-07-14"},
        {"title": "BBC Dispatch", "url": "https://www.bbc.com/news/c3", "snippet": "Spacecraft lifted off in July 2023 toward the Moon.", "published_date": "2023-07-14"},
        {"title": "The Hindu Report", "url": "https://www.thehindu.com/sci-tech/c3", "snippet": "Launch telemetry confirmed clean stage separation on July 14, 2023.", "published_date": "2023-07-14"},
        {"title": "Vedantu Launch Announcement", "url": "https://www.vedantu.com/c3-ann", "snippet": "ISRO announced the launch date ahead of mission preparations.", "published_date": "2023-07-06"},
        {"title": "Local Club Post", "url": "https://astronomy-club.example.org/watch", "snippet": "Local astronomy club hosted a public skywatch event."},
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

    audit = report.source_audit
    assess = report.confidence_assessment

    # Exact audit reconciliations
    assert audit.total_retrieved == 6
    assert audit.duplicate_count == 1
    assert audit.unique_sources == 5
    assert (
        audit.primary_sources_count
        + audit.secondary_sources_count
        + audit.unclassified_sources_count
        == audit.unique_sources
    )
    assert audit.supporting_count + audit.opposing_count + audit.neutral_count == audit.unique_sources
    assert audit.confirmed_supporting_groups == 3
    assert audit.uncertain_independence_count == 1
    assert len(report.supporting_evidence) == audit.supporting_count
    assert len(report.opposing_evidence) == audit.opposing_count
    assert len(report.neutral_evidence) == audit.neutral_count

    # PARTIAL + high raw heuristic score policy
    assert assess.raw_heuristic_score >= 0.75
    assert assess.sufficiency_status == "PARTIAL"
    assert assess.qualitative_level == "MODERATE"

    # Markdown Export consistency & ML isolation
    md = build_markdown_dossier(report)
    assert f"**Raw Heuristic Factor Score:** {int(assess.raw_heuristic_score * 100)}%" in md
    assert "**Sufficiency Status:** PARTIAL" in md
    assert "**Unique Sources:** 5" in md
    assert f"**Primary / Secondary / Unclassified:** {audit.primary_sources_count} / {audit.secondary_sources_count} / {audit.unclassified_sources_count}" in md
    assert "**Supporting / Opposing / Neutral-Context-Irrelevant:** 3 / 0 / 2" in md
    assert "**Confirmed Independent Groups:** 4 (3 supporting, 0 opposing)" in md
    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal.predicted_label == "pants-fire"

    with patch("streamlit.markdown") as mock_md:
        render_verdict_card(
            report.verdict,
            report.confidence_score,
            assess.qualitative_level,
            assess.sufficiency_status,
            assess.raw_heuristic_score,
        )
        verdict_html = mock_md.call_args[0][0]
        assert "SUFFICIENCY: PARTIAL" in verdict_html

        render_confidence_assessment_card(assess, report.confidence_score)
        conf_html = mock_md.call_args[0][0]
        assert f"RAW SCORE: {int(assess.raw_heuristic_score * 100)}%" in conf_html
        assert "QUALIFIED LEVEL: MODERATE" in conf_html

        render_source_reliability_card(report.source_reliability_analysis, report.evidence_sources, audit)
        src_html = mock_md.call_args[0][0]
        assert "Unique: <strong style=\"color: #F5F5F5;\">5</strong>" in src_html
        assert "Sup. / Opp. / Neut.: <strong style=\"color: #F5F5F5;\">3 / 0 / 2</strong>" in src_html
