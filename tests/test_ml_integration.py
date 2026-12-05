"""
TruthLens AI - ML Supplementary Signal Integration & Regression Tests
=====================================================================
Validates:
- Lazy loading, caching, and graceful error handling in ml_engine.src.predictor
- Safe handling of unknown, None, empty, and unnormalized subject/speaker values
- Non-blocking integration into AgentOrchestrator, ReportAgent, and FactCheckService
- Strict non-interference: ML prediction never overrides verdict or confidence
- Streamlit UI card rendering for Supplementary ML Signal (Experimental)
"""

from pathlib import Path
from unittest.mock import patch
import pytest

from backend.core.models import (
    FactCheckState,
    FactCheckReport,
    MLPredictionSignal,
)
from backend.agents.orchestrator import AgentOrchestrator
from backend.agents.report_agent import ReportAgent
from backend.services.fact_check_service import FactCheckService
from frontend.components.presentation import render_ml_signal_card
from ml_engine.src import predictor


VALID_LIAR_LABELS = {
    "pants-fire",
    "false",
    "barely-true",
    "half-true",
    "mostly-true",
    "true",
}


@pytest.fixture(autouse=True)
def clean_predictor_cache():
    predictor.reset_model_cache()
    yield
    predictor.reset_model_cache()


# ---------------------------------------------------------------------------
# Unit Tests: ML Predictor Resilience, Lazy Loading, Unknown Metadata
# ---------------------------------------------------------------------------

def test_predictor_lazy_loading_and_status():
    status_before = predictor.get_ml_model_status()
    assert status_before["ml_model_loaded"] is False
    assert status_before["ml_model_files_present"] is True
    assert status_before["ml_model_name"] == "LinearSVC"
    assert status_before["ml_dataset"] == "LIAR"

    result = predictor.predict_claim_signal(
        "The federal budget includes new education funding.",
        subject="education",
        speaker="barack-obama",
    )
    assert result["available"] is True
    assert result["predicted_label"] in VALID_LIAR_LABELS
    assert result["model_name"] == "LinearSVC"
    assert result["dataset"] == "LIAR"
    assert result["test_accuracy"] == pytest.approx(0.2644, abs=1e-4)
    assert result["error"] is None

    status_after = predictor.get_ml_model_status()
    assert status_after["ml_model_loaded"] is True


def test_predictor_handles_unknown_and_unnormalized_metadata():
    # None / empty / unknown values fall back safely to 'Other'
    res_none = predictor.predict_claim_signal(
        "Taxes were raised last year.",
        subject=None,
        speaker=None,
    )
    assert res_none["available"] is True
    assert res_none["predicted_label"] in VALID_LIAR_LABELS
    assert res_none["subject_used"] == "Other"
    assert res_none["speaker_used"] == "Other"

    res_unknown = predictor.predict_claim_signal(
        "Solar panels generate electricity from sunlight.",
        subject="   unknown-topic-xyz   ",
        speaker="",
    )
    assert res_unknown["available"] is True
    assert res_unknown["subject_used"] == "Other"
    assert res_unknown["speaker_used"] == "Other"

    # Case/space normalization matches slugified LIAR speaker categories
    res_norm = predictor.predict_claim_signal(
        "Unemployment fell last quarter.",
        subject="Education",
        speaker="Donald Trump",
    )
    assert res_norm["available"] is True
    assert res_norm["subject_used"] == "education"
    assert res_norm["speaker_used"] == "donald-trump"


def test_predictor_never_exposes_margins_as_probabilities():
    result = predictor.predict_claim_signal(
        "The infrastructure bill passed the Senate.",
        subject="Other",
        speaker="Other",
    )
    assert result["available"] is True
    assert "probability" not in result
    assert "probabilities" not in result
    assert "confidence" not in result
    assert "decision_margins" not in result


def test_predictor_graceful_error_on_missing_artifacts(tmp_path: Path):
    missing_dir = tmp_path / "does_not_exist"
    with patch.object(predictor, "MODEL_DIR", missing_dir):
        predictor.reset_model_cache()
        result = predictor.predict_claim_signal("Sample factual claim for testing.")

    assert result["available"] is False
    assert result["predicted_label"] is None
    assert result["error"] is not None
    assert "FileNotFoundError" in result["error"]


def test_predictor_graceful_error_on_empty_statement():
    result = predictor.predict_claim_signal("   ")
    assert result["available"] is False
    assert result["predicted_label"] is None
    assert result["error"] is not None


