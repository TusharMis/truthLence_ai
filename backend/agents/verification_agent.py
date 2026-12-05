"""
TruthLens AI - Verification Agent
=================================
Agent 03 in the Multi-Agent Pipeline.
Responsibilities:
- Rigorous cross-examination of sub-claims against unique supporting, opposing,
  and neutral evidence items (without letting duplicate URLs inflate consensus).
- Stance classification (SUPPORTS, REFUTES, MIXED, INCONCLUSIVE).
- Transparent 4-factor confidence scoring and URL-traceable reasoning.
"""

import logging
from typing import List
from backend.core.models import SubClaim, EvidenceItem, SubClaimVerification, FactCheckState
from backend.core.llm import GeminiClient

logger = logging.getLogger(__name__)


class VerificationAgent:
    """
    Verification Agent:
    Cross-checks propositions against deduplicated, source-tiered evidence using Gemini reasoning.
    """

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client
        self.name = "Verification Agent"

    def verify_subclaims(
        self,
        subclaims: List[SubClaim],
        evidence: List[EvidenceItem],
        state: FactCheckState
    ) -> List[SubClaimVerification]:
        """
        Cross-checks atomic propositions against gathered evidence to formulate reasoned verifications.
        """
        state.agent_logs.append(f"[{self.name}] Cross-examining propositions against deduplicated evidence matrix...")

        if not subclaims:
            return []

        unique_evidence = [e for e in evidence if not getattr(e, "is_duplicate", False)]
        eval_evidence = unique_evidence if unique_evidence else evidence

        # Prepare evidence digest preserving credibility, tier, directness, and independence groups
        evidence_digest = []
        for e in eval_evidence:
            evidence_digest.append({
                "url": e.url,
                "title": e.title,
                "domain": e.domain,
                "source_tier": getattr(e, "source_tier", "UNKNOWN"),
                "credibility_score": getattr(e, "credibility_score", 50),
                "credibility_category": getattr(e, "credibility_category", "Unclassified Web Source"),
                "is_trusted": e.is_trusted_domain,
                "stance": e.stance_tag,
                "directness": getattr(e, "evidence_directness", "UNKNOWN"),
                "relevance_score": getattr(e, "relevance_score", 0.5),
                "independence_group": getattr(e, "independence_group_id", None),
                "independence_status": getattr(e, "independence_status", "UNCERTAIN"),
                "finding": e.snippet,
            })

        verifications: List[SubClaimVerification] = []
        valid_urls = {e.url for e in evidence if e.url}

        for sc in subclaims:
            verification_prompt = f"""
You are a senior forensic fact-checking analyst.
Evaluate THIS specific atomic sub-claim independently against the compiled unique evidence items.
Do not treat evidence for a different sub-claim (e.g., institutional ownership vs launch date occurrence) or a scheduled/announced plan as direct proof of this sub-claim.
Distinguish primary official documentation from secondary reporting and folklore.

Sub-Claim ID: {sc.id}
Sub-Claim Statement: "{sc.statement}"

Compiled Unique Evidence:
{evidence_digest}

Evaluation Guidelines:
1. 'stance': Exactly one of 'SUPPORTS', 'REFUTES', 'MIXED', or 'INCONCLUSIVE'.
   - 'SUPPORTS': Authoritative direct evidence affirms the proposition.
   - 'REFUTES': Credible evidence disproves or debunks the proposition.
   - 'MIXED': Proposition contains partial truth mixed with significant inaccuracy or conflict.
   - 'INCONCLUSIVE': Insufficient direct or independent evidence to verify (absence of opposing evidence is NOT automatic consensus).
2. 'factor_evaluation' (0.0 to 1.0):
   - 'reliability': Source credibility authority (primary official/peer-reviewed > reputable news > secondary/unclassified).
   - 'relevance': Direct correspondence to this specific proposition (indirect/neutral mentions score lower).
   - 'agreement': Consensus across INDEPENDENT evidence groups (sources sharing an independence_group count as ONE confirmation; conflicting groups reduce agreement).
   - 'quantity': Sufficiency of independent evidence groups (fewer than 2 independent groups cannot achieve high quantity).
   calculated_confidence = round(0.35 * reliability + 0.25 * relevance + 0.25 * agreement + 0.15 * quantity, 2)
3. 'reasoning': 2-3 sentence logical justification referencing primary vs secondary sources, any missing official sources, and independence limitations.
4. 'supporting_urls': Array of ONLY real URLs from the provided evidence list that substantiate this finding.

Respond with ONLY valid JSON:
{{
  "stance": "SUPPORTS" | "REFUTES" | "MIXED" | "INCONCLUSIVE",
  "reliability": 0.8,
  "relevance": 0.9,
  "agreement": 0.8,
  "quantity": 0.7,
  "calculated_confidence": 0.81,
  "reasoning": "Clear factual reasoning referencing evidence findings...",
  "supporting_urls": ["exact_url_from_evidence_list"]
}}
"""
            try:
                res = self.llm.generate_json(verification_prompt)
                stance = str(res.get("stance", "INCONCLUSIVE")).upper()
                if stance not in ("SUPPORTS", "REFUTES", "MIXED", "INCONCLUSIVE"):
                    stance = "INCONCLUSIVE"

                rel = max(0.0, min(1.0, float(res.get("reliability", 0.6))))
                rev = max(0.0, min(1.0, float(res.get("relevance", 0.6))))
                agr = max(0.0, min(1.0, float(res.get("agreement", 0.5))))
                qty = max(0.0, min(1.0, float(res.get("quantity", 0.5))))

                calculated = round(0.35 * rel + 0.25 * rev + 0.25 * agr + 0.15 * qty, 2)
                score = float(res.get("calculated_confidence", calculated))
                score = max(0.0, min(1.0, score))

                reasoning = str(res.get("reasoning", "Evidence evaluated against proposition.") or "Evidence evaluated against proposition.")

                raw_urls = res.get("supporting_urls", [])
                confirmed_urls = [u for u in raw_urls if u in valid_urls]
                if not confirmed_urls and eval_evidence:
                    confirmed_urls = [eval_evidence[0].url]

                verifications.append(SubClaimVerification(
                    subclaim_id=sc.id,
                    subclaim_statement=sc.statement,
                    stance=stance,
                    confidence_score=score,
                    reasoning=reasoning,
                    supporting_urls=confirmed_urls,
                ))
            except Exception as e:
                logger.warning(f"Verification parsing error for {sc.id}: {e}")
                verifications.append(SubClaimVerification(
                    subclaim_id=sc.id,
                    subclaim_statement=sc.statement,
                    stance="INCONCLUSIVE",
                    confidence_score=0.45,
                    reasoning=f"Automatic cross-check fallback due to verification error: {type(e).__name__}",
                    supporting_urls=[e.url for e in eval_evidence[:1]],
                ))

        state.verifications = verifications
        state.agent_logs.append(
            f"[{self.name}] Completed forensic verification for {len(verifications)} subclaim(s)."
        )
        return verifications
