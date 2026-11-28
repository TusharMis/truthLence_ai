"""
TruthLens AI - Enterprise UI Presentation Components
=====================================================
Professional, enterprise-grade components:
- Zero purple/violet gradients or neon glowing text
- Minimalist Linear/Perplexity-inspired dark interface
- Real multi-agent execution tracking (Research, Evidence, Verification, Report)
- Safe HTML rendering with html.escape() for dynamic user/web content
- Strict CommonMark compliance (zero 4-space indentation leakage)
"""

import html
from typing import List, Optional
import streamlit as st

from backend.core.models import (
    EvidenceItem,
    SubClaimVerification,
    FactCheckReport,
    ConfidenceAssessment,
)


def safe_html(content: str) -> None:
    """
    Renders application-generated HTML safely.
    Strips leading and trailing whitespace on every line to guarantee
    CommonMark's 4-space indented code block rule is NEVER triggered.
    """
    clean_lines = [line.strip() for line in content.strip().splitlines() if line.strip()]
    st.markdown("\n".join(clean_lines), unsafe_allow_html=True)


def render_navbar(active_model: str = "gemini-2.5-flash", search_engine: str = "tavily") -> None:
    """
    Renders clean, professional top navigation header without cluttered pill boxes.
    """
    icon_svg = """
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="11" cy="11" r="8"></circle>
        <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
        <path d="m9 11 2 2 4-4"></path>
    </svg>
    """

    safe_html(
        f"""
        <div class="navbar-container">
            <div class="navbar-brand">
                <div class="navbar-brand-icon">
                    {icon_svg}
                </div>
                <span class="navbar-brand-name">TruthLens AI</span>
            </div>
        </div>
        """
    )


def render_hero() -> None:
    """
    Renders the minimal research-focused hero section:
    Main heading: "Research. Verify. Understand."
    Subtitle: "An intelligent multi-agent platform for evidence-based research and fact verification."
    """
    safe_html(
        """
        <div class="hero-wrapper">
            <h1 class="hero-heading">Research. Verify. Understand.</h1>
            <p class="hero-subtitle">
                An intelligent multi-agent platform for evidence-based research and fact verification.
            </p>
        </div>
        """
    )


def render_header() -> None:
    """Backwards-compatible alias for render_hero."""
    render_hero()


def render_agent_progress(current_step: str = "IDLE", error_step: Optional[str] = None) -> None:
    """
    Renders real-time agent execution status without simulated percentages.
    Directly reflects the 4 active agents:
    1. Research Agent: Searching for relevant information & gathering web evidence.
    2. Evidence Agent: Extracting evidence & evaluating source relevance.
    3. Verification Agent: Cross-checking claims & evaluating supporting/contradicting evidence.
    4. Report Agent: Preparing final report & organizing findings/citations.
    """
    if current_step == "IDLE":
        return

    agents = [
        {
            "id": "RESEARCH",
            "name": "Research Agent",
            "desc": "Searching web intelligence and decomposing atomic claims."
        },
        {
            "id": "EVIDENCE",
            "name": "Evidence Agent",
            "desc": "Extracting evidence excerpts and assessing source relevance."
        },
        {
            "id": "VERIFICATION",
            "name": "Verification Agent",
            "desc": "Cross-checking claims and calculating calibrated confidence."
        },
        {
            "id": "REPORT",
            "name": "Report Agent",
            "desc": "Synthesizing consensus verdict and compiling audit dossier."
        },
    ]

    order = {"RESEARCH": 0, "EVIDENCE": 1, "VERIFICATION": 2, "REPORT": 3, "DONE": 4}
    active_idx = order.get(current_step, -1)

    cards_html = []
    for idx, ag in enumerate(agents):
        if error_step and ag["id"] == error_step:
            status = "FAILED"
            card_class = "agent-card status-failed"
            tag_class = "agent-status-tag tag-failed"
        elif current_step == "DONE" or (active_idx >= 0 and idx < active_idx):
            status = "COMPLETED"
            card_class = "agent-card status-completed"
            tag_class = "agent-status-tag tag-completed"
        elif idx == active_idx:
            status = "RUNNING"
            card_class = "agent-card status-running"
            tag_class = "agent-status-tag tag-running"
        else:
            status = "PENDING"
            card_class = "agent-card status-pending"
            tag_class = "agent-status-tag tag-pending"

        cards_html.append(
            f"""
            <div class="{card_class}">
                <div>
                    <div class="agent-card-header">
                        <span class="agent-name">{html.escape(ag["name"])}</span>
                        <span class="{tag_class}">{status}</span>
                    </div>
                    <div class="agent-desc">{html.escape(ag["desc"])}</div>
                </div>
            </div>
            """
        )

    safe_html(f'<div class="agent-grid">{"".join(cards_html)}</div>')


