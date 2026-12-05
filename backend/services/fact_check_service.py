"""
TruthLens AI - Fact Check Application Service
==============================================
Application service layer decoupling frontend interfaces (Streamlit, REST, CLI)
from internal agent orchestration and external tool integrations.
"""

import logging
from typing import Callable, Optional, Dict, Any
from PIL import Image
import io

from backend.config import settings
from backend.core.models import FactCheckReport
from backend.core.llm import GeminiClient
from backend.tools.search_tools import SearchEngine
from backend.tools.scraper_tools import WebScraper
from backend.agents.orchestrator import AgentOrchestrator
from backend.utils.validators import validate_query, validate_url

logger = logging.getLogger(__name__)


class FactCheckService:
    """
    High-level application service that exposes clean, validated operations
    to the frontend.
    """

    def __init__(
        self,
        gemini_client: Optional[GeminiClient] = None,
        search_engine: Optional[SearchEngine] = None,
        scraper: Optional[WebScraper] = None,
        orchestrator: Optional[AgentOrchestrator] = None
    ):
        self.llm = gemini_client or GeminiClient()
        self.search = search_engine or SearchEngine()
        self.scraper = scraper or WebScraper()
        self.orchestrator = orchestrator or AgentOrchestrator(
            gemini_client=self.llm,
            search_engine=self.search,
            scraper=self.scraper
        )

    def get_status(self) -> Dict[str, Any]:
        """
        Returns connection and configuration diagnostics.
        """
        gemini_ready = settings.is_gemini_connected
        search_engine_name = "Tavily AI Search" if settings.is_tavily_connected else "DuckDuckGo (DDGS Fallback)"

        ml_status: Dict[str, Any] = {
            "ml_model_files_present": False,
            "ml_model_loaded": False,
            "ml_model_name": "LinearSVC",
            "ml_dataset": "LIAR",
            "ml_test_accuracy": 0.2644,
            "ml_load_error": None,
        }
        try:
            from ml_engine.src.predictor import get_ml_model_status
            ml_status = get_ml_model_status()
        except Exception as exc:
            ml_status["ml_load_error"] = f"{type(exc).__name__}: {exc}"

        return {
            "gemini_connected": gemini_ready,
            "gemini_model": settings.GEMINI_MODEL,
            "tavily_connected": settings.is_tavily_connected,
            "active_search_engine": search_engine_name,
            "environment_valid": gemini_ready,
            **ml_status,
        }

    def investigate(
        self,
        claim: str,
        progress_callback: Optional[Callable[[str, str], None]] = None,
        origin_type: str = "TEXT",
        origin_detail: Optional[str] = None,
        subject: Optional[str] = None,
        speaker: Optional[str] = None
    ) -> FactCheckReport:
        """
        Validates claim and executes end-to-end multi-agent investigation.

        Raises:
            ValueError: If the query fails validation rules.
            RuntimeError: If execution encounters unrecoverable API errors.
        """
        is_valid, err_msg = validate_query(claim)
        if not is_valid:
            raise ValueError(err_msg)

        clean_claim = (claim or "").strip()
        logger.info(f"Initiating investigation for claim: '{clean_claim[:60]}...' (origin: {origin_type})")
        kwargs: Dict[str, Any] = {
            "claim": clean_claim,
            "progress_callback": progress_callback,
            "origin_type": origin_type,
            "origin_detail": origin_detail,
        }
        if subject is not None:
            kwargs["subject"] = subject
        if speaker is not None:
            kwargs["speaker"] = speaker
        return self.orchestrator.run_investigation(**kwargs)

    def extract_claim_from_image(
        self,
        image_input: Any,
        context: Optional[str] = None
    ) -> str:
        """
        Extracts factual or news claim from an uploaded PIL Image or bytes.

        Args:
            image_input: PIL.Image instance, bytes, or file-like object.
            context: Optional user prompt or notes.

        Returns:
            Extracted concise factual claim.
        """
        if isinstance(image_input, (bytes, bytearray)):
            img = Image.open(io.BytesIO(image_input))
        elif hasattr(image_input, "read"):
            # File-like object (e.g. Streamlit UploadedFile)
            content = image_input.read()
            img = Image.open(io.BytesIO(content))
        elif isinstance(image_input, Image.Image):
            img = image_input
        else:
            raise ValueError("Unsupported image input format. Expected PIL Image or bytes.")

        return self.llm.extract_claim_from_image(img, additional_prompt=context)

    def extract_claim_from_url(
        self,
        url: str,
        context: Optional[str] = None
    ) -> str:
        """
        Scrapes readable text from a URL and extracts the primary factual claim.

        Args:
            url: Valid web URL (HTTP/HTTPS).
            context: Optional user context note.

        Returns:
            Extracted concise claim.
        """
        is_valid, err_msg = validate_url(url)
        if not is_valid:
            raise ValueError(err_msg)

        clean_url = (url or "").strip()
        scraped_text = self.scraper.fetch_page_text(clean_url)

        if not scraped_text or len(scraped_text.strip()) < 40:
            raise ValueError(f"Could not retrieve sufficient readable article text from '{clean_url}'.")

        return self.llm.extract_claim_from_url_content(clean_url, scraped_text, optional_context=context)
