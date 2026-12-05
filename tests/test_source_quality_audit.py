"""
TruthLens AI - Targeted Source Quality & Confidence Engine Audit Regression Tests
=================================================================================
Covers all 14 audit requirements:
1. Independent articles mentioning the same institution (e.g. ISRO) are NOT grouped.
2. Explicit Reuters/AP/PTI syndicated reports ARE grouped.
3. Distinct articles from the same domain remain distinct evidence groups.
4. Exact URL duplicates map to the matched original item's group.
5. Near-duplicate sources map to the matched original item's group (never index 0).
6. Uncertain sources do not receive full independent-agreement weight.
7. Duplicate sources do not inflate agreement or quantity.
8. Conflicting support and opposition reduce confidence.
9. Zero directional evidence cannot produce HIGH confidence.
10. Missing metadata does not crash analysis or confidence scoring.
11. All 7 requested domains receive sensible categories (+ .gov/journal non-primary check).
12. Directness alone does not inflate relevance (and missing relevance != 1.0).
13. Existing ML integration remains isolated.
14. Existing four-agent pipeline remains intact.
"""

from unittest.mock import MagicMock, patch
import pytest

from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.orchestrator import AgentOrchestrator
from backend.core.models import EvidenceItem, FactCheckState
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    assess_source_credibility,
    compute_deterministic_confidence,
)


