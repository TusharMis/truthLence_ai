"""
TruthLens AI - High-Performance REST API Backend
=================================================
FastAPI backend service exposing TruthLens cognitive agents, investigation pipeline,
and multimodal claim extraction to decoupled frontends (Vercel, React, Next.js, mobile).
"""

import sys
import io
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from PIL import Image

# Ensure project root is on Python system path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.config import settings
from backend.services.fact_check_service import FactCheckService
from backend.core.models import FactCheckReport

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("truthlens.api")

# Initialize FastAPI application
app = FastAPI(
    title="TruthLens AI — Fact-Checking REST API",
    description="Decoupled autonomous multi-agent backend for verifiable truth research.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware: Allows requests from Vercel frontends, localhost, and custom domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Production: can be locked down to specific Vercel domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Singleton application service instance
_service: Optional[FactCheckService] = None


def get_service() -> FactCheckService:
    global _service
    if _service is None:
        _service = FactCheckService()
    return _service


# ------------------------------------------------------------------------------
# Request & Response Schemas
# ------------------------------------------------------------------------------

class InvestigateRequest(BaseModel):
    claim: str = Field(..., min_length=5, description="The claim or research question to verify.")
    origin_type: Optional[str] = Field("TEXT", description="Input origin: 'TEXT', 'URL', or 'IMAGE'.")
    origin_detail: Optional[str] = Field(None, description="Optional metadata (e.g. source URL or filename).")


class UrlExtractRequest(BaseModel):
    url: str = Field(..., description="Web article URL to scrape and extract factual claim from.")


class ExtractedClaimResponse(BaseModel):
    claim: str
    origin_type: str
    origin_detail: str


# ------------------------------------------------------------------------------
# API Endpoints
# ------------------------------------------------------------------------------

@app.get("/", tags=["Health"])
def root():
    """Root metadata and health status."""
    return {
        "service": "TruthLens AI Fact-Checking API",
        "status": "online",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness probe for Render, Railway, or Kubernetes."""
    return {"status": "healthy"}


@app.get("/api/status", tags=["Diagnostics"])
def api_status():
    """Returns AI model and search engine connectivity diagnostics."""
    service = get_service()
    return service.get_status()


@app.post(
    "/api/investigate",
    response_model=FactCheckReport,
    tags=["Investigation"],
    summary="Run full multi-agent fact-checking investigation"
)
def investigate_claim(payload: InvestigateRequest):
    """
    Executes the 4-agent cognitive pipeline:
    1. Research Agent: Deconstructs claim into atomic subclaims and plans web search.
    2. Evidence Agent: Harvests live web results and classifies stance.
    3. Verification Agent: Forensic cross-examination and 4-factor confidence scoring.
    4. Report Agent: Synthesizes final verdict, executive summary, and citations.
    """
    service = get_service()
    try:
        report = service.investigate(
            claim=payload.claim,
            origin_type=payload.origin_type or "TEXT",
            origin_detail=payload.origin_detail,
        )
        return report
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("Error executing investigation pipeline")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Investigation failed: {str(exc)}"
        )


@app.post(
    "/api/extract-url",
    response_model=ExtractedClaimResponse,
    tags=["Multimodal Extraction"],
    summary="Extract primary verifiable claim from webpage URL"
)
def extract_from_url(payload: UrlExtractRequest):
    """Fetches article content and uses Gemini to extract the core assertion."""
    service = get_service()
    try:
        extracted = service.extract_claim_from_url(payload.url)
        return ExtractedClaimResponse(
            claim=extracted,
            origin_type="URL",
            origin_detail=payload.url
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("Error extracting claim from URL")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to extract claim from URL: {str(exc)}"
        )


@app.post(
    "/api/extract-image",
    response_model=ExtractedClaimResponse,
    tags=["Multimodal Extraction"],
    summary="Extract claim from screenshot or document using Gemini Vision"
)
async def extract_from_image(
    file: UploadFile = File(...),
    context: Optional[str] = Form(None)
):
    """Uploads an image (screenshot, viral tweet, document) and extracts the verifiable claim."""
    service = get_service()
    try:
        contents = await file.read()
        pil_image = Image.open(io.BytesIO(contents))
        extracted = service.extract_claim_from_image(pil_image, context=context)
        return ExtractedClaimResponse(
            claim=extracted,
            origin_type="IMAGE",
            origin_detail=file.filename or "uploaded_image"
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("Error extracting claim from image")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze image: {str(exc)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
