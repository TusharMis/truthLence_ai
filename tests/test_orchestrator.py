"""
TruthLens AI - Tests for Multi-Agent Orchestrator
================================================
"""

import pytest
from unittest.mock import MagicMock
from agents.orchestrator import AgentOrchestrator
from core.models import FactCheckReport


def test_orchestrator_run_investigation(mock_gemini_client, mock_search_engine):
    # Setup mock behavior across agents
    mock_gemini_client.generate_json.side_effect = [
        # 1. ResearchAgent decomposition
        [
            {
                "id": "C1",
                "statement": "Sub-claim 1",
                "entities": ["entity"],
                "search_queries": ["query 1"]
            }
        ],
        # 2. EvidenceAgent evaluation
        [
            {
                "source_index": 0,
                "stance_tag": "SUPPORTING",
                "key_excerpt": "Key excerpt"
            }
        ],
        # 3. VerificationAgent cross-check
        {
            "stance": "SUPPORTS",
            "reliability": 0.9,
            "relevance": 0.85,
            "agreement": 0.8,
            "quantity": 0.75,
            "calculated_confidence": 0.83,
            "reasoning": "Reasoning",
            "supporting_urls": ["https://www.nih.gov/health-information/vitamin-a-vision"]
        },
        # 4. ReportAgent synthesis
        {
            "verdict": "VERIFIED TRUE",
            "reliability": 0.9,
            "relevance": 0.85,
            "agreement": 0.8,
            "quantity": 0.75,
            "qualitative_level": "HIGH",
            "score_explanation": "Strong consensus",
            "executive_summary": "Executive summary overview",
            "historical_nuance_analysis": "Historical context",
            "source_reliability_analysis": "Reliable sources",
            "potential_biases": "None",
            "limitations": "None"
        }
    ]

    orchestrator = AgentOrchestrator(
        gemini_client=mock_gemini_client,
        search_engine=mock_search_engine
    )

    progress_events = []
    def progress_callback(step_name: str, message: str):
        progress_events.append((step_name, message))

    report = orchestrator.run_investigation(
        claim="Eating carrots supports eyesight.",
        progress_callback=progress_callback
    )

    assert isinstance(report, FactCheckReport)
    assert report.verdict == "VERIFIED TRUE"
    
    # Progress callback must receive all four pipeline stages + DONE
    step_names = [e[0] for e in progress_events]
    assert "RESEARCH" in step_names
    assert "EVIDENCE" in step_names
    assert "VERIFICATION" in step_names
    assert "REPORT" in step_names
    assert "DONE" in step_names
