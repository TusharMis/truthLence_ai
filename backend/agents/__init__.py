"""
TruthLens AI - Backend Agents Package
=====================================
Multi-agent pipeline for autonomous evidence gathering, stance detection,
cross-examination, and comprehensive fact verification.
"""

from backend.agents.research_agent import ResearchAgent
from backend.agents.evidence_agent import EvidenceAgent
from backend.agents.verification_agent import VerificationAgent
from backend.agents.report_agent import ReportAgent
from backend.agents.orchestrator import AgentOrchestrator

__all__ = [
    "ResearchAgent",
    "EvidenceAgent",
    "VerificationAgent",
    "ReportAgent",
    "AgentOrchestrator",
]
