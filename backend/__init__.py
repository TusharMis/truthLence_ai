"""
TruthLens AI - Backend Architecture Package
===========================================
Modular cognitive architecture containing:
- config: Centralized settings and zero-trust credential manager
- core: Typed Pydantic data schemas and LLM clients
- agents: Specialized cognitive agents (Research, Evidence, Verification, Report) and Orchestrator
- services: Application service layer decoupling frontend from agent business logic
- tools: External search and web scraping integrations
- utils: Input validation and sanitization utilities
"""

from .config import settings, Settings

__all__ = ["settings", "Settings"]
