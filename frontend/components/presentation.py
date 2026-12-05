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
from typing import Any, List, Optional
import streamlit as st

from backend.core.models import (
    EvidenceItem,
    SubClaimVerification,
    FactCheckReport,
    ConfidenceAssessment,
    SourceAuditSummary,
    MLPredictionSignal,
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
            "desc": "Cross-checking claims and computing heuristic evidence confidence."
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
    qualitative_level: Optional[str] = None,
    sufficiency_status: Optional[str] = None,
    raw_heuristic_score: Optional[float] = None,
) -> None:
    """
    Renders linear-style verdict badge, raw heuristic score, and evidence-qualified level.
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
    suff_badge = f" • SUFFICIENCY: {html.escape(sufficiency_status.upper())}" if sufficiency_status else ""
    conf_pct = int(confidence_score * 100) if confidence_score is not None else 25
    raw_note = ""
    if raw_heuristic_score is not None and int(raw_heuristic_score * 100) != conf_pct:
        raw_note = f"Raw factor score: {int(raw_heuristic_score * 100)}% • "

    safe_html(
        f"""
        <div class="verdict-box">
            <div class="verdict-left">
                <span class="section-label">Official Finding</span>
                <span class="{badge_cls}">{verdict_clean}</span>
            </div>
            <div class="verdict-score" style="flex-direction: column; align-items: flex-end; gap: 0.15rem;">
                <div style="display: flex; align-items: baseline; gap: 0.4rem;">
                    <div class="score-num">{conf_pct}%</div>
                    <div class="score-lbl">HEURISTIC ESTIMATE ({qual_str}{suff_badge})</div>
                </div>
                <div style="font-size: 0.68rem; color: #71717A;">{raw_note}Evidence-qualified level • Not a statistically calibrated probability</div>
            </div>
        </div>
        """
    )


def render_confidence_assessment_card(
    assessment: Optional[ConfidenceAssessment],
    confidence_score: float
) -> None:
    """
    Renders transparent 4-factor heuristic confidence audit:
    - Source Reliability (35%)
    - Source Relevance (25%)
    - Independent Agreement (25%)
    - Unique Quantity (15%)
    """
    if not assessment:
        conf_pct = int(confidence_score * 100)
        safe_html(
            f"""
            <div class="card-section">
                <div class="section-label">Confidence Assessment</div>
                <div style="font-size: 0.9rem; color: #F5F5F5;">
                    Heuristic evidence-based confidence estimate: <strong>{conf_pct}%</strong> (not a statistically calibrated probability).
                </div>
            </div>
            """
        )
        return

    qual_level = html.escape(assessment.qualitative_level.upper())
    suff_status = html.escape(getattr(assessment, "sufficiency_status", "LIMITED").upper())
    label_note = html.escape(
        getattr(
            assessment,
            "confidence_label_note",
            "Heuristic evidence-based confidence estimate — not a statistically calibrated probability.",
        )
    )
    rel_pct = int(assessment.source_reliability_score * 100)
    rev_pct = int(assessment.source_relevance_score * 100)
    agr_pct = int(assessment.consensus_agreement_score * 100)
    qty_pct = int(assessment.evidence_quantity_score * 100)
    score_pct = int(assessment.calculated_score * 100) if assessment.calculated_score is not None else int(confidence_score * 100)
    raw_val = getattr(assessment, "raw_heuristic_score", None)
    raw_pct = int(raw_val * 100) if raw_val is not None else score_pct
    qual_label = html.escape(str(getattr(assessment, "qualified_confidence_label", "") or f"{qual_level} ({suff_status})"))

    esc_explanation = html.escape(assessment.score_explanation)
    esc_limitations = html.escape(assessment.limitations)

    safe_html(
        f"""
        <div class="card-section">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem; flex-wrap: wrap; gap: 0.4rem;">
                <span class="section-label" style="margin: 0;">Multi-Factor Heuristic Confidence Audit</span>
                <span style="font-size: 0.75rem; font-family: 'JetBrains Mono', monospace; color: #A1A1AA;">
                    RAW SCORE: {raw_pct}% • QUALIFIED LEVEL: {qual_level} ({score_pct}%) • SUFFICIENCY: {suff_status}
                </span>
            </div>
            <div style="font-size: 0.76rem; color: #D4D4D8; margin-bottom: 0.25rem;">
                <strong style="color: #F5F5F5;">Policy Rating:</strong> {qual_label}
            </div>
            <div style="font-size: 0.74rem; color: #A1A1AA; margin-bottom: 0.6rem;">
                {label_note}
            </div>

            <div class="factor-grid">
                <div class="factor-item">
                    <div class="factor-header">Reliability (35%)</div>
                    <div class="factor-val">{rel_pct}%</div>
                    <div class="factor-desc">Primary & source credibility</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Relevance (25%)</div>
                    <div class="factor-val">{rev_pct}%</div>
                    <div class="factor-desc">Directness to claim</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Agreement (25%)</div>
                    <div class="factor-val">{agr_pct}%</div>
                    <div class="factor-desc">Independent group consensus</div>
                </div>
                <div class="factor-item">
                    <div class="factor-header">Quantity (15%)</div>
                    <div class="factor-val">{qty_pct}%</div>
                    <div class="factor-desc">Unique usable sources</div>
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
    Renders supporting, opposing, and neutral/context evidence with source credibility,
    primary/secondary tier, relevance assessment, duplicate/independence warnings, and clickable URLs.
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
            if stance_type == "OPPOSING":
                st.info("No opposing evidence found in the retrieved sources.")
            else:
                st.info(f"No {stance_type.lower()} citations recorded in retrieved web intelligence.")
            return

        for item in items:
            esc_title = html.escape(str(item.title))
            esc_url = html.escape(str(item.url))
            esc_domain = html.escape(str(item.domain))
            esc_snippet = html.escape(str(item.snippet))

            cred_score = getattr(item, "credibility_score", 48)
            cred_cat = html.escape(str(getattr(item, "credibility_category", "Unclassified Web Source")))
            pub_id = getattr(item, "publisher_identity", None)
            pub_id_str = f" • {html.escape(str(pub_id))}" if pub_id else ""
            tier = html.escape(str(getattr(item, "source_tier", "UNKNOWN")))
            rel_pct = int(getattr(item, "relevance_score", 0.5) * 100)
            directness = html.escape(str(getattr(item, "evidence_directness", "UNKNOWN")))
            rel_expl = html.escape(str(getattr(item, "relevance_explanation", "") or ""))
            pub_date = getattr(item, "published_date", None)
            date_str = f" • Date: {html.escape(str(pub_date))}" if pub_date else ""

            tier_badge_style = (
                "background: #062E1E; color: #34D399; border: 1px solid #064E3B;"
                if tier == "PRIMARY"
                else "background: #202024; color: #A1A1AA; border: 1px solid #29292E;"
            )
            tier_badge = f'<span style="{tier_badge_style} padding: 0.05rem 0.35rem; border-radius: 3px; font-size: 0.66rem; font-weight: 600;">{tier}</span>'

            ind_status = getattr(item, "independence_status", "UNCERTAIN")
            dup_warning = ""
            if getattr(item, "is_duplicate", False):
                dup_reason = html.escape(str(getattr(item, "duplicate_reason", "Duplicate source")))
                dup_warning = f'<div style="font-size: 0.72rem; color: #FBBF24; margin-top: 0.35rem;">⚠ Duplicate/Near-Duplicate: {dup_reason}</div>'
            elif ind_status == "SHARED_ORIGIN":
                origin = html.escape(str(getattr(item, "shared_origin_hint", None) or getattr(item, "independence_group_id", "shared group")))
                dup_warning = f'<div style="font-size: 0.72rem; color: #FBBF24; margin-top: 0.35rem;">⚠ Shared Reporting Origin ({origin}): counted in same independent group</div>'
            elif ind_status == "UNCERTAIN":
                dup_warning = '<div style="font-size: 0.72rem; color: #A1A1AA; margin-top: 0.35rem;">ℹ Source independence uncertain</div>'

            entry_cls = f"evidence-entry {'context' if stance_type == 'NEUTRAL' else stance_type.lower()}"
            rel_html = f'<div style="font-size: 0.74rem; color: #A1A1AA; margin-top: 0.35rem;"><strong>Relevance ({rel_pct}%, {directness}):</strong> {rel_expl}</div>' if rel_expl else f'<div style="font-size: 0.74rem; color: #A1A1AA; margin-top: 0.35rem;">Relevance: {rel_pct}% ({directness})</div>'

            safe_html(
                f"""
                <div class="{entry_cls}">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; flex-wrap: wrap;">
                        <a href="{esc_url}" target="_blank" class="evidence-title">{esc_title} ↗</a>
                        <div style="display: flex; gap: 0.35rem; align-items: center;">
                            {tier_badge}
                            <span style="font-size: 0.66rem; font-family: 'JetBrains Mono', monospace; color: #D4D4D8; background: #18181B; border: 1px solid #29292E; padding: 0.05rem 0.35rem; border-radius: 3px;">{cred_score}/100</span>
                        </div>
                    </div>
                    <div class="evidence-meta">
                        <span>DOMAIN: {esc_domain}</span>
                        <span>•</span>
                        <span>{cred_cat}{pub_id_str}{date_str}</span>
                        <span>•</span>
                        <a href="{esc_url}" target="_blank">View Original Source</a>
                    </div>
                    <div class="evidence-snippet">
                        "{esc_snippet}"
                    </div>
                    {rel_html}
                    {dup_warning}
                </div>
                """
            )

    # 1. Supporting Evidence
    render_group(supporting_items, "SUPPORTING", "Supporting Evidence", "#34D399")

    # 2. Opposing Evidence
    render_group(opposing_items, "OPPOSING", "Opposing & Debunking Evidence", "#F87171")

    # 3. Neutral / Context Citations
    if context_items:
        render_group(context_items, "NEUTRAL", "Neutral & Background Context", "#A1A1AA")