def test_01_independent_articles_mentioning_isro_not_grouped():
    sources = [
        {
            "title": "India's lunar rover completes traverse experiment",
            "url": "https://www.bbc.com/news/science-environment-101",
            "snippet": "ISRO engineers confirmed the rover traversed 100 meters on the lunar surface.",
            "published_date": "2023-09-02",
        },
        {
            "title": "South pole mission returns new thermal readings",
            "url": "https://www.nytimes.com/2023/09/03/science/moon-thermal.html",
            "snippet": "According to Indian Space Research Organisation scientists, surface temperatures varied sharply.",
            "published_date": "2023-09-03",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]
    audit = analyzed["audit"]

    assert items[0]["independence_group_id"] != items[1]["independence_group_id"]
    assert items[0]["independence_status"] == "INDEPENDENT"
    assert items[1]["independence_status"] == "INDEPENDENT"
    assert audit["confirmed_independent_groups"] == 2
    assert audit["shared_origin_groups"] == 0


def test_02_explicit_syndicated_reports_grouped():
    sources = [
        {
            "title": "Global shipping delays ease in Q3",
            "url": "https://www.timesofindia.indiatimes.com/business/shipping-q3",
            "snippet": "Container transit times declined by 11% in September (PTI).",
            "published_date": "2025-10-01",
        },
        {
            "title": "Shipping transit times drop in September",
            "url": "https://www.cnbctv18.com/economy/shipping-transit-drop",
            "snippet": "According to PTI, maritime container congestion improved across major ports.",
            "published_date": "2025-10-01",
        },
        {
            "title": "Central bank signals steady policy",
            "url": "https://www.thehindu.com/business/policy-steady",
            "snippet": "Monetary panel held rates unchanged (via Reuters).",
            "published_date": "2025-10-02",
        },
        {
            "title": "Rate decision leaves yields flat",
            "url": "https://www.indianexpress.com/article/business/rate-yields",
            "snippet": "Reuters reported benchmark yields stayed flat after the policy pause.",
            "published_date": "2025-10-02",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]

    assert items[0]["independence_group_id"] == items[1]["independence_group_id"]
    assert items[0]["independence_status"] == "SHARED_ORIGIN"
    assert items[1]["independence_status"] == "SHARED_ORIGIN"
    assert "PTI" in items[1]["grouping_reason"]

    assert items[2]["independence_group_id"] == items[3]["independence_group_id"]
    assert items[2]["independence_status"] == "SHARED_ORIGIN"
    assert items[3]["independence_status"] == "SHARED_ORIGIN"
    assert items[0]["independence_group_id"] != items[2]["independence_group_id"]


def test_03_same_domain_distinct_articles_remain_distinct_groups():
    sources = [
        {
            "title": "Parliament passes renewable grid modernization bill",
            "url": "https://www.thehindu.com/news/national/grid-bill-passed",
            "snippet": "Lawmakers approved new interstate transmission funding on Monday.",
            "published_date": "2025-05-10",
        },
        {
            "title": "Monsoon rainfall index reaches seasonal average across southern states",
            "url": "https://www.thehindu.com/sci-tech/energy-and-environment/monsoon-index",
            "snippet": "Meteorological stations recorded normal cumulative precipitation across five basins.",
            "published_date": "2025-07-18",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]
    audit = analyzed["audit"]

    assert items[0]["is_duplicate"] is False
    assert items[1]["is_duplicate"] is False
    assert items[0]["independence_group_id"] != items[1]["independence_group_id"]
    assert items[0]["independence_status"] == "INDEPENDENT"
    assert items[1]["independence_status"] == "INDEPENDENT"
    assert items[0]["publisher_context"] is not None
    assert "thehindu.com" in items[0]["publisher_context"]
    assert audit["confirmed_independent_groups"] == 2


def test_04_exact_url_duplicates_map_to_matched_original_group():
    sources = [
        {
            "title": "First distinct topic article",
            "url": "https://www.bbc.com/news/topic-one",
            "snippet": "Completely separate article about ocean currents.",
            "published_date": "2025-01-01",
        },
        {
            "title": "Second distinct topic article",
            "url": "https://www.theguardian.com/science/topic-two?utm_source=rss",
            "snippet": "Archaeologists uncovered bronze tools in northern excavation site.",
            "published_date": "2025-01-02",
        },
        {
            "title": "Second distinct topic article (tracked copy)",
            "url": "https://theguardian.com/science/topic-two/?fbclid=xyz999",
            "snippet": "Tracked copy of the Guardian excavation story.",
            "published_date": "2025-01-02",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]

    assert items[2]["is_duplicate"] is True
    assert items[2]["independence_group_id"] == items[1]["independence_group_id"]
    assert items[2]["independence_group_id"] != items[0]["independence_group_id"]


def test_05_near_duplicate_maps_to_matched_original_not_index_zero():
    sources = [
        {
            "title": "Unrelated astronomy discovery at index zero",
            "url": "https://www.nasa.gov/mission/exoplanet-alpha",
            "snippet": "Telescope spectroscopy detected atmospheric water vapor on a distant exoplanet.",
            "published_date": "2025-02-01",
        },
        {
            "title": "Unrelated agriculture report at index one",
            "url": "https://www.reuters.com/markets/wheat-harvest",
            "snippet": "Global wheat harvests exceeded early seasonal forecasts across exporting regions.",
            "published_date": "2025-02-02",
        },
        {
            "title": "National highway corridor opens four new expressway lanes",
            "url": "https://www.timesofindia.indiatimes.com/city/highway-corridor",
            "snippet": "Transport authorities inaugurated four new expressway lanes reducing commute times by thirty minutes.",
            "published_date": "2025-02-03",
        },
        {
            # Near-duplicate of index 2, NOT index 0!
            "title": "National highway corridor opens four new expressway lanes - MSN",
            "url": "https://www.msn.com/en-in/news/highway-corridor-reprint",
            "snippet": "Transport authorities inaugurated four new expressway lanes reducing commute times by thirty minutes.",
            "published_date": "2025-02-03",
        },
    ]
    analyzed = analyze_sources_and_independence(sources)
    items = analyzed["items"]

    assert items[3]["is_duplicate"] is True
    assert items[3]["independence_group_id"] == items[2]["independence_group_id"]
    assert items[3]["independence_group_id"] != items[0]["independence_group_id"]
    assert items[3]["duplicate_of"] == items[2]["url"]


def test_06_uncertain_sources_do_not_get_full_independent_weight():
    distinct_titles = [
        "Regional budget figures discussed on forum",
        "Municipal solar grid proposal commentary",
        "Public transit fare adjustment analysis",
        "Local hospital staffing update note",
    ]
    distinct_snippets = [
        "Quarterly tax receipts rose modestly across coastal districts according to posted notes.",
        "Solar microgrid batteries stored surplus afternoon electricity in pilot neighborhoods.",
        "Commuter rail passes remained unchanged after council subcommittee hearings ended.",
        "Outpatient clinic hours expanded on weekdays following new nurse hiring.",
    ]
    uncertain_only = [
        {
            "title": distinct_titles[i],
            "url": f"https://unknown-site-{i}.example.org/post-{i}",
            "snippet": distinct_snippets[i],
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.90,
            "evidence_directness": "DIRECT",
        }
        for i in range(4)
    ]
    analyzed = analyze_sources_and_independence(uncertain_only)
    assert analyzed["audit"]["uncertain_independence_count"] == 4
    assert analyzed["audit"]["confirmed_independent_groups"] == 0

    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])
    assert conf["qualitative_level"] == "LOW"
    assert conf["consensus_agreement_score"] <= 0.45
    assert conf["calculated_score"] <= 0.46
    assert "uncertain" in conf["limitations"].lower()


def test_07_duplicate_sources_do_not_inflate_agreement_or_quantity():
    one_plus_dups = [
        {
            "title": "City transit agency launches electric bus fleet",
            "url": "https://www.bbc.com/news/transit-electric-buses",
            "snippet": "The municipal transit authority deployed fifty zero-emission buses across downtown routes.",
            "published_date": "2025-03-01",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        }
    ] + [
        {
            "title": "City transit agency launches electric bus fleet",
            "url": f"https://www.bbc.com/news/transit-electric-buses?utm_campaign=c{i}",
            "snippet": "The municipal transit authority deployed fifty zero-emission buses across downtown routes.",
            "published_date": "2025-03-01",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        }
        for i in range(6)
    ]
    analyzed = analyze_sources_and_independence(one_plus_dups)
    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])

    assert analyzed["audit"]["unique_sources"] == 1
    assert analyzed["audit"]["duplicate_count"] == 6
    assert conf["evidence_quantity_score"] <= 0.25
    assert conf["qualitative_level"] == "LOW"


