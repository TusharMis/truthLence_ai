"""
TruthLens AI - Phase 5: Evidence Classification & Confidence Audit Regression Tests
=================================================================================
Covers:
1. Explicit retrospective launch statements (BOOM Live, eoPortal, Wikipedia, Testbook)
   remain DIRECT even when landing is also mentioned in the excerpt.
2. Scheduled/announced launch dates (Vedantu announcement excerpt) are NEUTRAL/CONTEXT
   unless the excerpt itself confirms launch execution occurred.
3. Publisher credibility remains separate from evidence directness.
4. Primary + Secondary + Unclassified == Unique sources invariant (e.g. 0 + 12 + 9 = 21).
5. Official institutional sources discussing collaboration (e.g. ISRO collaboration page)
   do not count as primary verification of the launch event.
6. Neutral/context evidence does not inflate agreement.
7. Uncertain groups and duplicates do not inflate independent agreement; supporting vs
   opposing confirmed group counts are tracked and disclosed transparently.
8. Confidence & sufficiency recalculate after evidence reclassification; zero primary sources
   are not automatic failure, repetitive limitations and unsupported no-propaganda claims
   are removed, and canonical audit numbers match across all dossier sections.
9. ML supplementary signal never affects final verdict or confidence.
"""

from unittest.mock import MagicMock, patch

from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.orchestrator import AgentOrchestrator
from backend.agents.report_agent import ReportAgent
from backend.core.models import (
    EvidenceItem,
    FactCheckState,
    SourceAuditSummary,
    SubClaim,
    SubClaimVerification,
)
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    assess_source_credibility,
    calibrate_claim_evidence_relevance,
    compute_deterministic_confidence,
)
from frontend.components.presentation import render_source_reliability_card


def test_retrospective_launch_statements_are_direct_even_with_landing_mention():
    claim = "The Indian government launched Chandrayaan-3 in 2023."

    boom = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Fact Check: Chandrayaan-3 mission overview — BOOM Live",
        snippet="ISRO launched Chandrayaan-3 on July 14, 2023, and the lander touched down near the lunar south pole on August 23, 2023.",
        stance_tag="SUPPORTING",
        directness="INDIRECT",
        llm_relevance_score=0.65,
    )
    eoportal = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 — eoPortal",
        snippet="Chandrayaan-3 launched on July 14, 2023 from Sriharikota and achieved a soft landing on August 23, 2023.",
        stance_tag="SUPPORTING",
        directness="INDIRECT",
        llm_relevance_score=0.65,
    )
    wikipedia = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 — Wikipedia",
        snippet="Launch date: July 14, 2023. Operator: ISRO. Rocket: LVM3-M4. Landing date: August 23, 2023.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.90,
    )
    testbook = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 Notes — Testbook",
        snippet="Chandrayaan-3 was launched on July 14, 2023 aboard LVM3 from Satish Dhawan Space Centre.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.88,
    )

    for res in (boom, eoportal, wikipedia, testbook):
        assert res["stance_tag"] == "SUPPORTING"
        assert res["evidence_directness"] == "DIRECT"
        assert res["relevance_score"] >= 0.80


def test_scheduled_launch_announcement_vedantu_is_neutral_context():
    claim = "The Indian government launched Chandrayaan-3 in 2023."

    vedantu_announcement = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 Launch Date Update — Vedantu",
        snippet="Excerpt reports ISRO's announcement of the launch date for Chandrayaan-3 on July 14, 2023.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.90,
    )
    assert vedantu_announcement["stance_tag"] == "NEUTRAL"
    assert vedantu_announcement["evidence_directness"] == "CONTEXT"
    assert vedantu_announcement["relevance_score"] <= 0.45

    vedantu_confirmed = calibrate_claim_evidence_relevance(
        claim=claim,
        title="Chandrayaan-3 Overview — Vedantu",
        snippet="Chandrayaan-3 was launched on July 14, 2023 from Sriharikota by ISRO.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.85,
    )
    assert vedantu_confirmed["stance_tag"] == "SUPPORTING"
    assert vedantu_confirmed["evidence_directness"] == "DIRECT"


def test_publisher_credibility_and_directness_remain_separate():
    claim = "The Indian government launched Chandrayaan-3 in 2023."
    cred = assess_source_credibility(
        url="https://www.reuters.com/science/chandrayaan-roadmap-2026",
        title="ISRO outlines Chandrayaan-4 2026 roadmap",
        snippet="Future sample return mission planned for 2026.",
        published_date="2026-01-15",
    )
    rel = calibrate_claim_evidence_relevance(
        claim=claim,
        title="ISRO outlines Chandrayaan-4 2026 roadmap",
        snippet="Future sample return mission planned for 2026.",
        stance_tag="SUPPORTING",
        directness="DIRECT",
        llm_relevance_score=0.80,
        published_date="2026-01-15",
    )
    assert cred["credibility_score"] >= 70
    assert rel["evidence_directness"] == "IRRELEVANT"
    assert rel["stance_tag"] == "NEUTRAL"