def test_core_models_backward_compatibility(sample_report):
    # Existing reports default ml_signal to None without breaking validation
    assert sample_report.ml_signal is None
    state = FactCheckState(raw_claim="Test claim")
    assert state.ml_signal is None

    signal = MLPredictionSignal(
        available=True,
        predicted_label="half-true",
        subject_used="Other",
        speaker_used="Other",
    )
    sample_report.ml_signal = signal
    dumped = sample_report.model_dump()
    assert dumped["ml_signal"]["predicted_label"] == "half-true"


# ---------------------------------------------------------------------------
# Integration & Regression Tests: Pipeline Non-Interference & UI
# ---------------------------------------------------------------------------

def test_orchestrator_attaches_ml_signal_and_keeps_four_stages(
    mock_gemini_client,
    mock_search_engine,
):
    mock_gemini_client.generate_json.side_effect = [
        [{"id": "C1", "statement": "Sub-claim 1", "entities": [], "search_queries": ["q1"]}],
        [{"source_index": 0, "stance_tag": "SUPPORTING", "key_excerpt": "Supporting excerpt"}],
        {
            "stance": "SUPPORTS",
            "reliability": 0.9,
            "relevance": 0.9,
            "agreement": 0.85,
            "quantity": 0.8,
            "calculated_confidence": 0.87,
            "reasoning": "Supported by authoritative evidence.",
            "supporting_urls": ["https://www.nih.gov/health-information/vitamin-a-vision"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "reliability": 0.9,
            "relevance": 0.9,
            "agreement": 0.85,
            "quantity": 0.8,
            "qualitative_level": "HIGH",
            "score_explanation": "Strong consensus across sources.",
            "executive_summary": "Verified by live web evidence.",
            "historical_nuance_analysis": "Clear empirical record.",
            "source_reliability_analysis": "Authoritative domains.",
            "potential_biases": "None.",
            "limitations": "None.",
        },
    ]

    orchestrator = AgentOrchestrator(
        gemini_client=mock_gemini_client,
        search_engine=mock_search_engine,
    )
    events = []
    report = orchestrator.run_investigation(
        claim="Vitamin A is essential for normal human vision.",
        progress_callback=lambda step, msg: events.append(step),
    )

    assert events == ["RESEARCH", "EVIDENCE", "VERIFICATION", "REPORT", "DONE"]
    assert isinstance(report, FactCheckReport)
    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal is not None
    assert report.ml_signal.available is True
    assert report.ml_signal.predicted_label in VALID_LIAR_LABELS


def test_ml_prediction_never_overrides_verdict_or_confidence(
    mock_gemini_client,
    mock_search_engine,
):
    """
    Regression test: even when the ML baseline predicts 'pants-fire',
    the official verdict and confidence come exclusively from evidence-based agents.
    """
    mock_gemini_client.generate_json.side_effect = [
        [{"id": "C1", "statement": "Sub-claim 1", "entities": [], "search_queries": ["q1"]}],
        [
            {"source_index": 0, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.95, "key_excerpt": "Confirmed"},
            {"source_index": 1, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.90, "key_excerpt": "Confirmed"},
            {"source_index": 2, "stance_tag": "SUPPORTING", "evidence_directness": "DIRECT", "relevance_score": 0.85, "key_excerpt": "Confirmed"},
        ],
        {
            "stance": "SUPPORTS",
            "reliability": 0.95,
            "relevance": 0.9,
            "agreement": 0.9,
            "quantity": 0.8,
            "calculated_confidence": 0.90,
            "reasoning": "Confirmed by authoritative sources.",
            "supporting_urls": ["https://www.nih.gov/health-information/vitamin-a-vision"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "reliability": 0.95,
            "relevance": 0.9,
            "agreement": 0.9,
            "quantity": 0.8,
            "qualitative_level": "HIGH",
            "score_explanation": "Authoritative consensus.",
            "executive_summary": "Claim is verified true.",
            "historical_nuance_analysis": "N/A",
            "source_reliability_analysis": "High credibility.",
            "potential_biases": "None.",
            "limitations": "None.",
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
        "disclaimer": predictor.SUPPLEMENTARY_DISCLAIMER,
        "error": None,
    }

    with patch("backend.agents.orchestrator.predict_claim_signal", return_value=forced_ml):
        orchestrator = AgentOrchestrator(
            gemini_client=mock_gemini_client,
            search_engine=mock_search_engine,
        )
        report = orchestrator.run_investigation("Water boils at 100 degrees Celsius at sea level.")

    assert report.ml_signal is not None
    assert report.ml_signal.predicted_label == "pants-fire"
    assert report.verdict == "VERIFIED TRUE"
    assert report.confidence_score >= 0.75


def test_report_agent_prompt_does_not_receive_ml_prediction(
    mock_gemini_client,
    sample_subclaims,
    sample_evidence_items,
    sample_verifications,
):
    agent = ReportAgent(mock_gemini_client)
    state = FactCheckState(
        raw_claim="Carrots contain vitamin A.",
        ml_signal=MLPredictionSignal(
            available=True,
            predicted_label="pants-fire",
            subject_used="Other",
            speaker_used="Other",
        ),
    )

    report = agent.generate_report(
        raw_claim="Carrots contain vitamin A.",
        subclaims=sample_subclaims,
        evidence=sample_evidence_items,
        verifications=sample_verifications,
        state=state,
    )

    prompt_sent = mock_gemini_client.generate_json.call_args[0][0]
    assert "pants-fire" not in prompt_sent
    assert report.ml_signal is not None
    assert report.ml_signal.predicted_label == "pants-fire"


def test_orchestrator_survives_unexpected_ml_exception(
    mock_gemini_client,
    mock_search_engine,
):
    mock_gemini_client.generate_json.side_effect = [
        [{"id": "C1", "statement": "Sub-claim 1", "entities": [], "search_queries": ["q1"]}],
        [{"source_index": 0, "stance_tag": "SUPPORTING", "key_excerpt": "Supporting"}],
        {
            "stance": "SUPPORTS",
            "reliability": 0.8,
            "relevance": 0.8,
            "agreement": 0.8,
            "quantity": 0.8,
            "calculated_confidence": 0.8,
            "reasoning": "Supported.",
            "supporting_urls": ["https://www.nih.gov/health-information/vitamin-a-vision"],
        },
        {
            "verdict": "VERIFIED TRUE",
            "reliability": 0.8,
            "relevance": 0.8,
            "agreement": 0.8,
            "quantity": 0.8,
            "qualitative_level": "HIGH",
            "score_explanation": "Good consensus.",
            "executive_summary": "Summary.",
            "historical_nuance_analysis": "Context.",
            "source_reliability_analysis": "Reliable.",
            "potential_biases": "None.",
            "limitations": "None.",
        },
    ]

    with patch("backend.agents.orchestrator.predict_claim_signal", side_effect=RuntimeError("Pickle corrupt")):
        orchestrator = AgentOrchestrator(
            gemini_client=mock_gemini_client,
            search_engine=mock_search_engine,
        )
        report = orchestrator.run_investigation("Vitamin A supports healthy retinal function.")

    assert report.verdict == "VERIFIED TRUE"
    assert report.ml_signal is not None
    assert report.ml_signal.available is False
    assert "Pickle corrupt" in (report.ml_signal.error or "")


def test_fact_check_service_status_includes_ml_diagnostics(mock_gemini_client, mock_search_engine):
    service = FactCheckService(
        gemini_client=mock_gemini_client,
        search_engine=mock_search_engine,
    )
    status = service.get_status()
    assert "gemini_connected" in status
    assert "active_search_engine" in status
    assert "ml_model_files_present" in status
    assert status["ml_model_name"] == "LinearSVC"
    assert status["ml_dataset"] == "LIAR"


def test_render_ml_signal_card_streamlit_ui():
    # 1. None should render nothing
    with patch("streamlit.markdown") as mock_md:
        render_ml_signal_card(None)
        mock_md.assert_not_called()

    # 2. Available signal renders Supplementary ML Signal (Experimental) without probability claims
    available_sig = MLPredictionSignal(
        available=True,
        predicted_label="mostly-true",
        subject_used="education",
        speaker_used="donald-trump",
    )
    with patch("streamlit.markdown") as mock_md:
        render_ml_signal_card(available_sig)
        mock_md.assert_called_once()
        rendered = mock_md.call_args[0][0]
        assert "Supplementary ML Signal (Experimental)" in rendered
        assert "MOSTLY-TRUE" in rendered
        assert "LinearSVC" in rendered
        assert "26.44%" in rendered
        assert "probability" not in rendered.lower()

    # 3. Unavailable signal renders graceful fallback note with HTML escaping
    unavailable_sig = MLPredictionSignal(
        available=False,
        error="<script>alert(1)</script> Missing model",
    )
    with patch("streamlit.markdown") as mock_md:
        render_ml_signal_card(unavailable_sig)
        mock_md.assert_called_once()
        rendered = mock_md.call_args[0][0]
        assert "Supplementary ML Signal (Experimental)" in rendered
        assert "<script>" not in rendered
        assert "&lt;script&gt;" in rendered
