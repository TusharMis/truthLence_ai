"""
TruthLens AI - Enterprise Multi-Agent Research & Fact-Checking Platform
========================================================================
Design Direction: Linear, Perplexity, and Enterprise Research Systems.
Autonomous 4-Agent Pipeline:
- Research Agent (Decomposition & Live Web Intelligence)
- Evidence Agent (Stance Categorization & Authority Assessment)
- Verification Agent (Forensic Cross-Examination & Factor Scoring)
- Report Agent (Dossier Synthesis & Heuristic Evidence-Based Verdict)

Architecture:
- Pure presentation layer calling FactCheckService in backend.services
- Multimodal Vision & Web Investigation (Text, Image Upload, Webpage URL)
- Real agent execution monitoring with zero arbitrary/fake percentages
"""

import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from PIL import Image
import streamlit as st

# Ensure repository root is on sys.path regardless of entrypoint or cloud working dir
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import settings
from backend.services.fact_check_service import FactCheckService
from frontend.styles.theme import get_theme_css
from frontend.components.presentation import (
    safe_html,
    render_navbar,
    render_hero,
    render_header,
    render_agent_progress,
    render_investigation_progress,
    render_workflow_section,
    render_empty_state,
    render_empty_results,
    render_active_query_banner,
    render_verdict_card,
    render_confidence_assessment_card,
    render_executive_summary_card,
    render_subclaims_list,
    render_evidence_list,
    render_separated_evidence_lists,
    render_source_reliability_card,
    render_ml_signal_card,
    render_references_list,
    render_terminal_logs,
    build_markdown_dossier,
)

# 1. Page Configuration: Clean enterprise layout with collapsible history sidebar
st.set_page_config(
    page_title="TruthLens AI | AI Research Platform",
    page_icon="🔍",
    layout="centered",
    initial_sidebar_state="collapsed"
)


def get_service() -> FactCheckService:
    """Provides cached FactCheckService instance in session state."""
    if "fact_check_service" not in st.session_state:
        st.session_state.fact_check_service = FactCheckService()
    return st.session_state.fact_check_service


def init_session_state():
    """Initializes session state variables for clean UI reactivity and history persistence."""
    if "theme" not in st.session_state:
        st.session_state.theme = "dark"
    if "logs" not in st.session_state:
        st.session_state.logs = []
    if "current_step" not in st.session_state:
        st.session_state.current_step = "IDLE"
    if "report" not in st.session_state:
        st.session_state.report = None
    if "last_query" not in st.session_state:
        st.session_state.last_query = ""
    if "query_input_text" not in st.session_state:
        st.session_state.query_input_text = ""
    if "history" not in st.session_state:
        st.session_state.history = []
    if "error_step" not in st.session_state:
        st.session_state.error_step = None
    if "origin_type" not in st.session_state:
        st.session_state.origin_type = "TEXT"
    if "origin_detail" not in st.session_state:
        st.session_state.origin_detail = None


def validate_input(query: str) -> tuple[bool, str]:
    """
    Validates user query input.
    Returns (is_valid, error_message).
    """
    clean = query.strip()
    if not clean:
        return False, "Please enter a research question or factual statement to verify."
    if len(clean) < 10:
        return False, "The query is too short. Please provide at least 10 characters for substantive research."
    if len(clean.split()) < 3:
        return False, "Please enter at least 3 words to allow meaningful claim extraction."
    return True, ""


