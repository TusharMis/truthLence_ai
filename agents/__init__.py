"""
Proxy to backend.agents
"""
from backend.agents import (
    ResearchAgent,
    EvidenceAgent,
    VerificationAgent,
    ReportAgent,
    AgentOrchestrator,
)

__all__ = [
    "ResearchAgent",
    "EvidenceAgent",
    "VerificationAgent",
    "ReportAgent",
    "AgentOrchestrator",
]