def test_primary_secondary_unclassified_sum_equals_unique_sources():
    known_domains = [
        "reuters.com", "bbc.com", "nytimes.com", "thehindu.com", "indianexpress.com",
        "cnbctv18.com", "timesofindia.indiatimes.com", "thefederal.com",
        "thenewsminute.com", "space.com", "eoportal.org", "en.wikipedia.org",
    ]
    known_topics = [
        "Rocket ignition sequence initiated from Sriharikota launch complex during afternoon window.",
        "Orbital insertion burns raised spacecraft apogee cleanly over multiple earth revolutions.",
        "Propulsion module carried experimental spectro-polarimetry instruments toward lunar orbit.",
        "Deep space antenna stations tracked carrier signals across continental receiving arrays.",
        "Flight computers executed autonomous hazard avoidance checks prior to descent initiation.",
        "Thermal blankets insulated onboard battery modules against extreme vacuum temperature swings.",
        "Mission directors briefed parliament regarding domestic aerospace supplier participation rates.",
        "Solar arrays generated rated electrical output throughout trans-lunar cruise trajectory.",
        "Spectrometer sensors cataloged surface elemental signatures across southern highland craters.",
        "European and Australian ground dishes assisted telemetry relay during critical orbit maneuvers.",
        "Navigation star trackers maintained attitude reference accuracy during thruster firings.",
        "Technical monograph documented structural mass budget and fairing separation acoustics.",
    ]
    unclassified_topics = [
        "Regional university physics club organized telescope viewing sessions for high school students.",
        "Municipal science museum opened an interactive orbital mechanics exhibit downtown.",
        "State polytechnic workshop trained technicians in cleanroom harness soldering standards.",
        "Coastal planetarium hosted public lectures examining rocket nozzle cooling materials.",
        "High school robotics teams simulated rover suspension kinematics using open datasets.",
        "Provincial library archive curated historical rocketry photographs from coastal test ranges.",
        "Engineering alumni newsletter interviewed propulsion metallurgists about alloy fatigue tests.",
        "Independent podcast episode analyzed deep space dish scheduling across time zones.",
        "Vocational training institute published CAD manuals covering satellite structural brackets.",
    ]
    sources = [
        {
            "title": f"News Dispatch {i}: {known_topics[i][:32]}",
            "url": f"https://www.{d}/c3-{i}",
            "snippet": known_topics[i],
            "published_date": f"2023-07-{14 + (i % 10):02d}",
        }
        for i, d in enumerate(known_domains)
    ] + [
        {
            "title": f"Unclassified Note {j}: {unclassified_topics[j][:28]}",
            "url": f"https://regional-portal-{j}.example.org/entry-{j}",
            "snippet": unclassified_topics[j],
        }
        for j in range(9)
    ]

    analyzed = analyze_sources_and_independence(sources)
    audit = analyzed["audit"]
    assert audit["unique_sources"] == 21
    assert audit["primary_sources_count"] == 0
    assert audit["secondary_sources_count"] == 12
    assert audit["unclassified_sources_count"] == 9
    assert (
        audit["primary_sources_count"]
        + audit["secondary_sources_count"]
        + audit["unclassified_sources_count"]
        == audit["unique_sources"]
    )

    audit_model = SourceAuditSummary(**audit, supporting_count=12, opposing_count=0, neutral_count=9)
    with patch("streamlit.markdown") as mock_md:
        render_source_reliability_card(None, [], audit_model)
        html_out = mock_md.call_args[0][0]
        assert "Primary / Sec. / Uncl.: <strong style=\"color: #F5F5F5;\">0 / 12 / 9</strong>" in html_out


def test_isro_collaboration_article_not_counted_as_primary_launch_verification(mock_gemini_client):
    claim = "The Indian government launched Chandrayaan-3 in 2023."
    mock_gemini_client.generate_json.return_value = [
        {
            "source_index": 0,
            "stance_tag": "SUPPORTING",
            "evidence_directness": "DIRECT",
            "relevance_score": 0.90,
            "relevance_explanation": "Official ISRO mission page.",
            "key_excerpt": "Official release on ISRO bilateral mission collaboration for deep space ground support.",
        }
    ]
    raw_results = [
        {
            "title": "ISRO and Partner Agencies Announce Mission Collaboration",
            "url": "https://www.isro.gov.in/mission_collaboration.html",
            "snippet": "Official release on ISRO bilateral mission collaboration for deep space ground support.",
            "published_date": "2023-06-10",
        }
    ]

    agent = EvidenceAgent(mock_gemini_client)
    state = FactCheckState(raw_claim=claim)
    items = agent.evaluate_evidence(claim, [], raw_results, state)

    assert len(items) == 1
    assert "Official Institutional" in (items[0].publisher_identity or "")
    assert items[0].credibility_score >= 80
    assert items[0].stance_tag == "NEUTRAL"
    assert items[0].evidence_directness == "CONTEXT"
    assert items[0].source_tier == "SECONDARY"
    assert state.source_audit.primary_sources_count == 0
    assert state.source_audit.primary_verifying_count == 0
    assert state.source_audit.missing_primary_source is True


