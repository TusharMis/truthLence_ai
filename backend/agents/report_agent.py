"""
TruthLens AI - Report Agent
===========================
Agent 04 in the Multi-Agent Pipeline.
Synthesizes all sub-claims, verifications, and audited evidence.
Computes deterministic, evidence-backed heuristic confidence assessment
and compiles the final FactCheckReport.
"""

import logging
import re
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

from backend.core.models import (
    SubClaim,
    EvidenceItem,
    SubClaimVerification,
    ConfidenceAssessment,
    SourceAuditSummary,
    FactCheckReport,
    FactCheckState,
)
from backend.core.llm import GeminiClient
from backend.config import settings
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    compute_deterministic_confidence,
)

logger = logging.getLogger(__name__)


class ReportAgent:
    """
    Report Agent:
    Compiles the final transparent, evidence-backed fact-checking dossier,
    deterministic multi-factor heuristic confidence estimate, and evidence-backed verdict.
    """

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client
        self.name = "Report Agent"

    @staticmethod
    def _sync_audit_summary(
        evidence: List[EvidenceItem],
        base_audit: Dict[str, Any],
    ) -> SourceAuditSummary:
        """Builds canonical SourceAuditSummary metrics directly from audited unique EvidenceItems."""
        unique_items = [e for e in evidence if not e.is_duplicate]
        supporting_cnt = sum(1 for e in unique_items if e.stance_tag == "SUPPORTING")
        opposing_cnt = sum(1 for e in unique_items if e.stance_tag == "OPPOSING")
        neutral_cnt = sum(1 for e in unique_items if e.stance_tag in ("NEUTRAL", "CONTEXT"))
        primary_cnt = sum(1 for e in unique_items if e.source_tier == "PRIMARY")
        secondary_cnt = sum(1 for e in unique_items if e.source_tier == "SECONDARY")
        unclassified_cnt = sum(
            1 for e in unique_items if e.source_tier not in ("PRIMARY", "SECONDARY")
        )
        primary_verifying_cnt = sum(
            1 for e in unique_items
            if e.source_tier == "PRIMARY"
            and e.stance_tag in ("SUPPORTING", "OPPOSING")
            and e.evidence_directness not in ("CONTEXT", "IRRELEVANT")
        )

        grp_stances: Dict[str, List[str]] = {}
        grp_status: Dict[str, str] = {}
        for idx, e in enumerate(unique_items):
            gid = e.independence_group_id or f"G_auto_{idx}"
            eff_st = "NEUTRAL" if e.evidence_directness in ("IRRELEVANT", "CONTEXT") else e.stance_tag
            grp_stances.setdefault(gid, []).append(eff_st)
            st = e.independence_status or "UNCERTAIN"
            if gid not in grp_status or st == "SHARED_ORIGIN":
                grp_status[gid] = st

        conf_sup_grps = 0
        conf_opp_grps = 0
        unc_sup_grps = 0
        unc_opp_grps = 0
        for gid, st_list in grp_stances.items():
            sc = st_list.count("SUPPORTING")
            oc = st_list.count("OPPOSING")
            if sc == 0 and oc == 0:
                continue
            is_unc = grp_status.get(gid) == "UNCERTAIN"
            if sc >= oc and sc > 0:
                if is_unc:
                    unc_sup_grps += 1
                else:
                    conf_sup_grps += 1
            if oc >= sc and oc > 0:
                if is_unc:
                    unc_opp_grps += 1
                else:
                    conf_opp_grps += 1

        opposing_note = (
            "No opposing evidence found in the retrieved sources."
            if opposing_cnt == 0
            else f"{opposing_cnt} opposing unique source(s) identified."
        )
        return SourceAuditSummary(
            total_retrieved=int(base_audit.get("total_retrieved", len(evidence))),
            unique_sources=len(unique_items),
            duplicate_count=max(0, len(evidence) - len(unique_items)),
            primary_sources_count=primary_cnt,
            secondary_sources_count=secondary_cnt,
            unclassified_sources_count=unclassified_cnt,
            primary_verifying_count=primary_verifying_cnt,
            independent_groups_count=int(base_audit.get("independent_groups_count", 0)),
            confirmed_independent_groups=int(base_audit.get("confirmed_independent_groups", 0)),
            confirmed_supporting_groups=conf_sup_grps,
            confirmed_opposing_groups=conf_opp_grps,
            shared_origin_groups=int(base_audit.get("shared_origin_groups", 0)),
            uncertain_independence_count=int(base_audit.get("uncertain_independence_count", 0)),
            uncertain_supporting_groups=unc_sup_grps,
            uncertain_opposing_groups=unc_opp_grps,
            supporting_count=supporting_cnt,
            opposing_count=opposing_cnt,
            neutral_count=neutral_cnt,
            missing_primary_source=(primary_verifying_cnt == 0),
            opposing_evidence_note=opposing_note,
        )

    @staticmethod
    def _ensure_audited_evidence(
        evidence: List[EvidenceItem],
        state: FactCheckState,
    ) -> tuple[List[EvidenceItem], SourceAuditSummary]:
        """
        Ensures every EvidenceItem and state.source_audit have full credibility,
        deduplication, and independence metadata. Synchronizes canonical counts directly
        from audited unique EvidenceItems so all dossier sections remain consistent.
        """
        if (
            state.source_audit is not None
            and evidence
            and all(bool(getattr(e, "grouping_reason", "")) for e in evidence)
        ):
            synced = ReportAgent._sync_audit_summary(evidence, state.source_audit.model_dump())
            state.source_audit = synced
            return evidence, synced

        raw_dicts = []
        for e in evidence:
            raw_dicts.append({
                "title": e.title,
                "url": e.url,
                "snippet": e.snippet,
                "domain": e.domain,
                "is_trusted": e.is_trusted_domain,
                "published_date": e.published_date,
                "retrieval_query": e.retrieval_query,
                "search_provider": e.search_provider,
                "credibility_score": e.credibility_score if e.credibility_reason else None,
                "credibility_category": e.credibility_category if e.credibility_reason else None,
                "credibility_reason": e.credibility_reason or None,
                "source_tier": e.source_tier if e.source_tier != "UNKNOWN" else None,
            })

        try:
            analyzed = analyze_sources_and_independence(raw_dicts)
            audited_dicts = analyzed["items"]
            audit_dict = analyzed["audit"]
        except Exception as exc:
            logger.warning(f"ReportAgent audit fallback: {exc}")
            audited_dicts = raw_dicts
            audit_dict = {
                "total_retrieved": len(evidence),
                "unique_sources": len(evidence),
                "duplicate_count": 0,
                "primary_sources_count": 0,
                "secondary_sources_count": len(evidence),
                "unclassified_sources_count": 0,
                "independent_groups_count": 0,
                "confirmed_independent_groups": 0,
                "uncertain_independence_count": len(evidence),
                "missing_primary_source": True,
            }

        enriched_items: List[EvidenceItem] = []
        for idx, orig in enumerate(evidence):
            info = audited_dicts[idx] if idx < len(audited_dicts) else {}
            rel_score = max(0.0, min(1.0, float(orig.relevance_score)))
            raw_tier = info.get("source_tier", orig.source_tier)
            raw_cat = info.get("credibility_category", orig.credibility_category)
            if raw_tier == "PRIMARY" and (
                orig.stance_tag == "NEUTRAL"
                or orig.evidence_directness in ("CONTEXT", "IRRELEVANT", "UNKNOWN")
            ):
                raw_tier = "SECONDARY"
                if raw_cat == "Official Primary Source":
                    raw_cat = "Official / Institutional Source"

            enriched_items.append(orig.model_copy(update={
                "canonical_url": orig.canonical_url or info.get("canonical_url"),
                "credibility_score": info.get("credibility_score", orig.credibility_score),
                "credibility_category": raw_cat,
                "credibility_reason": info.get("credibility_reason", orig.credibility_reason),
                "publisher_identity": orig.publisher_identity or info.get("publisher_identity"),
                "source_tier": raw_tier,
                "relevance_score": rel_score,
                "is_duplicate": info.get("is_duplicate", orig.is_duplicate),
                "duplicate_of": info.get("duplicate_of", orig.duplicate_of),
                "duplicate_reason": info.get("duplicate_reason", orig.duplicate_reason),
                "independence_group_id": info.get("independence_group_id", orig.independence_group_id),
                "independence_status": info.get("independence_status", orig.independence_status),
                "grouping_reason": info.get("grouping_reason", orig.grouping_reason),
                "publisher_context": info.get("publisher_context", orig.publisher_context),
                "shared_origin_hint": info.get("shared_origin_hint", orig.shared_origin_hint),
            }))

        audit_summary = ReportAgent._sync_audit_summary(enriched_items, audit_dict)
        state.source_audit = audit_summary
        return enriched_items, audit_summary

    @staticmethod
    def _sanitize_report_narrative(
        text: Optional[str],
        qualitative_level: str,
        sufficiency_status: str,
        opposing_count: int,
        missing_primary_source: bool = False,
        supporting_count: Optional[int] = None,
        unique_sources: Optional[int] = None,
        neutral_count: Optional[int] = None,
    ) -> Optional[str]:
        """
        Prevents overclaiming language when confidence is moderate/low, evidence
        is limited, no primary official source was retrieved, or neutral/contextual
        sources exist; keeps agency identity distinct from primary-document verification.
        """
        if not text:
            return text
        cleaned = str(text)

        if missing_primary_source:
            cleaned = re.sub(
                r"\bofficial data and media reporting confirm\b",
                "secondary media reporting indicates (no official primary source was retrieved)",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\bofficial data and\b",
                "retrieved secondary",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\b(?:official\s+)?(?:isro|nasa|esa|who|cdc|government|agency)\s+"
                r"(?:documentation|documents?|records?|reports?|data|releases?)\s+"
                r"(?:confirm|confirms|confirmed|verify|verifies|verified|establish|establishes|established|"
                r"show|shows|showed|state|states|stated|demonstrate|demonstrates)\b",
                "secondary reporting citing the responsible agency indicates (no claim-verifying official primary document was retrieved)",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\b(?:confirmed|verified|established|corroborated)\s+by\s+"
                r"(?:official\s+)?(?:isro|nasa|esa|who|cdc|government|agency)\s+"
                r"(?:documentation|documents?|records?|reports?|data|press\s+releases?)\b",
                "indicated by secondary reporting (no claim-verifying official primary document was retrieved)",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\b(?:official data|official records|official documentation|primary sources)\s+"
                r"(?:confirm|confirms|verify|verifies|establish|establishes)\b",
                "retrieved secondary sources indicate (no official primary source was retrieved)",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\bprimary[- ]source verification\b|\bindependent primary confirmation\b",
                "secondary-source corroboration (no primary source retrieved)",
                cleaned,
                flags=re.IGNORECASE,
            )

        has_non_supporting = (
            (neutral_count is not None and neutral_count > 0)
            or (
                supporting_count is not None
                and unique_sources is not None
                and supporting_count < unique_sources
            )
        )
        if has_non_supporting:
            sup_disp = supporting_count if supporting_count is not None else "supporting"
            uniq_disp = unique_sources if unique_sources is not None else "retrieved"
            neut_disp = neutral_count if neutral_count is not None else "remaining"
            replacement = (
                f"{sup_disp} of {uniq_disp} unique retrieved source(s) support this finding "
                f"(while {neut_disp} are neutral, contextual, or irrelevant)"
            )
            cleaned = re.sub(
                r"\b(?:all|every)\s+(?:identified|retrieved|reviewed|available|consulted)\s+sources\s+"
                r"(?:concur|agree|confirm|support|corroborate|indicate)\b",
                replacement,
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\ball sources\s+(?:concur|agree|confirm|support|corroborate)\b|"
                r"\bunanimous(?:ly)?\s+(?:concur|agree|confirm|support|consensus)\b",
                replacement,
                cleaned,
                flags=re.IGNORECASE,
            )

        if qualitative_level in ("MODERATE", "MEDIUM", "LOW", "INCONCLUSIVE") or sufficiency_status in (
            "PARTIAL",
            "LIMITED",
            "INSUFFICIENT",
        ):
            cleaned = re.sub(r"\boverwhelming evidence\b", "retrieved evidence", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\boverwhelming consensus\b", "retrieved consensus", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\boverwhelmingly\b", "largely", cleaned, flags=re.IGNORECASE)

        # Strip unsupported claims about absence of propaganda / deliberate misinformation
        cleaned = re.sub(
            r"\b(?:no evidence of|absence of|free from|no signs of|without)\s+"
            r"(?:propaganda|coordinated disinformation|disinformation|deliberate misinformation)\b",
            "no systematic propaganda- or intent-classification analysis was performed",
            cleaned,
            flags=re.IGNORECASE,
        )

        if opposing_count == 0:
            cleaned = re.sub(
                r"\bno credible evidence contradicting\b",
                "no opposing evidence found in the retrieved sources (this does not prove opposing evidence does not exist) contradicting",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\bno contradicting evidence exists\b",
                "no opposing evidence was found in the retrieved sources",
                cleaned,
                flags=re.IGNORECASE,
            )

        cleaned = re.sub(
            r"\bcalibrated probability\b|\bcalibrated confidence\b",
            "heuristic evidence-based confidence estimate",
            cleaned,
            flags=re.IGNORECASE,
        )
        return cleaned

    @staticmethod
    def _sanitize_bias_text(
        text: Optional[str],
        shared_origin_groups: int = 0,
    ) -> str:
        """
        Removes unsupported qualitative bias ratings and unverified claims about the
        absence of propaganda or deliberate misinformation, and distinguishes confirmed
        shared-origin groups from possible unconfirmed reporting dependency.
        """
        default_msg = (
            f"Confirmed shared-origin groups detected: {shared_origin_groups}. "
            "No systematic bias, propaganda, or editorial-intent analysis was executed; "
            "interpret findings alongside the primary/secondary/unclassified source mix and independence audit."
        )
        if not text or not str(text).strip():
            return default_msg
        cleaned = str(text).strip()
        lowered = cleaned.lower()
        unsupported_markers = (
            "minimal bias", "no bias", "none detected", "free from bias", "free of bias",
            "unbiased", "zero bias", "negligible bias", "not biased", "lack of bias",
            "no propaganda", "absence of propaganda", "no evidence of propaganda",
            "not propaganda", "free of propaganda", "free from propaganda",
            "no deliberate misinformation", "absence of deliberate misinformation",
            "no evidence of deliberate misinformation", "deliberately misleading",
            "intentionally misleading", "no disinformation",
            "no coordinated disinformation", "absence of misinformation",
        )
        if any(m in lowered for m in unsupported_markers) or lowered in ("none", "n/a"):
            return default_msg

        if shared_origin_groups == 0 and any(
            k in lowered for k in ("syndicat", "republish", "press release", "social media update")
        ):
            # Qualify possible dependency carefully and distinguish from confirmed shared-origin groups
            cleaned = re.sub(
                r"\b(?:confirmed\s+)?syndication\s+from\b",
                "possible, unconfirmed reporting dependency on",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                r"\brepublished\s+from\b|\bderived\s+from\b",
                "potentially influenced by (unconfirmed)",
                cleaned,
                flags=re.IGNORECASE,
            )
            if "0 confirmed shared-origin" not in cleaned.lower():
                cleaned = (
                    f"{cleaned.rstrip('. ')}. Note: Audit found 0 confirmed shared-origin groups; "
                    "any upstream press-release or social-media dependency remains possible/unconfirmed rather than verified."
                )
        return cleaned

    @staticmethod
    def _deduplicate_limitations(det_limits: str, llm_limits: Optional[str]) -> str:
        """Combines deterministic and LLM-noted constraints without repeating identical themes."""
        seen_norms: set[str] = set()
        seen_topics: set[str] = set()
        kept: List[str] = []

        topic_patterns = {
            "missing_primary": ("primary source", "primary-document", "secondary sources only", "secondary corroboration"),
            "no_opposing": ("no opposing evidence", "absence of opposing"),
            "uncertain": ("uncertain reporting independence", "uncertain independence"),
            "duplicates": ("duplicate or near-duplicate", "duplicate source"),
            "shared_origin": ("shared-origin reporting",),
        }

        combined = [det_limits or ""]
        if llm_limits and str(llm_limits).strip():
            combined.append(str(llm_limits).strip())

        for block in combined:
            for sent in re.split(r"(?<=[.!?])\s+", block):
                s = sent.strip()
                if not s:
                    continue
                norm = re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
                if not norm or norm in seen_norms:
                    continue
                matched_topic = next(
                    (t for t, cues in topic_patterns.items() if any(c in s.lower() for c in cues)),
                    None,
                )
                if matched_topic and matched_topic in seen_topics:
                    continue
                seen_norms.add(norm)
                if matched_topic:
                    seen_topics.add(matched_topic)
                kept.append(s if s.endswith((".", "!", "?")) else s + ".")

        return " ".join(kept) if kept else (det_limits or "Evidence subject to live web retrieval scope.")

    def generate_report(
        self,
        raw_claim: str,
        subclaims: List[SubClaim],
        evidence: List[EvidenceItem],
        verifications: List[SubClaimVerification],
        state: FactCheckState
    ) -> FactCheckReport:
        """
        Synthesizes the complete fact-checking dossier across transparent report sections.
        """
        state.agent_logs.append(f"[{self.name}] Synthesizing final fact-checking dossier and deterministic confidence audit...")

        audited_evidence, source_audit = self._ensure_audited_evidence(evidence, state)
        unique_evidence = [e for e in audited_evidence if not e.is_duplicate]

        # Segregate unique evidence items by stance for transparent accountability
        supporting_evidence = [e for e in unique_evidence if e.stance_tag == "SUPPORTING"]
        opposing_evidence = [e for e in unique_evidence if e.stance_tag == "OPPOSING"]
        neutral_evidence = [e for e in unique_evidence if e.stance_tag in ("NEUTRAL", "CONTEXT")]
        context_evidence = neutral_evidence

        # Deterministic heuristic confidence calculation (strictly non-ML, non-arbitrary)
        det_conf = compute_deterministic_confidence(
            audited_evidence,
            audit=source_audit.model_dump(),
        )

        verifications_summary = [
            {
                "subclaim_id": v.subclaim_id,
                "statement": v.subclaim_statement,
                "stance": v.stance,
                "confidence": v.confidence_score,
                "reasoning": v.reasoning,
            }
            for v in verifications
        ]

        evidence_summary = [
            {
                "title": e.title,
                "domain": e.domain,
                "stance": e.stance_tag,
                "source_tier": e.source_tier,
                "credibility_score": e.credibility_score,
                "credibility_category": e.credibility_category,
                "relevance_score": e.relevance_score,
                "directness": e.evidence_directness,
                "independence_group": e.independence_group_id,
                "independence_status": e.independence_status,
                "url": e.url,
                "excerpt": e.snippet,
            }
            for e in unique_evidence
        ]

        # Note: state.ml_signal is intentionally EXCLUDED from report_prompt so it NEVER influences verdict/confidence
        report_prompt = f"""
You are the Chief Fact-Checking Editor for TruthLens AI.
Synthesize the complete multi-agent investigation into an objective, highly transparent final report.

Original Claim Investigated:
"{raw_claim}"

Atomic Sub-Claim Verifications:
{verifications_summary}

Compiled Unique Evidence:
{evidence_summary}

Deterministic Source Audit:
- Total Retrieved Sources: {source_audit.total_retrieved}
- Unique Sources After Deduplication: {source_audit.unique_sources}
- Suspected Duplicate Sources: {source_audit.duplicate_count}
- Primary Sources (Claim-Verifying): {source_audit.primary_sources_count}
- Secondary Sources: {source_audit.secondary_sources_count}
- Unclassified-Tier Sources: {source_audit.unclassified_sources_count} (Primary + Secondary + Unclassified = {source_audit.primary_sources_count + source_audit.secondary_sources_count + source_audit.unclassified_sources_count} == {source_audit.unique_sources} Unique)
- Confirmed Independent Groups: {source_audit.confirmed_independent_groups} ({source_audit.confirmed_supporting_groups} supporting, {source_audit.confirmed_opposing_groups} opposing)
- Shared-Origin Groups: {source_audit.shared_origin_groups}
- Uncertain-Independence Sources: {source_audit.uncertain_independence_count} ({source_audit.uncertain_supporting_groups} supporting, {source_audit.uncertain_opposing_groups} opposing)
- Stance Matrix Counts (Unique): {source_audit.supporting_count} Supporting, {source_audit.opposing_count} Opposing, {source_audit.neutral_count} Neutral/Context
- Opposing Evidence Note: {source_audit.opposing_evidence_note}

{'CRITICAL PRIMARY-SOURCE CONSTRAINT: Zero claim-verifying official primary sources were retrieved (Primary Sources = 0). Distinguish the responsible agency from direct primary documentation: you MUST NOT state that official/ISRO documentation, records, or primary sources confirm the claim, and MUST state that historical corroboration relies on secondary sources.' if source_audit.missing_primary_source else 'Claim-verifying official primary documentation was retrieved and included in the audit.'}
{'CONSENSUS WORDING CONSTRAINT: Not all unique sources support the claim (' + str(source_audit.supporting_count) + ' supporting, ' + str(source_audit.opposing_count) + ' opposing, ' + str(source_audit.neutral_count) + ' neutral/contextual/irrelevant out of ' + str(source_audit.unique_sources) + '). NEVER say "all identified sources concur" or "all retrieved sources agree".' if source_audit.neutral_count > 0 or source_audit.supporting_count < source_audit.unique_sources else ''}

Deterministic Confidence Factors (for narrative alignment only):
- Raw Heuristic Factor Score: {det_conf.get('raw_heuristic_score')} | Evidence-Qualified Level: {det_conf['qualitative_level']} (Sufficiency: {det_conf['sufficiency_status']})
- Reliability: {det_conf['source_reliability_score']}
- Relevance: {det_conf['source_relevance_score']}
- Independent Agreement: {det_conf['consensus_agreement_score']}
- Unique Quantity: {det_conf['evidence_quantity_score']}

Instructions for Factual Rigor & Transparency:
1. 'verdict': Select exactly ONE of:
   - 'VERIFIED TRUE' (Fully corroborated by authoritative consensus)
   - 'MOSTLY TRUE' (Accurate in main substance, minor details slightly off)
   - 'MIXED / HALF TRUE' (Contains both significant truth and falsehoods / myths)
   - 'MOSTLY FALSE' (Contains small grain of truth but distorts or omits critical facts)
   - 'DEBUNKED / FALSE' (Factually incorrect, debunked myth, or contradicted by evidence)
   - 'UNVERIFIED / INSUFFICIENT EVIDENCE' (Insufficient reliable data exists)
2. 'executive_summary': Clear 2-3 paragraph synthesis grounded strictly in the retrieved evidence and canonical audit counts above. Never imply primary agency documents were retrieved when Primary Sources = 0; never claim all sources concur when neutral/contextual/unclassified items exist.
3. 'historical_nuance_analysis': Distinguish established scientific/historical/official facts from interpretations or folklore.
4. 'source_reliability_analysis': Summarize primary vs secondary vs unclassified mix, confirmed independent supporting/opposing groups, uncertain sources kept separate, duplicates excluded, and missing primary sources if any.
5. 'potential_biases': Note observable source-mix, institutional concentration, or confirmed shared-origin groups ({source_audit.shared_origin_groups}) ONLY. Distinguish confirmed shared-origin groups from possible/unconfirmed reporting dependency; NEVER present possible syndication as confirmed, and NEVER claim the pool is unbiased or deliberately misleading.
6. 'limitations': Concisely state non-redundant research constraints (missing claim-verifying primary sources, zero opposing results without claiming universal consensus, undated articles, or sparse independent groups).
7. LANGUAGE GUARD:
   - Never use "overwhelming evidence" when qualitative level is MODERATE or LOW, or sufficiency is PARTIAL, LIMITED, or INSUFFICIENT.
   - Never write "no credible evidence contradicting" unless exhaustively verified; instead write "no opposing evidence was found in the retrieved sources".
   - Always treat the score as a heuristic estimate, never a calibrated probability.

Respond with ONLY valid JSON:
{{
  "verdict": "MIXED / HALF TRUE",
  "executive_summary": "Two to three well-structured paragraphs summarizing findings...",
  "historical_nuance_analysis": "Detailed breakdown distinguishing established empirical facts from folklore...",
  "source_reliability_analysis": "Evaluation of primary, secondary, and unclassified sources, credibility, and independence...",
  "potential_biases": "Observable source-mix, publisher concentration, or syndication risks only...",
  "limitations": "Concise non-redundant retrieval scope constraints..."
}}
"""
        verdict = "UNVERIFIED / INSUFFICIENT EVIDENCE"
        exec_summary = "Investigation completed across retrieved live web sources."
        historical_nuance = None
        source_reliability_desc = None
        biases = None
        limitations = det_conf["limitations"]

        try:
            report_data = self.llm.generate_json(report_prompt)
            raw_v = str(report_data.get("verdict", "")).strip().upper()

            for valid_v in settings.VERDICTS:
                if valid_v in raw_v or raw_v in valid_v:
                    verdict = valid_v
                    break
            else:
                verdict = raw_v or "UNVERIFIED / INSUFFICIENT EVIDENCE"

            exec_summary = report_data.get("executive_summary") or exec_summary
            historical_nuance = report_data.get("historical_nuance_analysis")
            source_reliability_desc = report_data.get("source_reliability_analysis")
            biases = report_data.get("potential_biases")
            llm_limits = report_data.get("limitations")
            limitations = self._deduplicate_limitations(det_conf["limitations"], llm_limits)
        except Exception as e:
            logger.warning(f"Report synthesis fallback: {e}")
            refute_count = sum(1 for v in verifications if v.stance == "REFUTES")
            support_count = sum(1 for v in verifications if v.stance == "SUPPORTS")
            if source_audit.unique_sources < 2 and support_count + refute_count == 0:
                verdict = "UNVERIFIED / INSUFFICIENT EVIDENCE"
            elif refute_count > 0 and support_count > 0:
                verdict = "MIXED / HALF TRUE"
            elif refute_count > support_count:
                verdict = "DEBUNKED / FALSE"
            elif support_count > refute_count and source_audit.unique_sources >= 1:
                verdict = "VERIFIED TRUE" if source_audit.unique_sources >= 2 else "MOSTLY TRUE"
            else:
                verdict = "UNVERIFIED / INSUFFICIENT EVIDENCE"

        # Enforce insufficient-evidence guard: zero unique usable sources cannot be VERIFIED TRUE
        if source_audit.unique_sources == 0:
            verdict = "UNVERIFIED / INSUFFICIENT EVIDENCE"

        qual_lvl = det_conf["qualitative_level"]
        suff_stat = det_conf["sufficiency_status"]
        missing_prim = source_audit.missing_primary_source
        sup_cnt = source_audit.supporting_count
        uniq_cnt = source_audit.unique_sources
        neut_cnt = source_audit.neutral_count
        exec_summary = self._sanitize_report_narrative(
            exec_summary, qual_lvl, suff_stat, source_audit.opposing_count, missing_prim,
            supporting_count=sup_cnt, unique_sources=uniq_cnt, neutral_count=neut_cnt,
        ) or exec_summary
        source_reliability_desc = self._sanitize_report_narrative(
            source_reliability_desc, qual_lvl, suff_stat, source_audit.opposing_count, missing_prim,
            supporting_count=sup_cnt, unique_sources=uniq_cnt, neutral_count=neut_cnt,
        )
        historical_nuance = self._sanitize_report_narrative(
            historical_nuance, qual_lvl, suff_stat, source_audit.opposing_count, missing_prim,
            supporting_count=sup_cnt, unique_sources=uniq_cnt, neutral_count=neut_cnt,
        )
        biases = self._sanitize_bias_text(biases, shared_origin_groups=source_audit.shared_origin_groups)
        limitations = self._sanitize_report_narrative(
            limitations, qual_lvl, suff_stat, source_audit.opposing_count, missing_prim,
            supporting_count=sup_cnt, unique_sources=uniq_cnt, neutral_count=neut_cnt,
        ) or det_conf["limitations"]

        conf_limits = (
            f"Sufficiency: {det_conf['sufficiency_status']}. {det_conf['limitations']}"
        )
        calculated_score = det_conf["calculated_score"]
        confidence_assessment = ConfidenceAssessment(
            qualitative_level=det_conf["qualitative_level"],
            sufficiency_status=det_conf["sufficiency_status"],
            confidence_label_note=det_conf["confidence_label_note"],
            raw_heuristic_score=det_conf.get("raw_heuristic_score"),
            calculated_score=calculated_score,
            qualified_confidence_label=det_conf.get("qualified_confidence_label", ""),
            source_reliability_score=det_conf["source_reliability_score"],
            source_relevance_score=det_conf["source_relevance_score"],
            consensus_agreement_score=det_conf["consensus_agreement_score"],
            evidence_quantity_score=det_conf["evidence_quantity_score"],
            score_explanation=det_conf["score_explanation"],
            limitations=conf_limits,
        )

        references = [
            f"{e.title} — {e.domain} ({e.url})"
            for e in unique_evidence if e.url
        ]

        final_report = FactCheckReport(
            claim=raw_claim,
            verdict=verdict,
            confidence_score=calculated_score if calculated_score is not None else 0.25,
            confidence_assessment=confidence_assessment,
            ml_signal=state.ml_signal,
            executive_summary=exec_summary,
            subclaims=subclaims,
            verifications=verifications,
            evidence_sources=audited_evidence,
            supporting_evidence=supporting_evidence,
            opposing_evidence=opposing_evidence,
            context_evidence=context_evidence,
            neutral_evidence=neutral_evidence,
            source_audit=source_audit,
            source_reliability_analysis=source_reliability_desc,
            historical_nuance_analysis=historical_nuance,
            potential_biases=biases,
            limitations=limitations,
            references=references,
            created_at=datetime.now(timezone.utc),
        )

        state.final_report = final_report
        conf_display = f"{int(calculated_score * 100)}%" if calculated_score is not None else det_conf["qualitative_level"]
        state.agent_logs.append(
            f"[{self.name}] Investigation concluded with verdict: '{verdict}' "
            f"(Heuristic Confidence: {conf_display} [{det_conf['qualitative_level']}])."
        )
        return final_report
