"""
TruthLens AI - Evidence Agent
=============================
Agent 02 in the Multi-Agent Pipeline.
Responsibilities:
- Evaluates live search citations objectively against the claim using Google Gemini.
- Classifies evidence into SUPPORTING, OPPOSING, or NEUTRAL (preserving CONTEXT compatibility).
- Separates source credibility assessment from claim-specific relevance & directness.
- Preserves duplicate/independence metadata and explicitly reports zero opposing sources.
"""

import logging
from typing import List, Dict, Any
from backend.core.models import SubClaim, EvidenceItem, FactCheckState, SourceAuditSummary
from backend.core.llm import GeminiClient
from backend.tools.search_tools import is_trusted_domain, extract_domain
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    calibrate_claim_evidence_relevance,
    _clamp_unit_float,
)

logger = logging.getLogger(__name__)


class EvidenceAgent:
    """
    Evidence Agent:
    Uses Gemini alongside deterministic source-quality auditing to classify
    supporting, opposing, and neutral evidence without fabricating balance.
    """

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client
        self.name = "Evidence Agent"

    def evaluate_evidence(
        self,
        claim: str,
        subclaims: List[SubClaim],
        raw_results: List[Dict[str, Any]],
        state: FactCheckState
    ) -> List[EvidenceItem]:
        """
        Evaluates and classifies raw search hits into structured EvidenceItems.
        """
        state.agent_logs.append(
            f"[{self.name}] Auditing and evaluating {len(raw_results)} retrieved citation(s)..."
        )

        if not raw_results:
            state.agent_logs.append(f"[{self.name}] No live search results found to analyze.")
            state.source_audit = SourceAuditSummary(
                total_retrieved=0,
                unique_sources=0,
                duplicate_count=0,
                primary_sources_count=0,
                secondary_sources_count=0,
                independent_groups_count=0,
                uncertain_independence_count=0,
                supporting_count=0,
                opposing_count=0,
                neutral_count=0,
                missing_primary_source=True,
                opposing_evidence_note="No opposing evidence found in the retrieved sources.",
            )
            return []

        # Run deduplication & credibility auditing safely if not already populated
        try:
            analyzed = analyze_sources_and_independence(raw_results)
            audited_results = analyzed["items"]
            audit_info = analyzed["audit"]
        except Exception as exc:
            logger.warning(f"Source quality analysis fallback: {exc}")
            audited_results = [dict(r) for r in raw_results]
            audit_info = {
                "total_retrieved": len(raw_results),
                "unique_sources": len(raw_results),
                "duplicate_count": 0,
                "primary_sources_count": 0,
                "secondary_sources_count": len(raw_results),
                "independent_groups_count": len(raw_results),
                "uncertain_independence_count": len(raw_results),
                "missing_primary_source": True,
            }

        # Evaluate up to 12 prioritized unique sources with Gemini
        unique_indices = [i for i, r in enumerate(audited_results) if not r.get("is_duplicate", False)]
        eval_indices = unique_indices[:12]

        sources_summary = []
        for pos, orig_idx in enumerate(eval_indices):
            r = audited_results[orig_idx]
            sources_summary.append({
                "source_index": pos,
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "domain": r.get("domain", extract_domain(r.get("url", ""))),
                "source_tier": r.get("source_tier", "UNKNOWN"),
                "credibility_category": r.get("credibility_category", "Unclassified Web Source"),
                "published_date": r.get("published_date"),
                "snippet": str(r.get("snippet", ""))[:450],
            })

        evidence_prompt = f"""
You are a senior objective evidence verification analyst.
Evaluate these retrieved web sources strictly in relation to the main claim:
Main Claim: "{claim}"

Web Sources:
{sources_summary}

CRITICAL EVALUATION RULES:
1. 'stance_tag': Choose strictly ONE of:
   - 'SUPPORTING': Source provides retrospective factual confirmation that directly or indirectly affirms the claimed event occurred or attribution holds.
   - 'OPPOSING': Source provides factual evidence that refutes, contradicts, debunks, or disproves the claim.
   - 'NEUTRAL': Source describes preparation/planning/scheduled announcements without confirming completion, discusses institutional collaboration/outreach/leadership background without verifying the event, is inconclusive, or is unrelated.
   IMPORTANT:
   - Evidence of preparation, planning, or a scheduled/announced future date ("is preparing to launch", "ISRO announced the launch date", "scheduled to launch", "will launch") does NOT confirm execution: classify as NEUTRAL.
   - An official institutional article discussing mission collaboration, outreach, or background is NOT primary verification of the launch event: classify as NEUTRAL / CONTEXT unless it explicitly confirms launch execution.
   - A source merely mentioning a topic is NOT automatically SUPPORTING (classify it as NEUTRAL).
   - A source that does not mention the claim is NOT OPPOSING (classify it as NEUTRAL).
   - Do NOT invent opposing evidence if none exists in the sources.
2. 'evidence_directness':
   - 'DIRECT': Source retrospectively and directly confirms/refutes the exact claimed event or attribution (do NOT downgrade an explicit retrospective launch statement like "launched on July 14, 2023" to INDIRECT merely because landing is also mentioned in the excerpt).
   - 'INDIRECT': Source gives partial/indirect evidence (e.g., a landing-only report indirectly implies a prior launch occurred, without explicitly confirming the launch).
   - 'CONTEXT': Source gives announcement/preparation background, institutional mission collaboration, earlier project timeline (e.g., an earlier 2022 target before 2023 launch), or leadership/attribution context.
   - 'IRRELEVANT': Source discusses a completely different mission/future year or unrelated topic that does not materially help verify any subclaim.
3. 'relevance_score': Float between 0.0 and 1.0 measuring how directly this source addresses the claim (separate from domain credibility).
   - Do NOT assign 0.65, 0.90, or 1.0 solely for matching keywords or dates.
   - Scheduled/preparing announcements or downstream landing reports for a launch-date claim must NOT receive 1.0 DIRECT relevance.
4. 'relevance_explanation': Concise 1-sentence explanation of why this source is relevant, indirect, contextual, or irrelevant.
5. 'key_excerpt': Concise 1-2 sentence factual excerpt grounded strictly in the provided snippet (never invent quotes or dates).

Respond with ONLY a JSON array formatted like:
[
  {{
    "source_index": 0,
    "stance_tag": "SUPPORTING" | "OPPOSING" | "NEUTRAL",
    "evidence_directness": "DIRECT" | "INDIRECT" | "CONTEXT" | "IRRELEVANT",
    "relevance_score": 0.85,
    "relevance_explanation": "Directly reports mission telemetry confirming the claim.",
    "key_excerpt": "Precise factual finding from the source snippet"
  }}
]
"""
        classified_map: Dict[int, Dict[str, Any]] = {}
        try:
            analysis = self.llm.generate_json(evidence_prompt)
            if isinstance(analysis, dict) and "results" in analysis:
                analysis = analysis["results"]
            if isinstance(analysis, list):
                for item in analysis:
                    if not isinstance(item, dict):
                        continue
                    s_idx = item.get("source_index")
                    if s_idx is not None and isinstance(s_idx, int) and 0 <= s_idx < len(eval_indices):
                        orig_idx = eval_indices[s_idx]
                        raw_stance = str(item.get("stance_tag", "NEUTRAL")).strip().upper()
                        if raw_stance == "CONTEXT":
                            raw_stance = "NEUTRAL"
                        if raw_stance not in ("SUPPORTING", "OPPOSING", "NEUTRAL"):
                            raw_stance = "NEUTRAL"

                        raw_dir = str(item.get("evidence_directness", "INDIRECT")).strip().upper()
                        if raw_dir not in ("DIRECT", "INDIRECT", "CONTEXT", "IRRELEVANT"):
                            raw_dir = "INDIRECT"

                        rel_score = _clamp_unit_float(item.get("relevance_score", None), default=0.45)

                        classified_map[orig_idx] = {
                            "stance_tag": raw_stance,
                            "evidence_directness": raw_dir,
                            "relevance_score": rel_score,
                            "relevance_explanation": str(item.get("relevance_explanation", "") or "").strip(),
                            "key_excerpt": str(item.get("key_excerpt", "") or "").strip(),
                        }
        except Exception as e:
            logger.warning(f"Evidence classification fallback (defaulting unclassified items to NEUTRAL): {e}")
            state.agent_logs.append(
                f"[{self.name}] LLM classification fallback activated ({type(e).__name__}); unclassified items marked NEUTRAL."
            )

        # Map URL -> original classification so duplicates inherit original stance/relevance metadata cleanly
        url_to_class: Dict[str, Dict[str, Any]] = {}
        for orig_idx, c_info in classified_map.items():
            u = str(audited_results[orig_idx].get("url", ""))
            if u:
                url_to_class[u] = c_info

        structured_evidence: List[EvidenceItem] = []
        for idx, r in enumerate(audited_results):
            url = str(r.get("url", "") or "").strip()
            domain = r.get("domain") or extract_domain(url)
            trusted = bool(r.get("is_trusted", is_trusted_domain(url)))

            c_info = classified_map.get(idx)
            if c_info is None and r.get("duplicate_of"):
                c_info = url_to_class.get(str(r.get("duplicate_of")))
            c_info = c_info or {}

            raw_snippet = str(r.get("snippet", "") or "").strip()
            raw_title = str(r.get("title", "Web Source") or "Web Source")
            excerpt = c_info.get("key_excerpt") or raw_snippet

            raw_stance = c_info.get("stance_tag", "NEUTRAL")
            raw_rel = c_info.get("relevance_score", None)
            raw_expl = c_info.get("relevance_explanation") or (
                "Unclassified by LLM; snippet retained for manual inspection."
                if idx not in classified_map
                else ""
            )
            raw_dir = c_info.get("evidence_directness", "INDIRECT" if idx in classified_map else "UNKNOWN")

            # Apply deterministic temporal & event-state relevance calibration
            calibrated = calibrate_claim_evidence_relevance(
                claim=claim,
                title=raw_title,
                snippet=f"{raw_snippet} {excerpt}".strip(),
                stance_tag=raw_stance,
                directness=raw_dir,
                llm_relevance_score=raw_rel,
                relevance_explanation=raw_expl,
                published_date=r.get("published_date"),
                subclaims=subclaims,
            )

            raw_tier = r.get("source_tier", "UNKNOWN") if r.get("source_tier") in ("PRIMARY", "SECONDARY", "UNKNOWN") else "UNKNOWN"
            raw_cat = str(r.get("credibility_category", "Unclassified Web Source"))
            # Keep publisher identity/credibility separate from claim-specific primary verification role:
            # an official/institutional document that is NEUTRAL/CONTEXT/IRRELEVANT does not count as primary verification.
            if raw_tier == "PRIMARY" and (
                calibrated["stance_tag"] == "NEUTRAL"
                or calibrated["evidence_directness"] in ("CONTEXT", "IRRELEVANT", "UNKNOWN")
            ):
                claim_source_tier = "SECONDARY"
                if raw_cat == "Official Primary Source":
                    raw_cat = "Official / Institutional Source"
            else:
                claim_source_tier = raw_tier

            structured_evidence.append(EvidenceItem(
                title=raw_title,
                url=url,
                snippet=excerpt,
                domain=domain,
                is_trusted_domain=trusted,
                stance_tag=calibrated["stance_tag"],
                canonical_url=r.get("canonical_url"),
                published_date=r.get("published_date"),
                retrieval_query=r.get("retrieval_query"),
                search_provider=r.get("search_provider"),
                credibility_score=int(r.get("credibility_score", 48)),
                credibility_category=raw_cat,
                credibility_reason=str(r.get("credibility_reason", "")),
                publisher_identity=r.get("publisher_identity"),
                source_tier=claim_source_tier,
                relevance_score=calibrated["relevance_score"],
                relevance_explanation=calibrated["relevance_explanation"],
                evidence_directness=calibrated["evidence_directness"],
                is_duplicate=bool(r.get("is_duplicate", False)),
                duplicate_of=r.get("duplicate_of"),
                duplicate_reason=r.get("duplicate_reason"),
                independence_group_id=r.get("independence_group_id"),
                independence_status=r.get("independence_status", "UNCERTAIN"),
                grouping_reason=str(r.get("grouping_reason", "") or ""),
                publisher_context=r.get("publisher_context"),
                shared_origin_hint=r.get("shared_origin_hint"),
            ))

        unique_evidence = [e for e in structured_evidence if not e.is_duplicate]
        supporting_count = sum(1 for e in unique_evidence if e.stance_tag == "SUPPORTING")
        opposing_count = sum(1 for e in unique_evidence if e.stance_tag == "OPPOSING")
        neutral_count = sum(1 for e in unique_evidence if e.stance_tag in ("NEUTRAL", "CONTEXT"))
        primary_cnt = sum(1 for e in unique_evidence if e.source_tier == "PRIMARY")
        secondary_cnt = sum(1 for e in unique_evidence if e.source_tier == "SECONDARY")
        unclassified_cnt = sum(
            1 for e in unique_evidence if e.source_tier not in ("PRIMARY", "SECONDARY")
        )
        primary_verifying_cnt = sum(
            1 for e in unique_evidence
            if e.source_tier == "PRIMARY"
            and e.stance_tag in ("SUPPORTING", "OPPOSING")
            and e.evidence_directness not in ("CONTEXT", "IRRELEVANT")
        )

        # Compute directional confirmed vs uncertain group counts consistently with confidence engine
        grp_stances: Dict[str, List[str]] = {}
        grp_status: Dict[str, str] = {}
        for idx, e in enumerate(unique_evidence):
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
            if opposing_count == 0
            else f"{opposing_count} opposing unique source(s) identified."
        )

        state.evidence = structured_evidence
        state.source_audit = SourceAuditSummary(
            total_retrieved=audit_info["total_retrieved"],
            unique_sources=audit_info["unique_sources"],
            duplicate_count=audit_info["duplicate_count"],
            primary_sources_count=primary_cnt,
            secondary_sources_count=secondary_cnt,
            unclassified_sources_count=unclassified_cnt,
            primary_verifying_count=primary_verifying_cnt,
            independent_groups_count=audit_info["independent_groups_count"],
            confirmed_independent_groups=audit_info.get("confirmed_independent_groups", 0),
            confirmed_supporting_groups=conf_sup_grps,
            confirmed_opposing_groups=conf_opp_grps,
            shared_origin_groups=audit_info.get("shared_origin_groups", 0),
            uncertain_independence_count=audit_info["uncertain_independence_count"],
            uncertain_supporting_groups=unc_sup_grps,
            uncertain_opposing_groups=unc_opp_grps,
            supporting_count=supporting_count,
            opposing_count=opposing_count,
            neutral_count=neutral_count,
            missing_primary_source=(primary_verifying_cnt == 0),
            opposing_evidence_note=opposing_note,
        )

        state.agent_logs.append(
            f"[{self.name}] Categorized unique evidence: {supporting_count} Supporting, "
            f"{opposing_count} Opposing, {neutral_count} Neutral/Context "
            f"({audit_info['duplicate_count']} duplicate(s) flagged)."
        )
        if opposing_count == 0:
            state.agent_logs.append(f"[{self.name}] {opposing_note}")
        return structured_evidence