def test_neutral_context_and_uncertain_duplicates_do_not_inflate_agreement():
    neutral_titles = [
        "Space Program Budget Review",
        "Cryogenic Engine Metallurgy History",
        "Orbital Debris Tracking Protocols",
        "Deep Space Dish Network Calibration",
    ]
    neutral_snippets = [
        "Parliamentary committee reviewed multi-year aerospace capital expenditure estimates.",
        "Engineers refined turbopump blade alloys across three decades of domestic propulsion.",
        "Radar observatories monitor inactive upper stages across equatorial transfer belts.",
        "Parabolic antennas undergo atomic clock synchronization before interplanetary windows.",
    ]
    uncertain_titles = [
        "Coastal Observatory Watching Rocket Plume",
        "Amateur Radio Enthusiasts Log Beacon",
        "Independent Aviation Spotter Forum Notes",
    ]
    uncertain_snippets = [
        "Night sky photographers captured high-altitude exhaust trails above eastern coastline.",
        "Shortwave hobbyists decoded carrier frequency Doppler shifts during ascent pass.",
        "Maritime notice boards logged temporary airspace clearance advisories east of Sriharikota.",
    ]
    # 1 confirmed supporting + 4 neutral/context + 3 uncertain supporting + 3 duplicates
    items = [
        {
            "title": "Reuters launch report",
            "url": "https://www.reuters.com/science/c3-launch",
            "snippet": "Chandrayaan-3 launched on July 14, 2023 from Sriharikota.",
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        },
    ] + [
        {
            "title": "Reuters launch report copy",
            "url": f"https://www.reuters.com/science/c3-launch?utm_source=copy{i}",
            "snippet": "Chandrayaan-3 launched on July 14, 2023 from Sriharikota.",
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        }
        for i in range(3)
    ] + [
        {
            "title": neutral_titles[k],
            "url": f"https://www.{dom}/context-{k}",
            "snippet": neutral_snippets[k],
            "published_date": "2023-08-01",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.45,
            "evidence_directness": "CONTEXT",
        }
        for k, dom in enumerate(("bbc.com", "thehindu.com", "nytimes.com", "space.com"))
    ] + [
        {
            "title": uncertain_titles[u],
            "url": f"https://unknown-blog-{u}.example.net/post-{u}",
            "snippet": uncertain_snippets[u],
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.60,
            "evidence_directness": "INDIRECT",
        }
        for u in range(3)
    ]

    analyzed = analyze_sources_and_independence(items)
    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])

    # 1 confirmed group + 3 uncertain sources must NOT jump to 95% agreement or HIGH confidence
    assert conf["confirmed_supporting_groups"] == 1
    assert conf["confirmed_opposing_groups"] == 0
    assert conf["consensus_agreement_score"] < 0.60
    assert conf["qualitative_level"] != "HIGH"
    assert "0.35x" in conf["score_explanation"]
    assert "4 neutral/context/irrelevant" in conf["score_explanation"]


def test_confidence_recalculates_when_evidence_reclassified():
    base_sources = [
        {
            "title": "Reuters Dispatch",
            "url": "https://www.reuters.com/science/c3-launch",
            "snippet": "Chandrayaan-3 launched on July 14, 2023.",
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "BBC Dispatch",
            "url": "https://www.bbc.com/news/c3-launch",
            "snippet": "Spacecraft lifted off in July 2023.",
            "published_date": "2023-07-14",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.88,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "Vedantu Launch Announcement",
            "url": "https://www.vedantu.com/c3-launch-date",
            "snippet": "ISRO announced the launch date of Chandrayaan-3 as July 14, 2023.",
            "published_date": "2023-07-06",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        },
    ]

    analyzed_before = analyze_sources_and_independence(base_sources)
    conf_before = compute_deterministic_confidence(analyzed_before["items"], audit=analyzed_before["audit"])

    # Reclassify Vedantu deterministically as NEUTRAL/CONTEXT
    vedantu_cal = calibrate_claim_evidence_relevance(
        claim="The Indian government launched Chandrayaan-3 in 2023.",
        title=base_sources[2]["title"],
        snippet=base_sources[2]["snippet"],
        stance_tag=base_sources[2]["stance_tag"],
        directness=base_sources[2]["evidence_directness"],
        llm_relevance_score=base_sources[2]["relevance_score"],
    )
    reclassified = [dict(s) for s in base_sources]
    reclassified[2]["stance_tag"] = vedantu_cal["stance_tag"]
    reclassified[2]["evidence_directness"] = vedantu_cal["evidence_directness"]
    reclassified[2]["relevance_score"] = vedantu_cal["relevance_score"]

    analyzed_after = analyze_sources_and_independence(reclassified)
    conf_after = compute_deterministic_confidence(analyzed_after["items"], audit=analyzed_after["audit"])

    assert conf_before["confirmed_supporting_groups"] == 3
    assert conf_after["confirmed_supporting_groups"] == 2
    assert conf_after["consensus_agreement_score"] < conf_before["consensus_agreement_score"]
    assert conf_after["calculated_score"] < conf_before["calculated_score"]
    assert conf_after["sufficiency_status"] == "PARTIAL"