def render_evidence_list(evidence_items: List[EvidenceItem]) -> None:
    """Backwards-compatible helper."""
    supporting = [e for e in evidence_items if getattr(e, "stance_tag", "NEUTRAL") == "SUPPORTING"]
    opposing = [e for e in evidence_items if getattr(e, "stance_tag", "NEUTRAL") == "OPPOSING"]
    context = [e for e in evidence_items if getattr(e, "stance_tag", "NEUTRAL") in ("NEUTRAL", "CONTEXT")]
    render_separated_evidence_lists(supporting, opposing, context)


def render_source_reliability_card(
    source_analysis: Optional[str],
    evidence: List[EvidenceItem],
    source_audit: Optional[SourceAuditSummary] = None
) -> None:
    """Renders domain credibility, deduplication, primary/secondary, and independence audit breakdown."""
    total_retrieved = source_audit.total_retrieved if source_audit else len(evidence)
    unique_count = source_audit.unique_sources if source_audit else sum(1 for e in evidence if not getattr(e, "is_duplicate", False))
    dup_count = source_audit.duplicate_count if source_audit else max(0, len(evidence) - unique_count)
    primary_count = source_audit.primary_sources_count if source_audit else sum(1 for e in evidence if getattr(e, "source_tier", "UNKNOWN") == "PRIMARY" and not getattr(e, "is_duplicate", False))
    secondary_count = source_audit.secondary_sources_count if source_audit else sum(1 for e in evidence if getattr(e, "source_tier", "UNKNOWN") == "SECONDARY" and not getattr(e, "is_duplicate", False))
    unclassified_count = (
        getattr(source_audit, "unclassified_sources_count", None)
        if source_audit and getattr(source_audit, "unclassified_sources_count", None) is not None
        else max(0, unique_count - primary_count - secondary_count)
    )
    if primary_count + secondary_count + unclassified_count != unique_count:
        unclassified_count = max(0, unique_count - primary_count - secondary_count)
    confirmed_indep = (
        source_audit.confirmed_independent_groups
        if source_audit
        else len({getattr(e, "independence_group_id", e.domain) for e in evidence if not getattr(e, "is_duplicate", False) and getattr(e, "independence_status", "UNCERTAIN") == "INDEPENDENT"})
    )
    conf_sup_groups = getattr(source_audit, "confirmed_supporting_groups", 0) if source_audit else 0
    conf_opp_groups = getattr(source_audit, "confirmed_opposing_groups", 0) if source_audit else 0
    shared_groups = (
        source_audit.shared_origin_groups
        if source_audit
        else len({getattr(e, "independence_group_id", e.domain) for e in evidence if not getattr(e, "is_duplicate", False) and getattr(e, "independence_status", "UNCERTAIN") == "SHARED_ORIGIN"})
    )
    uncertain_ind = source_audit.uncertain_independence_count if source_audit else sum(1 for e in evidence if getattr(e, "independence_status", "UNCERTAIN") == "UNCERTAIN" and not getattr(e, "is_duplicate", False))
    sup_count = source_audit.supporting_count if source_audit else sum(1 for e in evidence if e.stance_tag == "SUPPORTING" and not getattr(e, "is_duplicate", False))
    opp_count = source_audit.opposing_count if source_audit else sum(1 for e in evidence if e.stance_tag == "OPPOSING" and not getattr(e, "is_duplicate", False))
    neut_count = source_audit.neutral_count if source_audit else sum(1 for e in evidence if e.stance_tag in ("NEUTRAL", "CONTEXT") and not getattr(e, "is_duplicate", False))

    unique_domains = sorted(list({e.domain for e in evidence if e.domain}))
    domains_html = " • ".join(html.escape(d) for d in unique_domains[:10])

    analysis_text = source_analysis or (
        f"Audited {total_retrieved} retrieved source(s): {unique_count} unique across {confirmed_indep} confirmed independent group(s) "
        f"({conf_sup_groups} supporting, {conf_opp_groups} opposing; {shared_groups} shared-origin, {uncertain_ind} uncertain), "
        f"with {primary_count} primary, {secondary_count} secondary, and {unclassified_count} unclassified source(s)."
    )
    esc_analysis = html.escape(analysis_text)

    notices = []
    if primary_count == 0:
        notices.append("⚠ No claim-verifying official primary source retrieved; relying on secondary corroboration.")
    if opp_count == 0:
        notices.append("ℹ No opposing evidence found in the retrieved sources.")
    notices_html = ""
    if notices:
        notices_html = "<div style='font-size: 0.78rem; color: #FBBF24; margin-top: 0.5rem;'>" + "<br>".join(html.escape(n) for n in notices) + "</div>"

    safe_html(
        f"""
        <div class="card-section">
            <div class="section-label">Source Credibility, Deduplication & Independence Audit</div>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 0.5rem; margin-bottom: 0.75rem; font-family: 'JetBrains Mono', monospace; font-size: 0.76rem; color: #D4D4D8;">
                <div>Retrieved: <strong style="color: #F5F5F5;">{total_retrieved}</strong></div>
                <div>Unique: <strong style="color: #F5F5F5;">{unique_count}</strong></div>
                <div>Duplicates: <strong style="color: #FBBF24;">{dup_count}</strong></div>
                <div>Confirmed Indep. Groups: <strong style="color: #34D399;">{confirmed_indep}</strong></div>
                <div>Confirmed Sup. / Opp.: <strong style="color: #34D399;">{conf_sup_groups} / {conf_opp_groups}</strong></div>
                <div>Shared-Origin: <strong style="color: #A1A1AA;">{shared_groups}</strong></div>
                <div>Uncertain Indep.: <strong style="color: #A1A1AA;">{uncertain_ind}</strong></div>
                <div>Primary / Sec. / Uncl.: <strong style="color: #F5F5F5;">{primary_count} / {secondary_count} / {unclassified_count}</strong></div>
                <div>Sup. / Opp. / Neut.: <strong style="color: #F5F5F5;">{sup_count} / {opp_count} / {neut_count}</strong></div>
            </div>
            <div style="font-size: 0.74rem; font-family: 'JetBrains Mono', monospace; color: #71717A; margin-bottom: 0.5rem;">
                Domains: {domains_html}
            </div>
            <div style="font-size: 0.84rem; line-height: 1.5; color: #A1A1AA;">
                {esc_analysis}
            </div>
            {notices_html}
        </div>
        """
    )