def render_investigation_progress(current_step: str = "IDLE") -> None:
    """Backwards-compatible alias for render_agent_progress."""
    render_agent_progress(current_step)


def render_workflow_section(active_step: str = "IDLE") -> None:
    """Backwards-compatible alias."""
    render_agent_progress(active_step)


def render_empty_state() -> None:
    """Renders minimal awaiting-investigation state."""
    safe_html(
        """
        <div class="card-section" style="text-align: center; padding: 3rem 1.5rem; color: #71717A;">
            <div style="font-size: 0.92rem; font-weight: 500; color: #A1A1AA; margin-bottom: 0.35rem;">
                No Active Investigation
            </div>
            <div style="font-size: 0.82rem; max-width: 480px; margin: 0 auto; line-height: 1.5;">
                Enter a research question or factual assertion above and click <strong>Research & Verify</strong> to deploy the multi-agent cognitive pipeline.
            </div>
        </div>
        """
    )


def render_empty_results() -> None:
    """Backwards-compatible alias for render_empty_state."""
    render_empty_state()


def render_active_query_banner(query: str, origin_type: str = "TEXT", origin_detail: Optional[str] = None) -> None:
    """Renders clean banner with active investigated claim and origin context."""
    esc_query = html.escape(str(query).strip())
    origin_badge = ""
    if origin_type == "IMAGE":
        esc_det = html.escape(origin_detail or "Uploaded Image")
        origin_badge = f'<div style="font-size: 0.72rem; color: #38BDF8; font-family: monospace; margin-top: 0.4rem;">INPUT ORIGIN: Photo Upload ({esc_det})</div>'
    elif origin_type == "URL":
        esc_det = html.escape(origin_detail or "Webpage URL")
        origin_badge = f'<div style="font-size: 0.72rem; color: #38BDF8; font-family: monospace; margin-top: 0.4rem;">INPUT ORIGIN: Webpage URL ({esc_det})</div>'

    safe_html(
        f"""
        <div class="card-section">
            <div class="section-label">Investigated Research Query</div>
            <div style="font-size: 1.05rem; font-weight: 600; color: #F5F5F5; line-height: 1.45;">
                "{esc_query}"
            </div>
            {origin_badge}
        </div>
        """
    )


def render_verdict_card(
    verdict: str,
    confidence_score: float,
    qualitative_level: Optional[str] = None
) -> None:
    """
    Renders linear-style verdict badge and calibrated confidence score.
    """
    verdict_clean = html.escape(str(verdict).strip())
    verdict_upper = verdict_clean.upper()

    if "TRUE" in verdict_upper and "MOSTLY" not in verdict_upper and "HALF" not in verdict_upper:
        badge_cls = "verdict-tag true"
    elif "FALSE" in verdict_upper or "DEBUNKED" in verdict_upper:
        badge_cls = "verdict-tag false"
    elif "MIXED" in verdict_upper or "HALF" in verdict_upper or "MOSTLY" in verdict_upper:
        badge_cls = "verdict-tag mixed"
    else:
        badge_cls = "verdict-tag unverified"

    qual_str = html.escape(qualitative_level.upper()) if qualitative_level else "MODERATE"
    conf_pct = int(confidence_score * 100) if confidence_score is not None else 50

    safe_html(
        f"""
        <div class="verdict-box">
            <div class="verdict-left">
                <span class="section-label">Official Finding</span>
                <span class="{badge_cls}">{verdict_clean}</span>
            </div>
            <div class="verdict-score">
                <div class="score-num">{conf_pct}%</div>
                <div class="score-lbl">CONFIDENCE ({qual_str})</div>
            </div>
        </div>
        """
    )


