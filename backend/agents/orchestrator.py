"""
TruthLens AI - Central Agent Orchestrator
=========================================
Coordinates the sequential execution of the multi-agent fact-checking pipeline:
Research Agent (Tavily live search)
  -> Evidence Agent (Gemini supporting/opposing evidence categorization)
  -> Verification Agent (cross-checking & reasoned verdict)
  -> Report Agent (final evidence-based report with clickable sources)
"""

import logging
from typing import Callable, Optional
from backend.core.models import FactCheckState, FactCheckReport, MLPredictionSignal
from backend.core.llm import GeminiClient
from backend.tools.search_tools import SearchEngine
from backend.tools.scraper_tools import WebScraper
from backend.agents.research_agent import ResearchAgent
from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.verification_agent import VerificationAgent
from backend.agents.report_agent import ReportAgent
from ml_engine.src.predictor import predict_claim_signal

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    Central controller that instantiates and orchestrates all specialized agents.
    Passes structured state across the complete investigation sequence without
    exposing technical agent numbering to end users.
    """

    def __init__(
        self,
        gemini_client: Optional[GeminiClient] = None,
        search_engine: Optional[SearchEngine] = None,
        scraper: Optional[WebScraper] = None
    ):
        self.llm = gemini_client or GeminiClient()
        self.search = search_engine or SearchEngine()
        self.scraper = scraper or WebScraper()

        # Instantiate specialized agents
        self.research_agent = ResearchAgent(self.llm, self.search)
        self.evidence_agent = EvidenceAgent(self.llm)
        self.verification_agent = VerificationAgent(self.llm)
        self.report_agent = ReportAgent(self.llm)

    def _collect_ml_signal(
        self,
        claim: str,
        state: FactCheckState,
        subject: Optional[str] = None,
        speaker: Optional[str] = None
    ) -> Optional[MLPredictionSignal]:
        """
        Runs the supplementary LIAR LinearSVC baseline safely.
        Never raises and never influences the evidence-based verdict or confidence score.
        """
        try:
            raw_signal = predict_claim_signal(
                statement=claim,
                subject=subject,
                speaker=speaker
            )
            ml_signal = MLPredictionSignal(**raw_signal)
            state.ml_signal = ml_signal
            if ml_signal.available and ml_signal.predicted_label:
                state.agent_logs.append(
                    f"[ML Signal] Supplementary {ml_signal.model_name} ({ml_signal.dataset}, "
                    f"{ml_signal.test_accuracy * 100:.2f}% test acc.) predicted: '{ml_signal.predicted_label}' "
                    f"(subject='{ml_signal.subject_used}', speaker='{ml_signal.speaker_used}'). "
                    "Advisory only; not used for final verdict."
                )
            else:
                state.agent_logs.append(
                    f"[ML Signal] Supplementary classifier unavailable ({ml_signal.error or 'not loaded'}). "
                    "Continuing evidence-based pipeline."
                )
            return ml_signal
        except Exception as exc:
            logger.warning(f"Supplementary ML signal collection failed safely: {exc}")
            fallback = MLPredictionSignal(available=False, error=f"{type(exc).__name__}: {exc}")
            state.ml_signal = fallback
            state.agent_logs.append(
                f"[ML Signal] Supplementary classifier skipped due to error: {type(exc).__name__}."
            )
            return fallback

    def run_investigation(
        self,
        claim: str,
        progress_callback: Optional[Callable[[str, str], None]] = None,
        origin_type: str = "TEXT",
        origin_detail: Optional[str] = None,
        subject: Optional[str] = None,
        speaker: Optional[str] = None
    ) -> FactCheckReport:
        """
        Executes the multi-agent investigation sequence.

        Args:
            claim: User-provided factual statement or news claim.
            progress_callback: Optional hook callback(stage_id, user_friendly_message)
                              to update the Streamlit UI in real-time.
            origin_type: Source type (TEXT, IMAGE, URL).
            origin_detail: Detail about the origin (e.g., filename or URL).
            subject: Optional claim subject metadata for supplementary ML baseline.
            speaker: Optional speaker metadata for supplementary ML baseline.

        Returns:
            The finalized FactCheckReport.
        """
        state = FactCheckState(raw_claim=claim)

        def report_step(step_name: str, message: str):
            state.current_step = step_name
            state.agent_logs.append(f"[{step_name}] {message}")
            if progress_callback:
                progress_callback(step_name, message)

        # Stage 1: Researching sources
        report_step("RESEARCH", "Researching sources across the live web...")
        subclaims = self.research_agent.analyze_and_search(claim, state)

        # Supplementary ML Signal (isolated, non-blocking, never affects verdict/confidence)
        self._collect_ml_signal(claim=claim, state=state, subject=subject, speaker=speaker)

        # Stage 2: Analyzing evidence
        report_step("EVIDENCE", "Analyzing evidence for supporting and opposing consensus...")
        evidence = self.evidence_agent.evaluate_evidence(
            claim=claim,
            subclaims=subclaims,
            raw_results=state.raw_search_results,
            state=state
        )

        # Stage 3: Cross-checking facts
        report_step("VERIFICATION", "Cross-checking facts and calculating truth confidence...")
        verifications = self.verification_agent.verify_subclaims(
            subclaims=subclaims,
            evidence=evidence,
            state=state
        )

        # Stage 4: Preparing final report
        report_step("REPORT", "Preparing final evidence-based report...")
        final_report = self.report_agent.generate_report(
            raw_claim=claim,
            subclaims=subclaims,
            evidence=evidence,
            verifications=verifications,
            state=state
        )

        if origin_type:
            final_report.origin_type = origin_type
        if origin_detail:
            final_report.origin_detail = origin_detail

        report_step("DONE", f"Investigation complete. Verdict: {final_report.verdict}")
        return final_report