def render_references_list(
    references: List[str],
    evidence: Optional[List[EvidenceItem]] = None
) -> None:
    """Renders clean, verified citations index with credibility, tier, stance, independence, and clickable URLs."""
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
        cred_score = getattr(item, "credibility_score", 50)
        cred_cat = html.escape(str(getattr(item, "credibility_category", "Unclassified")))
        tier = html.escape(str(getattr(item, "source_tier", "UNKNOWN")))
        stance = html.escape(str(getattr(item, "stance_tag", "NEUTRAL")))
        ind_status = html.escape(str(getattr(item, "independence_status", "UNCERTAIN")))
        dup_tag = " • DUPLICATE" if getattr(item, "is_duplicate", False) else ""

        safe_html(
            f"""
            <div class="ref-row" style="flex-direction: column; align-items: stretch; gap: 0.25rem;">
                <div style="display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; flex-wrap: wrap;">
                    <div style="display: flex; align-items: center; gap: 0.4rem; overflow: hidden; text-overflow: ellipsis;">
                        <span style="font-family: 'JetBrains Mono', monospace; color: #71717A;">[{idx}]</span>
                        <a href="{esc_url}" target="_blank">{esc_title} ↗</a>
                    </div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: #A1A1AA;">
                        {esc_domain} • {cred_score}/100 ({tier})
                    </div>
                </div>
                <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; color: #71717A;">
                    {cred_cat} • Stance: {stance} • Independence: {ind_status}{dup_tag}
                </div>
            </div>
            """
        )