def render_confidence_assessment_card(
    assessment: Optional[ConfidenceAssessment],
    confidence_score: float
) -> None:
    """
    Renders transparent 4-factor confidence audit:
    - Source Reliability (35%)
    - Source Relevance (25%)
    - Consensus Agreement (25%)
    - Evidence Quantity (15%)
    """
    if not assessment:
        conf_pct = int(confidence_score * 100)
        safe_html(
            f"""
            <div class="card-section">
                <div class="section-label">Confidence Assessment</div>
                <div style="font-size: 0.9rem; color: #F5F5F5;">
                    Calibrated metric: <strong>{conf_pct}%</strong>
                </div>
            </div>
            """
        )
        return

    qual_level = html.escape(assessment.qualitative_level.upper())
    rel_pct = int(assessment.source_reliability_score * 100)
    rev_pct = int(assessment.source_relevance_score * 100)
    agr_pct = int(assessment.consensus_agreement_score * 100)
    qty_pct = int(assessment.evidence_quantity_score * 100)
    score_pct = int(assessment.calculated_score * 100) if assessment.calculated_score is not None else int(confidence_score * 100)

    esc_explanation = html.escape(assessment.score_explanation)
    esc_limitations = html.escape(assessment.limitations)

    safe_html(
        f"""
        <div class="card-section">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.65rem;">
                <span class="section-label">Multi-Factor Confidence Audit</span>
                <span style="font-size: 0.75rem; font-family: 'JetBrains Mono', monospace; color: #A1A1AA;">
                    LEVEL: {qual_level} ({score_pct}%)
                </span>
            </div>

            <div class="factor-grid">
                <div class="factor-item">
                    <div class="factor-header">Reliability (35%)</div>
                    <div class="factor-val">{rel_pct}%</div>
                    <div class="factor-desc">Academic & gov domain trust</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Relevance (25%)</div>
                    <div class="factor-val">{rev_pct}%</div>
                    <div class="factor-desc">Direct correspondence to claim</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Agreement (25%)</div>
                    <div class="factor-val">{agr_pct}%</div>
                    <div class="factor-desc">Consensus across sources</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Quantity (15%)</div>
                    <div class="factor-val">{qty_pct}%</div>
                    <div class="factor-desc">Sample diversity & depth</div>
                </div>
            </div>

            <div style="font-size: 0.84rem; line-height: 1.5; margin-top: 0.75rem; color: #D4D4D8;">
                <strong style="color: #F5F5F5;">Calculation Audit:</strong> {esc_explanation}
            </div>

            <div style="font-size: 0.8rem; line-height: 1.45; margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid #202024; color: #A1A1AA;">
                <strong style="color: #71717A;">Identified Limitations:</strong> {esc_limitations}
            </div>
        </div>
        """
    )


def render_executive_summary_card(
    summary: str,
    historical_nuance: Optional[str] = None,
    biases: Optional[str] = None,
    limitations: Optional[str] = None
) -> None:
    """Renders executive summary with dedicated historical nuance and bias sections."""
    esc_summary = html.escape(summary).replace("\n\n", "<br><br>").replace("\n", "<br>")

    historical_html = ""
    if historical_nuance:
        esc_hist = html.escape(historical_nuance).replace("\n\n", "<br><br>").replace("\n", "<br>")
        historical_html = f"""
        <div style="margin-top: 1rem; padding-top: 0.85rem; border-top: 1px solid #202024;">
            <div class="section-label" style="color: #A1A1AA;">Historical Nuance & Folklore Analysis</div>
            <div style="font-size: 0.86rem; line-height: 1.55; color: #D4D4D8;">{esc_hist}</div>
        </div>
        """

    bias_html = ""
    if biases:
        esc_bias = html.escape(biases)
        bias_html = f"""
        <div style="margin-top: 0.85rem; padding-top: 0.85rem; border-top: 1px solid #202024;">
            <div class="section-label" style="color: #A1A1AA;">Potential Bias & Reporting Angle</div>
            <div style="font-size: 0.84rem; line-height: 1.5; color: #A1A1AA;">{esc_bias}</div>
        </div>
        """

    limitations_html = ""
    if limitations:
        esc_limit = html.escape(limitations)
        limitations_html = f"""
        <div style="margin-top: 0.85rem; padding-top: 0.85rem; border-top: 1px solid #202024;">
            <div class="section-label" style="color: #71717A;">Research Constraints & Data Bounds</div>
            <div style="font-size: 0.82rem; line-height: 1.45; color: #71717A;">{esc_limit}</div>
        </div>
        """

    safe_html(
        f"""
        <div class="card-section">
            <div class="section-label">Executive Findings Summary</div>
            <div style="font-size: 0.92rem; line-height: 1.65; color: #E4E4E7;">
                {esc_summary}
            </div>
            {historical_html}
            {bias_html}
            {limitations_html}
        </div>
        """
    )