def render_sidebar_history():
    """Renders the Research History panel in Streamlit sidebar."""
    with st.sidebar:
        st.markdown("### Research History")

        # New Research quick action
        if st.button("＋ New Research", use_container_width=True):
            st.session_state.current_step = "IDLE"
            st.session_state.report = None
            st.session_state.logs = []
            st.session_state.last_query = ""
            st.session_state.query_input_text = ""
            st.session_state.main_query_area = ""
            st.session_state.origin_type = "TEXT"
            st.session_state.origin_detail = None
            st.rerun()

        st.markdown("<div style='margin-top: 0.75rem;'></div>", unsafe_allow_html=True)

        history = st.session_state.get("history", [])
        if not history:
            st.caption("No previous research in this session.")
        else:
            for idx, item in enumerate(history):
                col_item, col_del = st.columns([5, 1])
                with col_item:
                    q_text = item["query"]
                    display_text = (q_text[:32] + "...") if len(q_text) > 32 else q_text
                    origin_icon = "🖼️ " if item.get("origin_type") == "IMAGE" else ("🔗 " if item.get("origin_type") == "URL" else "📄 ")
                    btn_label = f"{origin_icon}{display_text}\n{item['timestamp']}"
                    if st.button(btn_label, key=f"hist_{item['id']}", use_container_width=True):
                        st.session_state.report = item["report"]
                        st.session_state.last_query = item["query"]
                        st.session_state.logs = item.get("logs", [])
                        st.session_state.current_step = "DONE"
                        st.session_state.query_input_text = item["query"]
                        st.session_state.main_query_area = item["query"]
                        st.session_state.origin_type = item.get("origin_type", "TEXT")
                        st.session_state.origin_detail = item.get("origin_detail")
                        st.rerun()
                with col_del:
                    if st.button("✕", key=f"del_{item['id']}", help="Delete research item"):
                        st.session_state.history = [h for h in history if h["id"] != item["id"]]
                        if st.session_state.last_query == item["query"]:
                            st.session_state.report = None
                            st.session_state.current_step = "IDLE"
                        st.rerun()

            st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
            if st.button("Clear All History", use_container_width=True):
                st.session_state.history = []
                st.rerun()