def test_08_conflicting_support_and_opposition_reduce_confidence():
    conflicting = [
        {
            "title": "Report A",
            "url": "https://www.nih.gov/research/study-alpha",
            "snippet": "Clinical trial study found positive effect in cohort A.",
            "published_date": "2025-01-10",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "Report B",
            "url": "https://www.who.int/publications/study-beta",
            "snippet": "Official report found no statistically valid effect in cohort B.",
            "published_date": "2025-02-10",
            "stance_tag": "OPPOSING",
            "relevance_score": 0.9,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "News C",
            "url": "https://www.reuters.com/science/conflicting-studies",
            "snippet": "Independent review highlights unresolved contradiction.",
            "published_date": "2025-02-12",
            "stance_tag": "OPPOSING",
            "relevance_score": 0.85,
            "evidence_directness": "DIRECT",
        },
    ]
    conf = compute_deterministic_confidence(conflicting)
    assert conf["consensus_agreement_score"] <= 0.50
    assert conf["qualitative_level"] != "HIGH"
    assert conf["calculated_score"] <= 0.68


def test_09_no_directional_evidence_cannot_produce_high_confidence():
    neutral_only = [
        {
            "title": "Background History A",
            "url": "https://www.nasa.gov/mission/history-a",
            "snippet": "Historical context of lunar exploration.",
            "published_date": "2023-08-01",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.9,
            "evidence_directness": "CONTEXT",
        },
        {
            "title": "Background History B",
            "url": "https://www.reuters.com/science/overview-b",
            "snippet": "General overview of lunar missions without addressing the specific claim.",
            "published_date": "2023-08-05",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.8,
            "evidence_directness": "INDIRECT",
        },
        {
            "title": "Background History C",
            "url": "https://www.bbc.com/news/science-c",
            "snippet": "Summary of spaceflight milestones over fifty years.",
            "published_date": "2023-08-06",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.7,
            "evidence_directness": "INDIRECT",
        },
    ]
    conf = compute_deterministic_confidence(neutral_only)
    assert conf["qualitative_level"] == "LOW"
    assert conf["sufficiency_status"] == "INSUFFICIENT"
    assert conf["consensus_agreement_score"] <= 0.25
    assert conf["calculated_score"] <= 0.42


def test_10_missing_metadata_does_not_crash():
    malformed = [
        {"title": None, "url": None, "snippet": None, "published_date": None},
        {"url": "", "title": "", "snippet": ""},
        {"url": "not-a-valid-url", "snippet": "Short"},
    ]
    analyzed = analyze_sources_and_independence(malformed)
    assert analyzed["audit"]["total_retrieved"] == 3
    assert all(item["independence_status"] == "UNCERTAIN" for item in analyzed["items"])

    conf = compute_deterministic_confidence(analyzed["items"], audit=analyzed["audit"])
    assert conf["qualitative_level"] in ("LOW", "INCONCLUSIVE")


def test_11_requested_domains_and_non_automatic_primary_labeling():
    expected = {
        "https://www.cnbctv18.com/economy/article": "Established General News Publication",
        "https://timesofindia.indiatimes.com/india/story": "Established General News Publication",
        "https://www.thefederal.com/news/policy": "Established General News Publication",
        "https://www.thenewsminute.com/news/karnataka": "Established General News Publication",
        "https://www.vedantu.com/biology/photosynthesis": "Educational / Reference Website",
        "https://testbook.com/physics/laws-of-motion": "Educational / Reference Website",
        "https://www.eoportal.org/satellite-missions/chandrayaan-3": "Reputable Specialist / Independent Publication",
    }
    for url, expected_cat in expected.items():
        res = assess_source_credibility(url, title="Sample title", snippet="Sample snippet.")
        assert res["credibility_category"] == expected_cat

    # .gov FAQ/news page and journal news/commentary must NOT automatically be PRIMARY
    gov_faq = assess_source_credibility(
        "https://www.nasa.gov/news/faq-overview",
        title="Frequently Asked Questions",
        snippet="General overview of upcoming programs.",
    )
    assert gov_faq["source_tier"] == "SECONDARY"

    journal_news = assess_source_credibility(
        "https://www.nature.com/news/editorial-commentary",
        title="Editorial commentary on science policy",
        snippet="Opinion and news summary.",
    )
    assert journal_news["source_tier"] == "SECONDARY"