def render_subclaims_list(verifications: List[SubClaimVerification]) -> None:
    """Renders decomposed atomic propositions with individual stances and reasoning."""
    if not verifications:
        st.info("No sub-claim verifications recorded.")
        return

    for v in verifications:
        esc_statement = html.escape(v.subclaim_statement)
        esc_reasoning = html.escape(v.reasoning)
        stance = v.stance.upper()

        if stance == "SUPPORTS":
            badge = '<span class="agent-status-tag tag-completed">SUPPORTS</span>'
        elif stance == "REFUTES":
            badge = '<span class="agent-status-tag tag-failed">REFUTES</span>'
        elif stance == "MIXED":
            badge = '<span class="agent-status-tag" style="background: #2D1C04; color: #FBBF24; border: 1px solid #78350F;">MIXED</span>'
        else:
            badge = '<span class="agent-status-tag tag-pending">INCONCLUSIVE</span>'

        conf_pct = int(v.confidence_score * 100)

        urls_html = ""
        if v.supporting_urls:
            links = []
            for u in v.supporting_urls[:3]:
                esc_u = html.escape(u)
                links.append(f'<a href="{esc_u}" target="_blank" style="color: #38BDF8; margin-right: 0.75rem;">{esc_u[:45]}...</a>')
            urls_html = f'<div style="font-size: 0.74rem; margin-top: 0.5rem; color: #71717A;">Citations: {" ".join(links)}</div>'

        safe_html(
            f"""
            <div class="subclaim-entry">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.4rem;">
                    <span style="font-size: 0.72rem; font-family: 'JetBrains Mono', monospace; color: #71717A;">
                        PROPOSITION {html.escape(v.subclaim_id)}
                    </span>
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        {badge}
                        <span style="font-size: 0.72rem; font-family: 'JetBrains Mono', monospace; color: #A1A1AA;">
                            {conf_pct}%
                        </span>
                    </div>
                </div>
                <div style="font-size: 0.92rem; font-weight: 600; color: #F5F5F5; margin-bottom: 0.45rem; line-height: 1.4;">
                    "{esc_statement}"
                </div>
                <div style="font-size: 0.82rem; color: #A1A1AA; line-height: 1.5; background: #121214; padding: 0.65rem; border-radius: 4px; border: 1px solid #202024;">
                    <strong style="color: #D4D4D8;">Reasoning:</strong> {esc_reasoning}
                </div>
                {urls_html}
            </div>
            """
        )


def render_separated_evidence_lists(
    supporting_items: List[EvidenceItem],
    opposing_items: List[EvidenceItem],
    context_items: Optional[List[EvidenceItem]] = None
) -> None:
    """
    Renders supporting, opposing, and context evidence with full source traceability.
    Only authentic web citations from the pipeline are displayed.
    """
    context_items = context_items or []

    def render_group(items: List[EvidenceItem], stance_type: str, title_str: str, color_hex: str):
        safe_html(
            f"""
            <div style="margin-top: 1.25rem; margin-bottom: 0.65rem; display: flex; justify-content: space-between; align-items: center;">
                <span class="section-label" style="color: {color_hex}; margin: 0;">
                    {title_str} ({len(items)})
                </span>
            </div>
            """
        )
        if not items:
            st.info(f"No {stance_type.lower()} citations recorded in retrieved web intelligence.")
            return

        for item in items:
            esc_title = html.escape(str(item.title))
            esc_url = html.escape(str(item.url))
            esc_domain = html.escape(str(item.domain))
            esc_snippet = html.escape(str(item.snippet))

            trust_badge = '<span class="badge-trust">VERIFIED DOMAIN</span>' if item.is_trusted_domain else ''
            entry_cls = f"evidence-entry {stance_type.lower()}"

            safe_html(
                f"""
                <div class="{entry_cls}">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem;">
                        <a href="{esc_url}" target="_blank" class="evidence-title">{esc_title} ↗</a>
                        {trust_badge}
                    </div>
                    <div class="evidence-meta">
                        <span>DOMAIN: {esc_domain}</span>
                        <span>•</span>
                        <a href="{esc_url}" target="_blank">View Original Source</a>
                    </div>
                    <div class="evidence-snippet">
                        "{esc_snippet}"
                    </div>
                </div>
                """
            )

    # 1. Supporting Evidence
    render_group(supporting_items, "SUPPORTING", "Supporting Evidence", "#34D399")

    # 2. Opposing Evidence
    render_group(opposing_items, "OPPOSING", "Opposing & Debunking Evidence", "#F87171")

    # 3. Context Citations
    if context_items:
        render_group(context_items, "CONTEXT", "Background Context & Historical Nuance", "#A1A1AA")