def test_report_consistency_no_propaganda_guard_and_ml_isolation(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [
            {
                "id": "C1",
                "statement": "Chandrayaan-3 launched in July 2023.",
                "entities": ["Chandrayaan-3", "ISRO"],
                "search_queries": ["ISRO Chandrayaan-3 official release"],
            }
        ],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "Chandrayaan-3 was launched on July 14, 2023 and landed in August."},
            {"source_index": 1, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.88, "key_excerpt": "Chandrayaan-3 launched on July 14, 2023."},
            {"source_index": 2, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "ISRO announced the launch date of Chandrayaan-3 as July 14, 2023."},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.80,
            "relevance": 0.85,
            "agreement": 0.70,
            "quantity": 0.40,
            "calculated_confidence": 0.70,
            "reasoning": "Corroborated by retrospective secondary news and specialist sources.",
            "supporting_urls": [
                "https://www.boomlive.in/fact-check/chandrayaan-3-launch",
                "https://www.eoportal.org/satellite-missions/chandrayaan-3",
            ],
        },
        {
            "verdict": "VERIFIED TRUE",
            "executive_summary": "Secondary sources confirm launch; primary-source verification was not obtained.",
            "historical_nuance_analysis": "Launch occurred prior to landing.",
            "source_reliability_analysis": "2 confirming secondary outlets and 1 announcement context item.",
            "potential_biases": "There is no evidence of propaganda or deliberate misinformation.",
            "limitations": "No official primary source was retrieved. No opposing evidence found in the retrieved sources.",
        },
    ]

    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {
            "title": "BOOM Live Launch Verification",
            "url": "https://www.boomlive.in/fact-check/chandrayaan-3-launch",
            "snippet": "Fact-check investigation confirmed Chandrayaan-3 was launched on July 14, 2023 prior to its August south pole landing.",
            "published_date": "2023-08-24",
        },
        {
            "title": "eoPortal Aerospace Directory Mission Record",
            "url": "https://www.eoportal.org/satellite-missions/chandrayaan-3",
            "snippet": "LVM3-M4 rocket lifted off from Satish Dhawan Space Centre carrying the propulsion and lander modules on July 14, 2023.",
            "published_date": "2023-08-25",
        },
        {
            "title": "Vedantu Exam Preparation Update",
            "url": "https://www.vedantu.com/c3-launch-date",
            "snippet": "Ahead of summer examinations, Vedantu summarized ISRO's announcement of the launch date as July 14, 2023.",
            "published_date": "2023-07-06",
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
        "disclaimer": "Experimental baseline signal only.",
        "error": None,
    }

    with patch("backend.agents.orchestrator.predict_claim_signal", return_value=forced_ml):
        orchestrator = AgentOrchestrator(gemini_client=mock_gemini_client, search_engine=mock_search)
        report = orchestrator.run_investigation("The Indian government launched Chandrayaan-3 in 2023.")

    assert report.source_audit.unique_sources == 3
    assert (
        report.source_audit.primary_sources_count
        + report.source_audit.secondary_sources_count
        + report.source_audit.unclassified_sources_count
        == report.source_audit.unique_sources
    )
    assert report.source_audit.supporting_count == 2
    assert report.source_audit.neutral_count == 1
    assert report.source_audit.confirmed_supporting_groups == 2
    assert report.confidence_assessment.sufficiency_status == "PARTIAL"
    assert "no propaganda" not in (report.potential_biases or "").lower()
    assert "deliberate misinformation" not in (report.potential_biases or "").lower()
    assert "primary-source verification" not in report.executive_summary.lower()
    assert report.limitations.lower().count("no opposing evidence") == 1
    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal.predicted_label == "pants-fire"