def test_12_directness_alone_does_not_inflate_relevance():
    # Identical relevance_score=0.60 with DIRECT vs UNKNOWN must yield exact 0.60, not 0.63
    items_direct = [
        {
            "title": "A",
            "url": "https://www.reuters.com/a",
            "snippet": "Direct factual item A.",
            "published_date": "2025-01-01",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.60,
            "evidence_directness": "DIRECT",
        },
        {
            "title": "B",
            "url": "https://www.bbc.com/b",
            "snippet": "Direct factual item B.",
            "published_date": "2025-01-02",
            "stance_tag": "SUPPORTING",
            "relevance_score": 0.60,
            "evidence_directness": "DIRECT",
        },
    ]
    conf = compute_deterministic_confidence(items_direct)
    assert conf["source_relevance_score"] == pytest.approx(0.60, abs=1e-6)

    # Missing relevance_score (None) must NOT silently become 1.0 or 0.8
    missing_rel = [
        {
            "title": "A",
            "url": "https://www.reuters.com/a",
            "snippet": "Direct factual item A.",
            "published_date": "2025-01-01",
            "stance_tag": "SUPPORTING",
            "relevance_score": None,
            "evidence_directness": "DIRECT",
        }
    ]
    conf_missing = compute_deterministic_confidence(missing_rel)
    assert conf_missing["source_relevance_score"] < 0.60

    # IRRELEVANT evidence scores very low relevance
    irrelevant = [
        {
            "title": "Unrelated",
            "url": "https://www.reuters.com/unrelated",
            "snippet": "Unrelated sports match score.",
            "published_date": "2025-01-01",
            "stance_tag": "NEUTRAL",
            "relevance_score": 0.2,
            "evidence_directness": "IRRELEVANT",
        }
    ]
    conf_irr = compute_deterministic_confidence(irrelevant)
    assert conf_irr["source_relevance_score"] <= 0.10


def test_13_and_14_ml_isolation_and_four_agent_pipeline(mock_gemini_client):
    mock_gemini_client.generate_json.side_effect = [
        [{"id": "C1", "statement": "Claim 1", "entities": [], "search_queries": ["q1"]}],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "Confirmed."},
            {"source_index": 1, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "Confirmed."},
            {"source_index": 2, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.88, "key_excerpt": "Confirmed."},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.90,
            "relevance": 0.90,
            "agreement": 0.90,
            "quantity": 0.80,
            "calculated_confidence": 0.88,
            "reasoning": "Corroborated by independent sources.",
            "supporting_urls": ["https://www.isro.gov.in/mission/c3-report"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "executive_summary": "Supported across independent primary and news sources.",
            "historical_nuance_analysis": "N/A",
            "source_reliability_analysis": "3 independent sources.",
            "potential_biases": "None.",
            "limitations": "None.",
        },
    ]

    mock_search = MagicMock()
    mock_search.max_results = 5
    mock_search.search.return_value = [
        {
            "title": "ISRO Mission Report",
            "url": "https://www.isro.gov.in/mission/c3-report",
            "snippet": "Official mission report telemetry confirmed landing.",
            "published_date": "2023-08-23",
        },
        {
            "title": "Reuters Dispatch",
            "url": "https://www.reuters.com/world/c3-landing",
            "snippet": "Independent report on lunar landing.",
            "published_date": "2023-08-23",
        },
        {
            "title": "BBC Science Dispatch",
            "url": "https://www.bbc.com/news/c3-science",
            "snippet": "Separate report covering mission milestone.",
            "published_date": "2023-08-24",
        },
    ]

    forced_ml = {
        "available": True,
        "predicted_label": "false",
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
            "Chandrayaan-3 soft landed near the lunar south pole.",
            progress_callback=lambda s, m: stages.append(s),
        )

    assert stages == ["RESEARCH", "EVIDENCE", "VERIFICATION", "REPORT", "DONE"]
    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal is not None
    assert report.ml_signal.predicted_label == "false"
    assert report.confidence_assessment is not None
    assert "Heuristic evidence-based confidence estimate" in report.confidence_assessment.score_explanation