def render_evidence_list(evidence_items: List[EvidenceItem]) -> None:
    """Backwards-compatible helper."""
    supporting = [e for e in evidence_items if getattr(e, "stance_tag", "SUPPORTING") == "SUPPORTING"]
    opposing = [e for e in evidence_items if getattr(e, "stance_tag", "SUPPORTING") == "OPPOSING"]
    context = [e for e in evidence_items if getattr(e, "stance_tag", "SUPPORTING") == "CONTEXT"]
    render_separated_evidence_lists(supporting, opposing, context)


def render_source_reliability_card(
    source_analysis: Optional[str],
    evidence: List[EvidenceItem]
) -> None:
    """Renders domain credibility audit breakdown."""
    total = len(evidence)
    trusted_count = sum(1 for e in evidence if e.is_trusted_domain)
    trusted_pct = int((trusted_count / max(1, total)) * 100)

    unique_domains = sorted(list({e.domain for e in evidence if e.domain}))
    domains_html = " • ".join(html.escape(d) for d in unique_domains[:10])

    analysis_text = source_analysis or (
        f"Evaluated {total} independent live citations across {len(unique_domains)} domains. "
        f"{trusted_pct}% of sources originate from high-credibility academic, governmental, or verified media publishers."
    )
    esc_analysis = html.escape(analysis_text)

    safe_html(
        f"""
        <div class="card-section">
            <div class="section-label">Source Credibility & Domain Audit</div>
            <div style="display: flex; gap: 1.5rem; margin-bottom: 0.75rem; font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; color: #D4D4D8;">
                <div>Total Sources: <strong style="color: #F5F5F5;">{total}</strong></div>
                <div>Authoritative Domains: <strong style="color: #34D399;">{trusted_count} ({trusted_pct}%)</strong></div>
            </div>
            <div style="font-size: 0.74rem; font-family: 'JetBrains Mono', monospace; color: #71717A; margin-bottom: 0.5rem;">
                Domains: {domains_html}
            </div>
            <div style="font-size: 0.84rem; line-height: 1.5; color: #A1A1AA;">
                {esc_analysis}
            </div>
        </div>
        """
    )


def render_references_list(
    references: List[str],
    evidence: Optional[List[EvidenceItem]] = None
) -> None:
    """Renders clean, verified citations index with clickable URLs."""
    safe_html('<div class="section-label" style="margin-top: 1rem;">References & Verified Citations Index</div>')

    items = evidence if evidence else []
    if not items and references:
        for idx, ref in enumerate(references, 1):
            safe_html(
                f"""
                <div class="ref-row">
                    <div>
                        <span style="font-family: 'JetBrains Mono', monospace; color: #71717A; margin-right: 0.4rem;">[{idx}]</span>
                        {html.escape(ref)}
                    </div>
                </div>
                """
            )
        return

    if not items:
        st.info("No references recorded.")
        return

    for idx, item in enumerate(items, 1):
        esc_title = html.escape(str(item.title))
        esc_url = html.escape(str(item.url))
        esc_domain = html.escape(str(item.domain))

        safe_html(
            f"""
            <div class="ref-row">
                <div style="display: flex; align-items: center; gap: 0.4rem; overflow: hidden; text-overflow: ellipsis;">
                    <span style="font-family: 'JetBrains Mono', monospace; color: #71717A;">[{idx}]</span>
                    <a href="{esc_url}" target="_blank">{esc_title} ↗</a>
                </div>
                <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; color: #71717A; margin-left: 0.75rem;">
                    {esc_domain}
                </div>
            </div>
            """
        )


def render_terminal_logs(logs: List[str]) -> None:
    """Renders agent execution stream in a minimalist terminal console."""
    if not logs:
        escaped_logs = "Awaiting multi-agent invocation..."
    else:
        escaped_logs = "<br>".join(html.escape(str(line)) for line in logs)

    safe_html(f'<div class="terminal-console">{escaped_logs}</div>')


__all__ = [
    "safe_html",
    "render_navbar",
    "render_hero",
    "render_header",
    "render_agent_progress",
    "render_investigation_progress",
    "render_workflow_section",
    "render_empty_state",
    "render_empty_results",
    "render_active_query_banner",
    "render_verdict_card",
    "render_confidence_assessment_card",
    "render_executive_summary_card",
    "render_subclaims_list",
    "render_evidence_list",
    "render_separated_evidence_lists",
    "render_source_reliability_card",
    "render_references_list",
    "render_terminal_logs",
]
