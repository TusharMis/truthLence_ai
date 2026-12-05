"""
TruthLens AI - Core Data Models
===============================
Pydantic schemas establishing the typed data contracts between the Orchestrator,
Application Services, and Specialized Agents (Research, Evidence, Verification, Report).
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime, timezone


class SubClaim(BaseModel):
    """An atomic, verifiable proposition extracted from a complex claim."""
    id: str = Field(description="Unique identifier, e.g., 'C1', 'C2'")
    statement: str = Field(description="The atomic factual proposition to verify")
    entities: List[str] = Field(default_factory=list, description="Key entities, names, locations, numbers")
    search_queries: List[str] = Field(default_factory=list, description="Targeted web search queries to verify this claim")


class EvidenceItem(BaseModel):
    """A factual citation or excerpt retrieved from live web research."""
    title: str = Field(description="Web page or article title")
    url: str = Field(description="Source URL")
    snippet: str = Field(description="Relevant text excerpt or summary from source")
    domain: str = Field(description="Originating domain name, e.g., 'reuters.com'")
    is_trusted_domain: bool = Field(default=False, description="Flagged true if from high-reputation or academic source")
    stance_tag: Literal["SUPPORTING", "OPPOSING", "NEUTRAL", "CONTEXT"] = Field(
        default="NEUTRAL",
        description="Whether this evidence supports, opposes, or is neutral/contextual toward the claim"
    )
    canonical_url: Optional[str] = Field(default=None, description="Canonicalized URL with tracking params removed")
    published_date: Optional[str] = Field(default=None, description="Publication date if available from retrieval metadata")
    retrieval_query: Optional[str] = Field(default=None, description="Search query that retrieved this source")
    search_provider: Optional[str] = Field(default=None, description="Search engine provider ('tavily' or 'ddgs')")
    credibility_score: int = Field(default=48, ge=0, le=100, description="Heuristic source credibility score (0-100)")
    credibility_category: str = Field(default="Unclassified Web Source", description="Configurable credibility category")
    credibility_reason: str = Field(default="", description="Transparent reason explaining source credibility score")
    publisher_identity: Optional[str] = Field(default=None, description="Identified publisher platform or wire/institutional identity (separate from evidence tier)")
    source_tier: Literal["PRIMARY", "SECONDARY", "UNKNOWN"] = Field(
        default="UNKNOWN",
        description="Whether source is primary official/original documentation or secondary reporting"
    )
    relevance_score: float = Field(default=0.45, ge=0.0, le=1.0, description="Claim-specific relevance score (separate from credibility)")
    relevance_explanation: str = Field(default="", description="Explanation of how directly the source addresses the claim")
    evidence_directness: Literal["DIRECT", "INDIRECT", "CONTEXT", "IRRELEVANT", "UNKNOWN"] = Field(
        default="UNKNOWN",
        description="Whether evidence directly establishes/refutes, indirectly supports, gives context, or is irrelevant"
    )
    is_duplicate: bool = Field(default=False, description="True if exact URL duplicate or near-duplicate content")
    duplicate_of: Optional[str] = Field(default=None, description="Original URL this item duplicates, if applicable")
    duplicate_reason: Optional[str] = Field(default=None, description="Reason flagged as duplicate/near-duplicate")
    independence_group_id: Optional[str] = Field(default=None, description="Identifier grouping sources with shared reporting origin")
    independence_status: Literal["INDEPENDENT", "SHARED_ORIGIN", "DUPLICATE", "UNCERTAIN"] = Field(
        default="UNCERTAIN",
        description="Whether this source represents independent confirmation, shared origin, duplicate, or uncertain"
    )
    grouping_reason: str = Field(default="", description="Explanation of why this source received its independence group")
    publisher_context: Optional[str] = Field(default=None, description="Publisher-level context when multiple distinct articles share a domain")
    shared_origin_hint: Optional[str] = Field(default=None, description="Detected wire/agency or shared reporting origin")


class SourceAuditSummary(BaseModel):
    """Aggregated source quality, deduplication, and independence metrics."""
    total_retrieved: int = 0
    unique_sources: int = 0
    duplicate_count: int = 0
    primary_sources_count: int = 0
    secondary_sources_count: int = 0
    unclassified_sources_count: int = 0
    primary_verifying_count: int = 0
    independent_groups_count: int = 0
    confirmed_independent_groups: int = 0
    confirmed_supporting_groups: int = 0
    confirmed_opposing_groups: int = 0
    shared_origin_groups: int = 0
    uncertain_independence_count: int = 0
    uncertain_supporting_groups: int = 0
    uncertain_opposing_groups: int = 0
    supporting_count: int = 0
    opposing_count: int = 0
    neutral_count: int = 0
    missing_primary_source: bool = True
    opposing_evidence_note: str = ""


class SubClaimVerification(BaseModel):
    """The factual assessment of an individual sub-claim against gathered evidence."""
    subclaim_id: str
    subclaim_statement: str
    stance: Literal["SUPPORTS", "REFUTES", "INCONCLUSIVE", "MIXED"] = Field(
        description="Relationship of evidence to the statement"
    )
    confidence_score: float = Field(ge=0.0, le=1.0, description="Confidence level between 0.0 and 1.0")
    reasoning: str = Field(description="Step-by-step reasoning explaining the determination")
    supporting_urls: List[str] = Field(default_factory=list, description="URLs directly corroborating or refuting")


class ConfidenceAssessment(BaseModel):
    """
    Transparent breakdown of confidence factors replacing arbitrary percentages.
    Evaluates source reliability, relevance, agreement, and evidence quantity.
    """
    qualitative_level: Literal["HIGH", "MODERATE", "MEDIUM", "LOW", "INCONCLUSIVE"] = Field(
        default="MODERATE",
        description="Qualitative assessment level"
    )
    sufficiency_status: Literal["SUFFICIENT", "PARTIAL", "LIMITED", "INSUFFICIENT"] = Field(
        default="LIMITED",
        description="Whether retrieved independent evidence is sufficient for high confidence"
    )
    confidence_label_note: str = Field(
        default="Heuristic evidence-based confidence estimate — not a statistically calibrated probability.",
        description="Explicit disclosure that score is heuristic, not a calibrated probability"
    )
    raw_heuristic_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Un-capped mathematical 4-factor heuristic score prior to sufficiency qualification"
    )
    calculated_score: Optional[float] = Field(
        default=0.75,
        ge=0.0,
        le=1.0,
        description="Heuristic score (0.0 to 1.0) derived deterministically from multi-factor analysis"
    )
    qualified_confidence_label: str = Field(
        default="",
        description="Evidence-qualified confidence policy label combining heuristic score and sufficiency"
    )
    source_reliability_score: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Authority and reputation factor of originating domains (0.0 to 1.0)"
    )
    source_relevance_score: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="Directness with which evidence addresses the core claim (0.0 to 1.0)"
    )
    consensus_agreement_score: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Degree of agreement vs conflict across retrieved sources (0.0 to 1.0)"
    )
    evidence_quantity_score: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Sufficiency and diversity factor of independent evidence items (0.0 to 1.0)"
    )
    score_explanation: str = Field(
        default="",
        description="Transparent justification of how the score/rating was calculated"
    )
    limitations: str = Field(
        default="",
        description="Explicit limitations in available evidence or methodology"
    )


class MLPredictionSignal(BaseModel):
    """
    Supplementary ML baseline signal from the LIAR-trained LinearSVC classifier.
    Advisory only: never used as the final truth verdict or confidence override.
    """
    available: bool = Field(
        default=False,
        description="Whether the ML model successfully loaded and produced a prediction"
    )
    predicted_label: Optional[str] = Field(
        default=None,
        description="Predicted LIAR class label (pants-fire, false, barely-true, half-true, mostly-true, true)"
    )
    subject_used: str = Field(
        default="Other",
        description="Normalized subject category passed to the encoder (or 'Other' fallback)"
    )
    speaker_used: str = Field(
        default="Other",
        description="Normalized speaker category passed to the encoder (or 'Other' fallback)"
    )
    model_name: str = Field(default="LinearSVC", description="ML classifier algorithm")
    dataset: str = Field(default="LIAR", description="Training dataset name")
    test_accuracy: float = Field(
        default=0.2644,
        ge=0.0,
        le=1.0,
        description="Reported 6-class benchmark test accuracy on LIAR"
    )
    disclaimer: str = Field(
        default=(
            "Experimental supplementary signal from a LinearSVC baseline trained on the LIAR "
            "political dataset (26.44% 6-class test accuracy). Not used as the final verdict."
        ),
        description="Transparency caveat explaining the signal's limited scope"
    )
    error: Optional[str] = Field(
        default=None,
        description="Graceful error message if model loading or inference failed"
    )


class FactCheckReport(BaseModel):
    """The final comprehensive fact-checking report produced by ReportAgent."""
    claim: str = Field(description="Original user claim investigated")
    verdict: str = Field(description="Overall verdict classification, e.g., 'MIXED / HALF TRUE'")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Overall confidence score (0.0 to 1.0)")
    confidence_assessment: Optional[ConfidenceAssessment] = Field(
        default=None,
        description="Transparent multi-factor confidence breakdown"
    )
    ml_signal: Optional[MLPredictionSignal] = Field(
        default=None,
        description="Supplementary experimental ML signal (never used as final verdict)"
    )
    executive_summary: str = Field(description="Concise 2-3 paragraph overview of findings")
    subclaims: List[SubClaim] = Field(default_factory=list, description="Decomposed claims")
    verifications: List[SubClaimVerification] = Field(default_factory=list, description="Per-subclaim analyses")
    evidence_sources: List[EvidenceItem] = Field(default_factory=list, description="All gathered evidence items")
    supporting_evidence: List[EvidenceItem] = Field(default_factory=list, description="Evidence confirming aspects of the claim")
    opposing_evidence: List[EvidenceItem] = Field(default_factory=list, description="Evidence refuting or contradicting aspects")
    context_evidence: List[EvidenceItem] = Field(default_factory=list, description="Background, neutral, and contextual citations")
    neutral_evidence: List[EvidenceItem] = Field(default_factory=list, description="Neutral / indirect evidence citations")
    source_audit: Optional[SourceAuditSummary] = Field(
        default=None,
        description="Aggregated deduplication, primary-source, and independence metrics"
    )
    source_reliability_analysis: Optional[str] = Field(default=None, description="Analysis of source credibility and authority")
    historical_nuance_analysis: Optional[str] = Field(default=None, description="Distinction between established facts, interpretations, and folklore")
    potential_biases: Optional[str] = Field(default=None, description="Identified cognitive, political, or reporting bias")
    limitations: Optional[str] = Field(default=None, description="Identified research constraints, data gaps, or caveats")
    references: List[str] = Field(default_factory=list, description="List of source references with URLs")
    origin_type: str = Field(default="TEXT", description="Input type: 'TEXT', 'IMAGE', or 'URL'")
    origin_detail: Optional[str] = Field(default=None, description="Filename of image or URL investigated")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp of analysis")


class FactCheckState(BaseModel):
    """
    Shared working state passed through the sequential agent pipeline:
    User Input -> Research -> Evidence -> Verification -> Report
    """
    raw_claim: str
    context_notes: Optional[str] = None
    origin_type: str = "TEXT"
    origin_detail: Optional[str] = None
    subclaims: List[SubClaim] = Field(default_factory=list)
    raw_search_results: List[dict] = Field(default_factory=list)
    source_audit: Optional[SourceAuditSummary] = None
    evidence: List[EvidenceItem] = Field(default_factory=list)
    verifications: List[SubClaimVerification] = Field(default_factory=list)
    ml_signal: Optional[MLPredictionSignal] = None
    final_report: Optional[FactCheckReport] = None
    agent_logs: List[str] = Field(default_factory=list)
    current_step: str = "INITIALIZED"
