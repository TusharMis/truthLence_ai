"""
TruthLens AI - Research Agent
=============================
Agent 01 in the Multi-Agent Pipeline.
Responsibilities:
- Deconstructs the user's input claim into verifiable atomic sub-claims.
- Formulates targeted queries prioritizing official/primary sources alongside
  independent reporting and potentially contradicting evidence.
- Dispatches queries to Tavily Search API (or DDGS fallback) without crashing on failures.
- Runs URL canonicalization, deduplication, and source-priority ranking.
"""

import logging
import re
from typing import List, Dict, Any
from backend.core.models import SubClaim, FactCheckState, SourceAuditSummary
from backend.core.llm import GeminiClient
from backend.tools.search_tools import SearchEngine
from backend.tools.source_quality import (
    analyze_sources_and_independence,
    assess_source_credibility,
    canonicalize_url,
)

logger = logging.getLogger(__name__)

PRIMARY_QUERY_CUES = (
    "official", "report", "study", "paper", "journal", ".gov", ".edu",
    "documentation", "press release", "statement", "data",
)


class ResearchAgent:
    """
    Research Agent:
    Deconstructs complex assertions and performs prioritized live web intelligence gathering.
    """

    def __init__(self, llm_client: GeminiClient, search_engine: SearchEngine):
        self.llm = llm_client
        self.search = search_engine
        self.name = "Research Agent"

    @staticmethod
    def _ensure_primary_source_query(claim: str, subclaims: List[SubClaim]) -> None:
        """
        Ensures at least one query explicitly targets primary/official documentation
        so secondary articles are not the sole source tier searched.
        """
        all_queries = " ".join(q.lower() for sc in subclaims for q in sc.search_queries)
        if any(cue in all_queries for cue in PRIMARY_QUERY_CUES):
            return
        if subclaims:
            primary_q = f"{subclaims[0].statement.strip()} official report documentation study"
            if primary_q not in subclaims[0].search_queries:
                subclaims[0].search_queries.insert(0, primary_q)

    @staticmethod
    def _decompose_compound_fallback(claim: str) -> List[SubClaim]:
        """
        Deterministically splits compound institutional-action claims (e.g.,
        'The Indian government launched Chandrayaan-3 in 2023.') into atomic
        subclaims separating event occurrence/timing from institutional attribution.
        """
        clean_claim = (claim or "").strip()
        pattern = re.compile(
            r"^(?:the\s+)?(?P<actor>.+?)\s+"
            r"(?P<verb>launched|conducted|built|enacted|passed|approved|created|deployed)\s+"
            r"(?P<obj>.+?)\s+in\s+(?P<year>(?:19|20)\d{2})\.?$",
            re.IGNORECASE,
        )
        match = pattern.match(clean_claim)
        if match:
            actor = match.group("actor").strip()
            verb = match.group("verb").lower()
            obj = match.group("obj").strip()
            year = match.group("year").strip()
            return [
                SubClaim(
                    id="C1",
                    statement=f"{obj} was actually {verb} in {year}.",
                    entities=[obj, year],
                    search_queries=[
                        f"{obj} {verb} {year} official mission release telemetry",
                        f"{obj} {verb} date {year} independent report",
                        f"{obj} {verb} {year} delayed postponed fact check",
                    ],
                ),
                SubClaim(
                    id="C2",
                    statement=f"{obj} was conducted or {verb} by {actor} or its official programme.",
                    entities=[obj, actor],
                    search_queries=[
                        f"{obj} {actor} official agency programme documentation",
                        f"{obj} {actor} institutional responsibility",
                        f"{obj} {actor} fact check",
                    ],
                ),
            ]

        return [
            SubClaim(
                id="C1",
                statement=clean_claim,
                entities=[],
                search_queries=[
                    f"{clean_claim} official report documentation study",
                    clean_claim,
                    f"{clean_claim} fact check debunked criticism",
                ],
            )
        ]

    def analyze_and_search(self, claim: str, state: FactCheckState) -> List[SubClaim]:
        """
        Decomposes the raw claim using Gemini and executes live searches with Tavily/DDGS.
        Populates state.subclaims, state.raw_search_results, and preliminary state.source_audit.
        """
        state.agent_logs.append(f"[{self.name}] Analyzing claim structure and planning primary-first search queries...")

        decomp_prompt = f"""
You are a senior forensic research investigator.
Deconstruct this user claim or research question into 1 to 3 atomic, testable factual propositions.
Distinguish established scientific/historical/institutional facts from popular interpretations, folklore, or propaganda.

COMPOUND CLAIM RULE:
If a claim combines an actor/government and a dated event/action (for example, "<Actor/Government> <action> <mission/project> in <year>"), you MUST separate it into atomic propositions:
- Proposition 1: Whether the event/action actually occurred in that year/timeframe (e.g., "<mission> was actually launched in <year>").
- Proposition 2: The institutional/governmental attribution or agency conducting it (e.g., "The mission was conducted by <agency> under <government> programme").

For each proposition, formulate up to 3 targeted search queries in this priority order:
- Query 1 (Primary Official/Institutional): Target official government/agency documentation, institutional releases, or peer-reviewed research papers (e.g. ISRO official mission release, NIH/WHO study, NASA report).
- Query 2 (Independent Verification): Objective factual query for reputable independent reporting or specialist analysis.
- Query 3 (Contradicting / Critical Check): Query specifically checking for refutations, corrections, counter-evidence, or common myths.

Claim: "{claim}"

Respond with ONLY a JSON array of objects with this schema:
[
  {{
    "id": "C1",
    "statement": "The atomic factual assertion to test",
    "entities": ["entity1", "entity2"],
    "search_queries": [
      "primary official source or research study query",
      "independent factual verification query",
      "critical fact check or contradicting evidence query"
    ]
  }}
]
"""
        subclaims: List[SubClaim] = []
        try:
            raw_subclaims = self.llm.generate_json(decomp_prompt)
            if isinstance(raw_subclaims, dict) and "subclaims" in raw_subclaims:
                raw_subclaims = raw_subclaims["subclaims"]

            if isinstance(raw_subclaims, list):
                for idx, sc in enumerate(raw_subclaims):
                    if not isinstance(sc, dict):
                        continue
                    cid = sc.get("id") or f"C{idx + 1}"
                    statement = sc.get("statement") or claim
                    entities = sc.get("entities", [])
                    queries = [q for q in sc.get("search_queries", []) if isinstance(q, str) and q.strip()]
                    if not queries:
                        queries = [statement]
                    subclaims.append(SubClaim(
                        id=cid,
                        statement=statement,
                        entities=entities if isinstance(entities, list) else [],
                        search_queries=queries,
                    ))
        except Exception as e:
            logger.warning(f"Sub-claim extraction fallback due to: {e}")
            state.agent_logs.append(f"[{self.name}] Sub-claim decomposition fallback activated ({type(e).__name__}).")

        if not subclaims:
            subclaims = self._decompose_compound_fallback(claim)
        else:
            self._ensure_primary_source_query(claim, subclaims)

        state.subclaims = subclaims
        state.agent_logs.append(f"[{self.name}] Decomposed into {len(subclaims)} atomic proposition(s).")

        # Execute live searches across up to 3 queries per sub-claim without crashing on individual failures
        all_raw_results: List[Dict[str, Any]] = []
        for sc in subclaims:
            for query in sc.search_queries[:3]:
                state.agent_logs.append(f"[{self.name}] Executing live web search: '{query}'")
                try:
                    search_hits = self.search.search(query, max_results=self.search.max_results) or []
                except Exception as exc:
                    logger.warning(f"Search query failed cleanly for '{query}': {exc}")
                    state.agent_logs.append(f"[{self.name}] Search query error skipped cleanly: {type(exc).__name__}")
                    search_hits = []

                for hit in search_hits:
                    if not isinstance(hit, dict):
                        continue
                    url = str(hit.get("url", "") or "").strip()
                    if not url:
                        continue
                    enriched_hit = dict(hit)
                    enriched_hit.setdefault("retrieval_query", query)
                    enriched_hit["associated_subclaim_id"] = sc.id
                    if "canonical_url" not in enriched_hit:
                        enriched_hit["canonical_url"] = canonicalize_url(url)
                    if "credibility_score" not in enriched_hit:
                        cred = assess_source_credibility(
                            url,
                            title=str(enriched_hit.get("title", "")),
                            snippet=str(enriched_hit.get("snippet", "")),
                            published_date=enriched_hit.get("published_date"),
                        )
                        enriched_hit.update(cred)
                    all_raw_results.append(enriched_hit)

        # Analyze duplicates & independent groups while preserving full retrieved list
        try:
            analyzed = analyze_sources_and_independence(all_raw_results)
            audited_items = analyzed["items"]
            audit_info = analyzed["audit"]
        except Exception as exc:
            logger.warning(f"Source deduplication/audit fallback: {exc}")
            audited_items = all_raw_results
            audit_info = {
                "total_retrieved": len(all_raw_results),
                "unique_sources": len(all_raw_results),
                "duplicate_count": 0,
                "primary_sources_count": 0,
                "secondary_sources_count": len(all_raw_results),
                "independent_groups_count": len(all_raw_results),
                "uncertain_independence_count": len(all_raw_results),
                "missing_primary_source": True,
            }

        # Prioritize unique primary/official and reputable sources before duplicates/aggregators
        unique_sorted = sorted(
            [x for x in audited_items if not x.get("is_duplicate", False)],
            key=lambda x: (int(x.get("priority_rank", 5)), -int(x.get("credibility_score", 50))),
        )
        duplicates_list = [x for x in audited_items if x.get("is_duplicate", False)]
        ordered_results = unique_sorted + duplicates_list

        state.raw_search_results = ordered_results
        state.source_audit = SourceAuditSummary(
            total_retrieved=audit_info["total_retrieved"],
            unique_sources=audit_info["unique_sources"],
            duplicate_count=audit_info["duplicate_count"],
            primary_sources_count=audit_info["primary_sources_count"],
            secondary_sources_count=audit_info["secondary_sources_count"],
            independent_groups_count=audit_info["independent_groups_count"],
            confirmed_independent_groups=audit_info.get("confirmed_independent_groups", 0),
            shared_origin_groups=audit_info.get("shared_origin_groups", 0),
            uncertain_independence_count=audit_info["uncertain_independence_count"],
            missing_primary_source=audit_info["missing_primary_source"],
        )

        state.agent_logs.append(
            f"[{self.name}] Retrieved {audit_info['total_retrieved']} source(s) "
            f"({audit_info['unique_sources']} unique, {audit_info['duplicate_count']} duplicate(s), "
            f"{audit_info['primary_sources_count']} primary, {audit_info['independent_groups_count']} independent group(s))."
        )
        if audit_info["missing_primary_source"]:
            state.agent_logs.append(
                f"[{self.name}] Limitation: No official primary source could be retrieved; relying on secondary sources."
            )
        return subclaims
