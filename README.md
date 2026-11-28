# 🔍 TruthLens AI — Autonomous Multi-Agent Research & Fact-Checking System
### *Problem Statement PS03: Autonomous Cognitive Architecture for Verifiable Truth*

[![Streamlit](https://img.shields.io/badge/Streamlit-1.35.0+-FF4B4B?style=for-the-badge&logo=Streamlit&logoColor=white)](https://streamlit.io/)
[![Google Gemini](https://img.shields.io/badge/Google_Gemini-GenAI_2.5_/_3.1-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com/)
[![Tavily Search](https://img.shields.io/badge/Tavily-Live_Search_API-06B6D4?style=for-the-badge)](https://tavily.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-A855F7?style=for-the-badge)](LICENSE)

TruthLens AI is an autonomous, multi-agent cognitive system that deconstructs, investigates, cross-examines, and verifies complex claims, breaking news assertions, and research questions.

Unlike conventional single-prompt fact-checkers that hallucinate or rely on static training cuts, TruthLens deploys a coordinated team of **four specialized agents** coordinated via an enterprise Application Service Layer (`FactCheckService`). It searches the live web, segregates supporting vs. opposing evidence, computes transparent multi-factor confidence metrics, and generates an evidence-based fact-checking dossier with clickable source citations.

---

## 🌟 Enterprise Design & Platform Features

- **🖤 Sophisticated Enterprise Dark Theme:** Engineered with a refined Linear/Perplexity-inspired dark palette: `#0B0B0C` (main canvas), `#121214` (secondary background), `#18181B` (card surfaces), `#29292E` (borders), and `#F5F5F5` typography. Zero neon, glowing text, or purple gradients.
- **🖼️ Multimodal Photo & URL Fact-Checking:** 
  - **Photo Upload:** Upload screenshots of tweets, viral posts, news headlines, charts, or documents; Gemini Multimodal Vision automatically extracts the core verifiable assertion.
  - **Web URL Investigation:** Paste any article link; `WebScraper` fetches readable content and extracts the primary factual claim for investigation.
  - **Direct Text Claim:** Input any research question or statement directly.
- **🧭 Minimalist Top Navigation Header:** Clean, uncluttered header displaying only the geometric brand icon and **TruthLens AI** title without noisy pill boxes.
- **📜 Session Research History:** Full session persistence allowing researchers to review past queries, inspect previous dossiers with timestamps and verdicts, delete individual entries, or clear all history.
- **⚙️ Transparent Multi-Agent Activity Grid:** Real-time status cards tracking the 4 cognitive agents (`Research Agent`, `Evidence Agent`, `Verification Agent`, `Report Agent`) with subtle status states (`Pending`, `Running`, `Completed`, `Failed`) tied directly to real backend execution events.
- **🔬 Zero-Hallucination Source Traceability:** Every evidence item retains its original publication title, root domain, domain credibility flag, and clickable source URL.
- **⚖️ Supporting & Opposing Evidence Segregation:** Rigorously separates affirming evidence from debunking/opposing citations to eliminate confirmation bias.
- **📊 Non-Arbitrary Confidence Assessment:** Replaces arbitrary percentages with a transparent 4-factor mathematical audit:
  $$\text{Calibrated Score} = 0.35 \times \text{Reliability} + 0.25 \times \text{Relevance} + 0.25 \times \text{Agreement} + 0.15 \times \text{Quantity}$$
- **🏛️ Fact vs. Folklore Distinction:** Rigorously distinguishes established empirical facts from interpretations, commercial marketing, or historical wartime propaganda (e.g. WWII RAF carrot radar myth).
- **📋 10-Section Dossier Architecture & Export:** Investigated Claim, Final Verdict, Confidence Assessment, Executive Summary, Supporting Evidence, Opposing Evidence, Source Reliability Analysis, Potential Bias Analysis, Limitations, References, and one-click export to Markdown (`.md`) or JSON (`.json`).

---

## 🏗️ Clean Modular Architecture

```mermaid
flowchart TD
    User([User Request / Input]) --> UI[Frontend - Streamlit App]
    
    subgraph Frontend [frontend/]
        UI --> Components[Presentation Components & Styles]
    end

    subgraph ServiceLayer [backend/services/]
        UI -->|Clean Facade| Service[FactCheckService]
    end

    subgraph BackendOrchestration [backend/agents/]
        Service --> Orchestrator[AgentOrchestrator]
        Orchestrator --> ResearchAgent[Research Agent]
        Orchestrator --> EvidenceAgent[Evidence Agent]
        Orchestrator --> VerificationAgent[Verification Agent]
        Orchestrator --> ReportAgent[Report Agent]
    end

    subgraph ExternalTools [backend/tools/]
        ResearchAgent --> SearchEngine[SearchEngine Tavily / DDGS]
        Service --> WebScraper[WebScraper BeautifulSoup]
    end

    subgraph CoreEngine [backend/core/]
        ResearchAgent --> LLM[GeminiClient Vision & Text]
        EvidenceAgent --> LLM
        VerificationAgent --> LLM
        ReportAgent --> LLM
        Orchestrator --> Models[Pydantic Models]
    end

    ReportAgent --> FinalReport[FactCheckReport Dossier]
    FinalReport --> Service
    Service --> UI
```

---

## 📁 Repository Structure

```text
TruthLence/
│
├── frontend/                     # Modern Streamlit UI layer
│   ├── app.py                    # Main reactive Streamlit application
│   ├── components/               # Clean presentation widgets (presentation.py)
│   ├── styles/                   # Enterprise dark theme CSS (theme.py)
│   ├── pages/                    # Multi-page application extensions
│   └── assets/                   # Static icons and graphic assets
│
├── backend/                      # Decoupled core business & agent logic
│   ├── agents/                   # Autonomous cognitive agents
│   │   ├── research_agent.py     # Atomic claim decomposition & search planner
│   │   ├── evidence_agent.py     # Live web search harvester & stance classifier
│   │   ├── verification_agent.py # Forensic cross-checker & factor confidence evaluator
│   │   ├── report_agent.py       # Final dossier generator & consensus synthesizer
│   │   └── orchestrator.py       # Central pipeline manager & event dispatcher
│   ├── core/                     # Fundamental domain infrastructure
│   │   ├── models.py             # Pydantic schemas (SubClaim, EvidenceItem, FactCheckReport)
│   │   └── llm.py                # Google Gemini GenAI SDK wrapper with model fallback
│   ├── services/                 # High-level application service layer
│   │   └── fact_check_service.py # FactCheckService (investigate, vision extraction, status)
│   ├── tools/                    # Web search and scraping tools
│   │   ├── search_tools.py       # SearchEngine (Tavily AI Search + DDGS fallback)
│   │   └── scraper_tools.py      # WebScraper (article text extraction)
│   ├── utils/                    # Shared validation utilities
│   │   └── validators.py         # Claim and URL input validators
│   └── config.py                 # Centralized configuration & secret manager
│
├── ml_engine/                    # Machine learning research and datasets
│   ├── dataset/                  # Fact-checking training and benchmark datasets
│   ├── notebooks/                # Research and fine-tuning Jupyter notebooks
│   └── models/                   # Local ML checkpoints and models
│
├── tests/                        # Comprehensive test suite (43 Pytest tests)
│   ├── test_agents.py            # Tests for all 4 cognitive agents
│   ├── test_orchestrator.py      # Tests for agent orchestrator
│   ├── test_services.py          # Tests for FactCheckService facade
│   ├── test_models.py            # Tests for Pydantic data models
│   ├── test_llm.py               # Tests for Gemini LLM client
│   ├── test_search_tools.py      # Tests for Tavily and DuckDuckGo fallback
│   ├── test_scraper_tools.py     # Tests for HTML text extraction
│   ├── test_config.py            # Tests for configuration and secret masking
│   └── test_ui_components.py     # Tests for presentation components and CSS
│
├── run.py                        # Unified application entrypoint (Streamlit & Python)
├── app.py                        # Backwards-compatible proxy to frontend/app.py
├── config.py                     # Backwards-compatible proxy to backend/config.py
├── .env                          # Local credentials (excluded from git)
├── .env.example                  # Template configuration file
├── .gitignore                    # Git exclusion rules
├── pytest.ini                    # Pytest configuration
├── Dockerfile                    # Multi-stage production container
├── docker-compose.yml            # Docker Compose service definition
├── requirements.txt              # Production Python dependencies
└── README.md                     # Project documentation
```

---

## 🚀 Quickstart Guide

### 1. Clone & Configure Environment

```bash
git clone https://github.com/your-username/TruthLens.git
cd TruthLens

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure secrets
cp .env.example .env
```

Edit `.env` to include your free keys:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here  # Optional: falls back to DuckDuckGo
```

### 2. Run the Application

Execute either via Streamlit or standard Python:

```bash
# Recommended Streamlit command
streamlit run run.py

# Or via Python launcher
python run.py
```

The application will be live at `http://localhost:8501`.

### 3. Run the Automated Test Suite

```bash
pytest
```
Expected result: **43 passed in ~4 seconds** with 100% test pass rate.

### 4. Run via Docker Compose

```bash
docker-compose up --build
```

---

## 🔒 Security & Privacy

- **Zero Credential Leakage:** API credentials are strictly isolated in `backend/config.py` and never printed, logged, or exposed in UI state.
- **Safe HTML Sanitization:** Dynamic content is rigorously escaped via `html.escape()` preventing XSS attacks.
- **Traceable Real Citations:** All displayed evidence originates from genuine live web search results; no hallucinated or phantom URLs are tolerated.

---

## 📄 License

TruthLens AI is open-source software licensed under the **MIT License**.