def render_ml_signal_card(ml_signal: Optional[MLPredictionSignal]) -> None:
    """
    Renders the isolated experimental ML baseline signal separately from the official verdict.
    Never displays LinearSVC decision margins as probabilities.
    """
    if ml_signal is None:
        return

    esc_model = html.escape(str(ml_signal.model_name))
    esc_dataset = html.escape(str(ml_signal.dataset))
    acc_pct = f"{ml_signal.test_accuracy * 100:.2f}%"
    esc_disclaimer = html.escape(str(ml_signal.disclaimer))

    if ml_signal.available and ml_signal.predicted_label:
        esc_label = html.escape(str(ml_signal.predicted_label).upper())
        esc_subject = html.escape(str(ml_signal.subject_used))
        esc_speaker = html.escape(str(ml_signal.speaker_used))

        safe_html(
            f"""
            <div class="card-section">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.65rem; gap: 0.5rem; flex-wrap: wrap;">
                    <span class="section-label" style="margin: 0;">Supplementary ML Signal (Experimental)</span>
                    <span style="font-size: 0.72rem; font-family: 'JetBrains Mono', monospace; color: #A1A1AA; background: #18181B; border: 1px solid #27272A; padding: 0.18rem 0.55rem; border-radius: 4px;">
                        {esc_model} • {esc_dataset} ({acc_pct} test acc.)
                    </span>
                </div>
                <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 0.75rem; margin-bottom: 0.65rem;">
                    <div>
                        <span style="font-size: 0.76rem; color: #71717A; display: block; margin-bottom: 0.2rem;">LIAR Baseline Class Prediction</span>
                        <span style="display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: 0.84rem; font-weight: 600; color: #E4E4E7; background: #1F1F23; border: 1px solid #3F3F46; padding: 0.25rem 0.65rem; border-radius: 4px;">
                            {esc_label}
                        </span>
                    </div>
                    <div style="font-size: 0.76rem; font-family: 'JetBrains Mono', monospace; color: #A1A1AA;">
                        Subject: <strong style="color: #D4D4D8;">{esc_subject}</strong> &nbsp;|&nbsp; Speaker: <strong style="color: #D4D4D8;">{esc_speaker}</strong>
                    </div>
                </div>
                <div style="font-size: 0.78rem; line-height: 1.45; color: #A1A1AA; padding-top: 0.5rem; border-top: 1px solid #202024;">
                    <strong style="color: #D4D4D8;">Note:</strong> {esc_disclaimer}
                </div>
            </div>
            """
        )
    else:
        esc_err = html.escape(str(ml_signal.error or "Model artifacts unavailable in current runtime."))
        safe_html(
            f"""
            <div class="card-section">
                <div class="section-label">Supplementary ML Signal (Experimental)</div>
                <div style="font-size: 0.82rem; color: #A1A1AA; line-height: 1.5;">
                    Supplementary {esc_model} ({esc_dataset}) signal unavailable: <span style="font-family: 'JetBrains Mono', monospace; color: #71717A;">{esc_err}</span>.
                    Official verdict relies exclusively on live web evidence.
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


def build_markdown_dossier(report: Any) -> str:
    """
    Builds canonical Markdown dossier export synchronized across Executive Summary,
    Confidence Audit, Calculation Audit, Source Audit, Evidence Matrix, and Research Constraints.
    """
    assess = getattr(report, "confidence_assessment", None)
    score_pct = int((report.confidence_score or 0.0) * 100)
    raw_val = getattr(assess, "raw_heuristic_score", None) if assess else None
    raw_pct = int(raw_val * 100) if raw_val is not None else score_pct
    qual_lvl = getattr(assess, "qualitative_level", "MODERATE") if assess else "MODERATE"
    suff = getattr(assess, "sufficiency_status", "LIMITED") if assess else "LIMITED"
    qual_lbl = (
        getattr(assess, "qualified_confidence_label", "") or f"{qual_lvl} ({suff})"
        if assess
        else f"{qual_lvl} ({suff})"
    )

    md = (
        "# TruthLens AI — Fact-Checking Dossier\n"
        f"**Query:** {report.claim}\n"
        f"**Verdict:** {report.verdict}\n"
        f"**Raw Heuristic Factor Score:** {raw_pct}%\n"
        f"**Evidence-Qualified Confidence Level:** {qual_lbl}\n"
        f"**Sufficiency Status:** {suff}\n"
        f"**Input Origin:** {getattr(report, 'origin_type', 'TEXT')} ({getattr(report, 'origin_detail', 'Direct Input')})\n"
        f"**Timestamp:** {report.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
        "## Executive Findings Summary\n"
        f"{report.executive_summary}\n\n"
    )

    if assess:
        md += (
            "## Confidence & Calculation Audit\n"
            f"- **Reliability (35%):** {int(assess.source_reliability_score * 100)}%\n"
            f"- **Relevance (25%):** {int(assess.source_relevance_score * 100)}%\n"
            f"- **Agreement (25%):** {int(assess.consensus_agreement_score * 100)}%\n"
            f"- **Quantity (15%):** {int(assess.evidence_quantity_score * 100)}%\n"
            f"- **Calculation Audit:** {assess.score_explanation}\n\n"
        )

    audit = getattr(report, "source_audit", None)
    if audit:
        uncl_cnt = getattr(
            audit,
            "unclassified_sources_count",
            max(0, audit.unique_sources - audit.primary_sources_count - audit.secondary_sources_count),
        )
        conf_sup = getattr(audit, "confirmed_supporting_groups", 0)
        conf_opp = getattr(audit, "confirmed_opposing_groups", 0)
        md += (
            "## Source Audit Summary\n"
            f"- **Total Retrieved:** {audit.total_retrieved}\n"
            f"- **Unique Sources:** {audit.unique_sources}\n"
            f"- **Duplicates Flagged:** {audit.duplicate_count}\n"
            f"- **Primary / Secondary / Unclassified:** {audit.primary_sources_count} / {audit.secondary_sources_count} / {uncl_cnt}\n"
            f"- **Supporting / Opposing / Neutral-Context-Irrelevant:** {audit.supporting_count} / {audit.opposing_count} / {audit.neutral_count}\n"
            f"- **Confirmed Independent Groups:** {audit.confirmed_independent_groups} ({conf_sup} supporting, {conf_opp} opposing)\n"
            f"- **Shared-Origin Groups:** {audit.shared_origin_groups}\n"
            f"- **Uncertain Independence:** {audit.uncertain_independence_count}\n\n"
        )

    if getattr(report, "potential_biases", None):
        md += f"## Potential Bias & Reporting Angle\n{report.potential_biases}\n\n"

    if getattr(report, "limitations", None):
        md += f"## Research Constraints\n{report.limitations}\n\n"

    md += "## Deconstructed Propositions\n"
    for v in report.verifications:
        md += f"- **[{v.stance}]** {v.subclaim_statement} (Confidence: {int(v.confidence_score * 100)}%)\n  *Reasoning:* {v.reasoning}\n"

    md += "\n## Citations\n"
    for ref in report.references:
        md += f"- {ref}\n"

    ml_sig = getattr(report, "ml_signal", None)
    if ml_sig and getattr(ml_sig, "available", False) and getattr(ml_sig, "predicted_label", None):
        md += (
            "\n## Supplementary ML Signal (Experimental)\n"
            f"- **Predicted LIAR Class:** {ml_sig.predicted_label}\n"
            f"- **Model / Dataset:** {ml_sig.model_name} on {ml_sig.dataset} "
            f"({ml_sig.test_accuracy * 100:.2f}% test accuracy)\n"
            f"- **Note:** {ml_sig.disclaimer}\n"
        )
    return md


__all__ = [
    "safe_html",
    "build_markdown_dossier",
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
    "render_ml_signal_card",
    "render_references_list",
    "render_terminal_logs",
]