def main():
    """Main application loop."""
    init_session_state()
    service = get_service()

    # Inject Enterprise Dark Theme CSS
    st.markdown(get_theme_css("dark"), unsafe_allow_html=True)

    # Render History Sidebar
    render_sidebar_history()

    # Clean Top Navigation Bar
    render_navbar(
        active_model=settings.gemini_model,
        search_engine=settings.search_engine
    )

    # Minimal Hero Section
    render_hero()

    # -------------------------------------------------------------------------
    # Multimodal Research Input Modes (Text Claim / Upload Photo / Web URL)
    # -------------------------------------------------------------------------
    selected_mode = st.radio(
        "Input Mode",
        options=["📝 Text Claim", "🖼️ Upload Photo", "🔗 Web URL"],
        horizontal=True,
        label_visibility="collapsed",
        key="research_input_mode_radio"
    )

    active_origin_type = "TEXT"
    active_origin_detail = None
    uploaded_image_pil = None
    target_url = None

    if selected_mode == "📝 Text Claim":
        query_text = st.text_area(
            label="Research question or claim",
            value=st.session_state.query_input_text,
            placeholder="Enter a research question or paste a claim to investigate...",
            height=105,
            label_visibility="collapsed",
            key="main_query_area"
        )
        active_origin_type = "TEXT"
        active_origin_detail = None

    elif selected_mode == "🖼️ Upload Photo":
        st.markdown(
            "<div style='font-size: 0.82rem; color: #A1A1AA; margin-bottom: 0.45rem;'>"
            "Upload an image or screenshot (headline, infographic, tweet, chart, or document). "
            "Gemini Vision will extract the central verifiable claim."
            "</div>",
            unsafe_allow_html=True
        )
        uploaded_image_file = st.file_uploader(
            "Upload Image or Screenshot",
            type=["png", "jpg", "jpeg", "webp"],
            label_visibility="collapsed",
            key="image_file_uploader"
        )

        img_context = st.text_input(
            "Optional context or question about this image:",
            placeholder="e.g. Focus on the headline claim or casualty statistic",
            key="image_context_field"
        )

        if uploaded_image_file:
            try:
                uploaded_image_pil = Image.open(uploaded_image_file)
                col_img_prev, col_img_info = st.columns([1.1, 2.9])
                with col_img_prev:
                    st.image(uploaded_image_pil, caption=uploaded_image_file.name, use_container_width=True)
                with col_img_info:
                    st.markdown(f"**Image:** `{uploaded_image_file.name}` ({uploaded_image_pil.size[0]}×{uploaded_image_pil.size[1]}px)")
                    if st.button("🔍 Extract Claim from Image", key="btn_extract_img_explicit"):
                        if not settings.is_gemini_connected:
                            st.error("Gemini API key is required for image analysis.")
                        else:
                            with st.spinner("Analyzing image with Gemini Vision..."):
                                try:
                                    extracted = service.extract_claim_from_image(uploaded_image_pil, img_context)
                                    st.session_state.query_input_text = extracted
                                    st.session_state.main_query_area = extracted
                                    st.success("Claim extracted! You can review or edit it below:")
                                except Exception as e:
                                    st.error(f"Image analysis failed: {e}")
            except Exception as e:
                st.error(f"Failed to process image: {e}")

        query_text = st.text_area(
            label="Extracted claim from image to verify",
            value=st.session_state.query_input_text,
            placeholder="Extracted claim from photo will appear here, or you can write a statement...",
            height=85,
            key="main_query_area"
        )
        active_origin_type = "IMAGE"
        active_origin_detail = uploaded_image_file.name if uploaded_image_file else "Uploaded Photo"

    else:  # "🔗 Web URL"
        st.markdown(
            "<div style='font-size: 0.82rem; color: #A1A1AA; margin-bottom: 0.45rem;'>"
            "Paste an article or webpage link. WebScraper will fetch its readable content "
            "and Gemini will isolate the central assertion for investigation."
            "</div>",
            unsafe_allow_html=True
        )
        col_u1, col_u2 = st.columns([3.2, 1.2])
        with col_u1:
            target_url = st.text_input(
                "Webpage or Article URL",
                placeholder="https://example.com/breaking-news-article...",
                label_visibility="collapsed",
                key="url_input_box"
            )
        with col_u2:
            extract_url_btn = st.button("🔍 Fetch & Extract", key="btn_fetch_url", use_container_width=True)

        url_context = st.text_input(
            "Optional focus regarding this URL:",
            placeholder="e.g. Focus on whether the headline statement is verified",
            key="url_context_box"
        )

        if extract_url_btn:
            clean_url = (target_url or "").strip()
            if not clean_url:
                st.warning("Please enter a valid URL to investigate.")
            elif not clean_url.startswith("http://") and not clean_url.startswith("https://"):
                st.error("Please enter a full URL starting with http:// or https://")
            elif not settings.is_gemini_connected:
                st.error("Gemini API key is required to analyze webpage content.")
            else:
                with st.spinner(f"Fetching webpage content from {clean_url}..."):
                    try:
                        extracted = service.extract_claim_from_url(clean_url, url_context)
                        st.session_state.query_input_text = extracted
                        st.session_state.main_query_area = extracted
                        st.success("Primary claim extracted from article! Review or edit below:")
                    except Exception as e:
                        st.error(f"URL extraction failed: {e}")

        query_text = st.text_area(
            label="Extracted claim from URL to verify",
            value=st.session_state.query_input_text,
            placeholder="Extracted central claim from webpage will appear here, or you can write a statement...",
            height=85,
            key="main_query_area"
        )
        active_origin_type = "URL"
        active_origin_detail = (target_url or "").strip() or "Web URL"

    # Action Controls: "✦ Research & Verify" & "Clear"
    col_act1, col_act2 = st.columns([3, 1])
    with col_act1:
        verify_clicked = st.button(
            "✦ Research & Verify",
            use_container_width=True,
            type="primary"
        )
    with col_act2:
        clear_clicked = st.button("Clear", use_container_width=True)

    if clear_clicked:
        st.session_state.logs = []
        st.session_state.current_step = "IDLE"
        st.session_state.report = None
        st.session_state.last_query = ""
        st.session_state.query_input_text = ""
        st.session_state.main_query_area = ""
        st.session_state.error_step = None
        st.session_state.origin_type = "TEXT"
        st.session_state.origin_detail = None
        st.rerun()

    # Dynamic Agent Execution Grid
    progress_placeholder = st.empty()
    if st.session_state.current_step != "IDLE":
        with progress_placeholder.container():
            render_agent_progress(
                current_step=st.session_state.current_step,
                error_step=st.session_state.error_step
            )

    # Action Execution: Validation, Extraction & Multi-Agent Orchestration
    if verify_clicked:
        active_query = query_text.strip() if query_text else st.session_state.query_input_text.strip()

        # Auto-extract from Image if user clicked Verify with an uploaded image and empty text
        if not active_query and selected_mode == "🖼️ Upload Photo" and uploaded_image_pil:
            if not settings.is_gemini_connected:
                st.error("Gemini API key is required for image analysis.")
            else:
                with st.spinner("Extracting claim from uploaded photo..."):
                    try:
                        active_query = service.extract_claim_from_image(uploaded_image_pil, img_context).strip()
                        st.session_state.query_input_text = active_query
                        st.session_state.main_query_area = active_query
                    except Exception as e:
                        st.error(f"Image claim extraction failed: {e}")

        # Auto-extract from URL if user clicked Verify with a URL and empty text
        elif not active_query and selected_mode == "🔗 Web URL" and target_url and target_url.strip():
            clean_url = target_url.strip()
            if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
                st.error("Please enter a valid URL starting with http:// or https://")
            elif not settings.is_gemini_connected:
                st.error("Gemini API key is required to analyze webpage content.")
            else:
                with st.spinner(f"Fetching webpage content from {clean_url}..."):
                    try:
                        active_query = service.extract_claim_from_url(clean_url, url_context).strip()
                        st.session_state.query_input_text = active_query
                        st.session_state.main_query_area = active_query
                    except Exception as e:
                        st.error(f"URL extraction failed: {e}")

        is_valid, validation_msg = validate_input(active_query)

        if not is_valid:
            st.error(f"⚠️ **Input Required:** {validation_msg}")
        elif not settings.is_gemini_connected:
            st.error(
                "🚫 **Gemini API Not Configured:** `GEMINI_API_KEY` was not found in your environment.\n\n"
                "• **Local Development:** Add `GEMINI_API_KEY=your_key` to `.env` in the project root.\n"
                "• **Streamlit Cloud:** Add `GEMINI_API_KEY = \"your_key\"` under **App Settings → Secrets**.\n\n"
                "Get a free Gemini API key at [Google AI Studio](https://aistudio.google.com/app/apikey)."
            )
        else:
            # Inputs & API key verified!
            st.session_state.last_query = active_query.strip()
            st.session_state.current_step = "RESEARCH"
            st.session_state.error_step = None
            st.session_state.origin_type = active_origin_type
            st.session_state.origin_detail = active_origin_detail
            st.session_state.logs = [
                f"[System] Initiated multi-agent investigation: '{active_query.strip()[:65]}...'",
                f"[System] Origin: {active_origin_type} ({active_origin_detail or 'Direct Input'})",
                f"[System] Reasoning Model: {settings.gemini_model} | Search Engine: {settings.search_engine}"
            ]
            with progress_placeholder.container():
                render_agent_progress("RESEARCH")

            # Execute real pipeline with real stage callbacks via FactCheckService
            with st.status("🔍 Autonomous Multi-Agent Investigation in Progress...", expanded=True) as status_box:
                def progress_handler(step_name: str, detail_message: str):
                    st.session_state.current_step = step_name
                    st.session_state.logs.append(f"[{step_name}] {detail_message}")
                    with progress_placeholder.container():
                        render_agent_progress(step_name)
                    status_box.write(f"**[{step_name}]** {detail_message}")

                try:
                    final_report = service.investigate(
                        claim=active_query.strip(),
                        progress_callback=progress_handler,
                        origin_type=active_origin_type,
                        origin_detail=active_origin_detail
                    )
                    st.session_state.report = final_report
                    st.session_state.current_step = "DONE"
                    with progress_placeholder.container():
                        render_agent_progress("DONE")

                    # Add to session research history
                    st.session_state.history.insert(0, {
                        "id": str(uuid.uuid4())[:8],
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "query": active_query.strip(),
                        "report": final_report,
                        "logs": list(st.session_state.logs),
                        "verdict": final_report.verdict,
                        "origin_type": active_origin_type,
                        "origin_detail": active_origin_detail
                    })

                    conf_display = f"{int(final_report.confidence_score * 100)}%"
                    if final_report.confidence_assessment and final_report.confidence_assessment.qualitative_level:
                        conf_display += f" [{final_report.confidence_assessment.qualitative_level}]"

                    status_box.update(
                        label=f"✅ Fact-Check Complete: {final_report.verdict} ({conf_display} Confidence)",
                        state="complete",
                        expanded=False
                    )
                except Exception as e:
                    st.session_state.error_step = st.session_state.current_step
                    status_box.update(label="❌ Investigation Failed", state="error", expanded=True)
                    st.error(f"An error occurred during multi-agent analysis: {type(e).__name__} - {e}")

    # Results Dashboard
    st.markdown("<div style='margin-top: 2rem;'></div>", unsafe_allow_html=True)
    st.markdown("### Investigation Results & Evidence Dossier")

    tab_report, tab_evidence, tab_claims, tab_refs, tab_logs = st.tabs([
        "Verified Report",
        "Evidence Matrix",
        "Sub-Claims Analysis",
        "Sources & Citations",
        "Execution Stream"
    ])

    report = st.session_state.report

    with tab_report:
        if not report:
            render_empty_state()
        else:
            # 1. Investigated Claim Banner (with origin metadata)
            render_active_query_banner(
                report.claim,
                getattr(report, "origin_type", "TEXT"),
                getattr(report, "origin_detail", None)
            )

            # 2. Official Verdict
            qual_lvl = report.confidence_assessment.qualitative_level if report.confidence_assessment else None
            suff_lvl = report.confidence_assessment.sufficiency_status if report.confidence_assessment else None
            raw_heur = getattr(report.confidence_assessment, "raw_heuristic_score", None) if report.confidence_assessment else None
            render_verdict_card(report.verdict, report.confidence_score, qual_lvl, suff_lvl, raw_heur)

            # 3. Transparent Multi-Factor Confidence Assessment
            render_confidence_assessment_card(report.confidence_assessment, report.confidence_score)

            # 4. Executive Summary with Historical Nuance, Bias & Limitations
            render_executive_summary_card(
                summary=report.executive_summary,
                historical_nuance=report.historical_nuance_analysis,
                biases=report.potential_biases,
                limitations=report.limitations
            )

            # 5. Source Credibility, Deduplication & Independence Audit
            render_source_reliability_card(
                report.source_reliability_analysis,
                report.evidence_sources,
                getattr(report, "source_audit", None)
            )

            # 6. Supplementary ML Signal (Experimental, strictly separate from official verdict)
            render_ml_signal_card(getattr(report, "ml_signal", None))

    with tab_evidence:
        if not report:
            render_empty_state()
        else:
            st.caption(
                "Authentic citations harvested by Research Agent and classified by Evidence Agent. "
                "Supporting and opposing sources are rigorously segregated to eliminate confirmation bias."
            )
            render_separated_evidence_lists(
                supporting_items=report.supporting_evidence or [e for e in report.evidence_sources if e.stance_tag == "SUPPORTING" and not getattr(e, "is_duplicate", False)],
                opposing_items=report.opposing_evidence or [e for e in report.evidence_sources if e.stance_tag == "OPPOSING" and not getattr(e, "is_duplicate", False)],
                context_items=getattr(report, "neutral_evidence", None) or report.context_evidence or [e for e in report.evidence_sources if e.stance_tag in ("NEUTRAL", "CONTEXT") and not getattr(e, "is_duplicate", False)]
            )

    with tab_claims:
        if not report:
            render_empty_state()
        else:
            st.caption(
                "Atomic propositions decomposed by Research Agent and cross-examined by Verification Agent."
            )
            render_subclaims_list(report.verifications)

    with tab_refs:
        if not report:
            render_empty_state()
        else:
            render_references_list(
                references=report.references,
                evidence=report.evidence_sources
            )

            # Professional Dossier Export Options (Markdown & JSON)
            st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
            st.markdown("#### Export Dossier")
            col_exp1, col_exp2 = st.columns(2)

            # Markdown Report Generator (canonical helper shared with UI & audit checks)
            md_content = build_markdown_dossier(report)

            with col_exp1:
                st.download_button(
                    label="📥 Download Report (.md)",
                    data=md_content,
                    file_name=f"truthlens_dossier_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown",
                    use_container_width=True
                )

            with col_exp2:
                st.download_button(
                    label="📥 Download JSON (.json)",
                    data=report.model_dump_json(indent=2),
                    file_name=f"truthlens_dossier_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json",
                    use_container_width=True
                )

    with tab_logs:
        render_terminal_logs(st.session_state.logs)


if __name__ == "__main__":
    main()
