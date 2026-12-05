"""
TruthLens AI - Source Quality, Deduplication, Independence & Confidence Engine
==============================================================================
Provides deterministic, explainable algorithms for:
1. URL canonicalization and tracking parameter removal.
2. Configurable publisher credibility categories separated from claim-specific
   primary/secondary evidence tiering.
3. Exact URL, near-duplicate headline/excerpt, and explicit syndication/wire
   shared-origin detection (never grouping merely on shared topic/institution mentions).
4. Independent evidence grouping (retaining distinct same-domain articles as distinct
   groups while noting publisher-level context) and transparent audit summaries.
5. Deterministic heuristic confidence scoring separating confirmed independent,
   shared-origin, duplicate, and uncertain sources (explicitly NOT a statistically
   calibrated probability).
"""

from __future__ import annotations

import difflib
import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


# Tracking and session query parameters stripped during URL canonicalization
TRACKING_QUERY_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id",
    "fbclid", "gclid", "dclid", "msclkid", "yclid", "twclid", "igshid", "si",
    "mc_cid", "mc_eid", "ref", "ref_src", "ref_url", "source", "spm",
    "_hsenc", "_hsmi", "mkt_tok", "vero_id", "oly_anon_id", "oly_enc_id",
    "guccounter", "guce_referrer", "guce_referrer_sig", "outputType", "amp",
}

HEURISTIC_CONFIDENCE_LABEL = (
    "Heuristic evidence-based confidence estimate — not a statistically calibrated probability."
)

CONFIDENCE_LEVEL_POLICY = (
    "Confidence-Level Policy: The numeric heuristic factor score (0.35 Reliability + 0.25 Relevance + "
    "0.25 Agreement + 0.15 Quantity) is computed mathematically separate from evidence sufficiency. "
    "Unqualified HIGH confidence requires BOTH heuristic score >= 75% AND SUFFICIENT evidence "
    "(>= 2 confirmed directional independent groups, >= 3 confirmed groups total, zero uncertain directional "
    "reliance, zero conflicting groups, and >= 1 claim-verifying official primary source). "
    "When sufficiency is PARTIAL (e.g. secondary-only corroboration with >= 75% raw score), the numeric score "
    "is preserved while the evidence-qualified confidence level is capped at MODERATE; INSUFFICIENT or LIMITED "
    "evidence cannot yield an unqualified HIGH rating."
)

# Weighting constants (documented in final audit)
UNCERTAIN_GROUP_WEIGHT = 0.35
MAX_UNCERTAIN_EFFECTIVE_GROUPS = 1.0


@dataclass(frozen=True)
class CredibilityCategoryConfig:
    name: str
    min_score: int
    max_score: int
    default_score: int
    priority_rank: int  # 1 = highest discovery priority


# Configurable publisher/source credibility taxonomy
SOURCE_CREDIBILITY_CATEGORIES: Dict[str, CredibilityCategoryConfig] = {
    "official_primary": CredibilityCategoryConfig(
        name="Official Primary Source",
        min_score=95,
        max_score=100,
        default_score=96,
        priority_rank=1,
    ),
    "official_institutional": CredibilityCategoryConfig(
        name="Official / Institutional Source",
        min_score=80,
        max_score=94,
        default_score=88,
        priority_rank=1,
    ),
    "gov_hosted_platform": CredibilityCategoryConfig(
        name="Official Government-Hosted Platform",
        min_score=72,
        max_score=88,
        default_score=78,
        priority_rank=2,
    ),
    "reputable_news": CredibilityCategoryConfig(
        name="Established General News Publication",
        min_score=70,
        max_score=85,
        default_score=78,
        priority_rank=2,
    ),
    "specialist": CredibilityCategoryConfig(
        name="Reputable Specialist / Independent Publication",
        min_score=75,
        max_score=90,
        default_score=83,
        priority_rank=3,
    ),
    "educational_reference": CredibilityCategoryConfig(
        name="Educational / Reference Website",
        min_score=50,
        max_score=70,
        default_score=62,
        priority_rank=4,
    ),
    "aggregator": CredibilityCategoryConfig(
        name="Aggregator / Republication Website",
        min_score=35,
        max_score=60,
        default_score=45,
        priority_rank=5,
    ),
    "user_generated": CredibilityCategoryConfig(
        name="User-Generated / Social / Forum Content",
        min_score=10,
        max_score=40,
        default_score=25,
        priority_rank=5,
    ),
    "unclassified": CredibilityCategoryConfig(
        name="Unclassified Web Source",
        min_score=35,
        max_score=60,
        default_score=48,
        priority_rank=5,
    ),
}

# Domain registries by publisher type
OFFICIAL_INSTITUTIONAL_DOMAINS = {
    "nasa.gov", "isro.gov.in", "esa.int", "who.int", "cdc.gov", "nih.gov",
    "ncbi.nlm.nih.gov", "pubmed.ncbi.nlm.nih.gov", "un.org", "worldbank.org",
    "imf.org", "ec.europa.eu", "europa.eu", "pib.gov.in", "supremecourt.gov",
    "congress.gov", "whitehouse.gov", "parliament.uk", "gov.uk", "noaa.gov",
    "fda.gov", "epa.gov", "usgs.gov", "nsf.gov", "energy.gov",
}

GOV_HOSTED_PLATFORMS = {
    "mygov.in", "blog.mygov.in",
}

ACADEMIC_JOURNAL_DOMAINS = {
    "doi.org", "arxiv.org", "nature.com", "science.org", "thelancet.com",
    "nejm.org", "bmj.com", "jamanetwork.com", "sciencedirect.com",
    "springer.com", "wiley.com", "ieee.org", "acm.org", "pnas.org", "plos.org",
}

GOVERNMENT_SUFFIXES = (
    ".gov", ".gov.in", ".gov.uk", ".gov.au", ".gov.ca", ".nic.in", ".mil", ".int",
)

REPUTABLE_NEWS_DOMAINS = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "nytimes.com",
    "wsj.com", "theguardian.com", "economist.com", "pbs.org", "npr.org",
    "bloomberg.com", "ft.com", "thehindu.com", "indianexpress.com",
    "washingtonpost.com", "aljazeera.com", "dw.com", "france24.com",
    "cbc.ca", "abc.net.au",
    # Newly added established news outlets
    "cnbctv18.com", "timesofindia.indiatimes.com", "indiatimes.com",
    "thefederal.com", "thenewsminute.com",
}

SPECIALIST_DOMAINS = {
    "scientificamerican.com", "nationalgeographic.com", "smithsonianmag.com",
    "snopes.com", "politifact.com", "factcheck.org", "fullfact.org",
    "altnews.in", "boomlive.in", "space.com", "spaceflightnow.com",
    "nasaspaceflight.com", "phys.org", "newscientist.com", "arstechnica.com",
    "quantamagazine.org", "statnews.com", "medscape.com", "aao.org",
    "iwm.org.uk",
    # Newly added specialist aerospace / Earth observation directory
    "eoportal.org",
}

EDUCATIONAL_REFERENCE_DOMAINS = {
    "britannica.com", "wikipedia.org", "en.wikipedia.org", "mayoclinic.org",
    "clevelandclinic.org", "hopkinsmedicine.org", "webmd.com", "healthline.com",
    "history.com", "khanacademy.org", "stanford.edu", "mit.edu", "harvard.edu",
    "ox.ac.uk", "cam.ac.uk",
    # Newly added educational / test-prep reference sites
    "vedantu.com", "testbook.com",
}

AGGREGATOR_DOMAINS = {
    "msn.com", "yahoo.com", "news.yahoo.com", "news.google.com",
    "flipboard.com", "aol.com", "smartnews.com", "ground.news",
    "apple.news", "drudgereport.com", "biztoc.com", "headtopics.com",
}

USER_GENERATED_DOMAINS = {
    "reddit.com", "old.reddit.com", "x.com", "twitter.com", "facebook.com",
    "m.facebook.com", "instagram.com", "tiktok.com", "youtube.com",
    "youtu.be", "quora.com", "medium.com", "substack.com", "blogspot.com",
    "wordpress.com", "threads.net", "t.me", "discord.com", "linkedin.com",
}

# Explicit news wire & syndication attributions ONLY (never topic/institution mentions)
WIRE_SYNDICATION_MARKERS: Dict[str, Tuple[str, ...]] = {
    "wire:Reuters": (
        "via reuters", "(reuters)", "reuters reported", "reuters/", "reuters staff",
        "reporting by reuters", "courtesy reuters", "syndicated from reuters",
    ),
    "wire:Associated Press": (
        "via ap", "(ap)", "ap news", "associated press reported",
        "the associated press contributed", "ap/", "syndicated from ap",
    ),
    "wire:AFP": (
        "via afp", "(afp)", "agence france-presse", "afp reported", "afp/",
    ),
    "wire:PTI": (
        "press trust of india", "(pti)", "pti reported", "via pti",
        "according to pti", "pti/", "with pti inputs",
    ),
    "wire:ANI": (
        "asian news international", "(ani)", "ani reported", "via ani",
        "according to ani", "ani/", "with ani inputs",
    ),
}

WIRE_PUBLISHER_NAMES: Dict[str, str] = {
    "reuters.com": "Reuters",
    "apnews.com": "Associated Press",
    "afp.com": "AFP",
    "ptinews.com": "PTI",
    "aninews.in": "ANI",
}

REPUBLICATION_CUES = (
    "republished from", "originally appeared", "syndicated from",
    "wire report", "with inputs from", "via reuters", "via ap",
    "according to pti", "according to ani", "press trust of india",
    "asian news international", "courtesy reuters", "courtesy ap",
)

PRIMARY_DOCUMENT_PATH_CUES = (
    "/press-release", "/pressrelease", "/mission", "/missions", "/document",
    "/report", "/publication", "/doi/", "/pdf", "/abs/",
    "/study", "/dataset", "/official", "/paper", "/telemetry", "/gazette",
)

PRIMARY_TEXT_CUES = (
    "official mission", "official release", "official statement", "press release",
    "telemetry", "peer-reviewed", "clinical trial", "empirical dataset",
    "research paper", "we measured", "experimental results", "statistical bulletin",
    "official notification", "gazette notification", "official record", "official order",
)

SECONDARY_PAGE_CUES = (
    "/news", "/blog", "/faq", "/faqs", "/about", "/opinion", "/editorial",
    "/commentary", "/perspective", "/digest", "/roundup", "/summary",
    "/magazine", "/explain", "/overview",
)


def extract_clean_domain(url: str) -> str:
    """Extracts normalized lowercase domain without leading 'www.'."""
    try:
        netloc = urlparse((url or "").strip()).netloc.lower()
        if ":" in netloc:
            netloc = netloc.split(":", 1)[0]
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc or "unknown"
    except Exception:
        return "unknown"


def _domain_matches(domain: str, domain_set: set[str]) -> bool:
    if not domain or domain == "unknown":
        return False
    return any(domain == d or domain.endswith("." + d) for d in domain_set)


def canonicalize_url(url: str) -> str:
    """
    Canonicalizes a URL for deduplication:
    - Lowercases scheme and host, strips 'www.', 'amp.', and default ports
    - Removes tracking/session query parameters and sorts remaining params
    - Strips fragment and normalizes trailing slashes
    Preserves the original URL separately for display.
    """
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if not parsed.scheme or not parsed.netloc:
            return raw.lower()

        scheme = parsed.scheme.lower()
        host = parsed.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        if host.endswith(":80") and scheme == "http":
            host = host[:-3]
        elif host.endswith(":443") and scheme == "https":
            host = host[:-4]
        if host.startswith("amp."):
            host = host[4:]

        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        if path.endswith("/amp"):
            path = path[:-4] or "/"
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")

        kept_params = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in TRACKING_QUERY_PARAMS and not k.lower().startswith("utm_")
        ]
        kept_params.sort(key=lambda item: (item[0].lower(), item[1]))
        query = urlencode(kept_params, doseq=True)

        return urlunparse((scheme, host, path, "", query, ""))
    except Exception:
        return raw.lower()


def _is_primary_evidence_document(
    url_lower: str,
    text_lower: str,
    is_republished: bool,
    domain: str = "",
) -> bool:
    """
    Determines whether an official/academic page appears to be primary documentation
    or empirical research rather than an editorial blog, FAQ, news item, or summary.
    """
    if is_republished:
        return False
    # Editorial/blog subdomains (e.g. blog.mygov.in) require verifiable official record cues
    is_blog_host = domain.startswith("blog.") or ".blog." in domain
    if is_blog_host or any(cue in url_lower for cue in SECONDARY_PAGE_CUES):
        strict_record_cues = (
            "official notification", "gazette", "official record", "official order",
            "official telemetry", "mission data", ".pdf",
        )
        return any(c in text_lower or c in url_lower for c in strict_record_cues)
    has_primary_path = any(cue in url_lower for cue in PRIMARY_DOCUMENT_PATH_CUES)
    has_primary_text = any(cue in text_lower for cue in PRIMARY_TEXT_CUES) or bool(
        re.search(
            r"\bofficial\s+(?:[a-z0-9\-]+\s+){0,2}(?:release|statement|telemetry|bulletin|record|data)\b",
            text_lower,
        )
    )
    return has_primary_path or has_primary_text


def _identify_publisher(domain: str) -> str:
    """Returns a human-readable publisher identity independent of evidence tier."""
    if _domain_matches(domain, GOV_HOSTED_PLATFORMS):
        if domain.startswith("blog."):
            return "MyGov Blog (Official Government-Hosted Editorial Platform)"
        return "MyGov (Official Government-Hosted Platform)"
    for wire_dom, name in WIRE_PUBLISHER_NAMES.items():
        if domain == wire_dom or domain.endswith("." + wire_dom):
            return f"{name} (Wire / News Publisher)"
    if _domain_matches(domain, OFFICIAL_INSTITUTIONAL_DOMAINS) or any(
        domain.endswith(sfx) for sfx in GOVERNMENT_SUFFIXES
    ):
        return f"Official Institutional / Government Publisher ({domain})"
    if _domain_matches(domain, ACADEMIC_JOURNAL_DOMAINS):
        return f"Academic / Peer-Reviewed Venue ({domain})"
    if _domain_matches(domain, SPECIALIST_DOMAINS):
        return f"Specialist Publication ({domain})"
    if _domain_matches(domain, REPUTABLE_NEWS_DOMAINS):
        return f"Established News Publisher ({domain})"
    if _domain_matches(domain, EDUCATIONAL_REFERENCE_DOMAINS) or domain.endswith((".edu", ".ac.uk", ".ac.in")):
        return f"Educational / Reference Publisher ({domain})"
    if _domain_matches(domain, AGGREGATOR_DOMAINS):
        return f"Content Aggregator ({domain})"
    if _domain_matches(domain, USER_GENERATED_DOMAINS):
        return f"User-Generated Platform ({domain})"
    return f"Unclassified Publisher ({domain})"


def assess_source_credibility(
    url: str,
    title: str = "",
    snippet: str = "",
    published_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministically evaluates publisher identity and credibility (category & 0-100 score)
    separately from claim-specific document evidence tier (PRIMARY / SECONDARY / UNKNOWN).

    - Unknown domains are treated as 'Unclassified Web Source' (unknown != unreliable).
    - Government and academic domains are NOT automatically labeled PRIMARY unless
      document/text cues indicate verifiable primary documentation rather than blogs/news/FAQs.
    """
    domain = extract_clean_domain(url)
    url_lower = (url or "").lower()
    text_lower = f"{title or ''} {snippet or ''}".lower()
    is_republished = any(cue in text_lower for cue in REPUBLICATION_CUES)
    publisher_identity = _identify_publisher(domain)

    is_gov_hosted_platform = _domain_matches(domain, GOV_HOSTED_PLATFORMS)
    is_gov_or_inst = _domain_matches(domain, OFFICIAL_INSTITUTIONAL_DOMAINS) or any(
        domain.endswith(sfx) for sfx in GOVERNMENT_SUFFIXES
    )
    is_academic_journal = _domain_matches(domain, ACADEMIC_JOURNAL_DOMAINS)

    # 1. Classify publisher credibility independently of primary/secondary evidence tier
    if is_gov_hosted_platform:
        is_primary_doc = _is_primary_evidence_document(url_lower, text_lower, is_republished, domain=domain)
        if is_primary_doc:
            cat_key = "official_primary"
            source_tier = "PRIMARY"
            base_reason = (
                f"Domain '{domain}' is an official government-hosted platform containing "
                "verifiable official record/document indicators"
            )
        else:
            cat_key = "gov_hosted_platform"
            source_tier = "SECONDARY"
            base_reason = (
                f"Domain '{domain}' is an official government-hosted editorial/blog platform; "
                "classified as secondary commentary unless a verifiable official record is attached"
            )
    elif is_gov_or_inst:
        is_primary_doc = _is_primary_evidence_document(url_lower, text_lower, is_republished, domain=domain)
        if is_primary_doc:
            cat_key = "official_primary"
            source_tier = "PRIMARY"
            base_reason = (
                f"Domain '{domain}' is an official institutional/government publisher and "
                "URL/text indicates direct primary documentation"
            )
        else:
            cat_key = "official_institutional"
            source_tier = "SECONDARY"
            base_reason = (
                f"Domain '{domain}' is an official/government publisher, but page appears to be "
                "a secondary overview, blog, news item, or lacks primary-document indicators"
            )
    elif is_academic_journal:
        is_primary_doc = _is_primary_evidence_document(url_lower, text_lower, is_republished, domain=domain) or (
            "/articles/" in url_lower and not any(c in url_lower for c in ("/news", "/opinion", "/editorial"))
        )
        cat_key = "official_primary" if is_primary_doc else "specialist"
        source_tier = "PRIMARY" if is_primary_doc else "SECONDARY"
        base_reason = (
            f"Domain '{domain}' is a peer-reviewed/academic venue with primary research indicators"
            if is_primary_doc
            else f"Domain '{domain}' is a peer-reviewed/academic venue, treated as secondary commentary/news without primary study cues"
        )
    elif _domain_matches(domain, USER_GENERATED_DOMAINS):
        cat_key = "user_generated"
        source_tier = "SECONDARY"
        base_reason = f"Domain '{domain}' is a user-generated, social media, or forum platform"
    elif _domain_matches(domain, AGGREGATOR_DOMAINS):
        cat_key = "aggregator"
        source_tier = "SECONDARY"
        base_reason = f"Domain '{domain}' is a news aggregator or content republication portal"
    elif _domain_matches(domain, SPECIALIST_DOMAINS):
        cat_key = "specialist"
        source_tier = "SECONDARY"
        base_reason = f"Domain '{domain}' is a reputable specialist, science, or fact-checking publication"
    elif _domain_matches(domain, REPUTABLE_NEWS_DOMAINS):
        cat_key = "reputable_news"
        source_tier = "SECONDARY"
        base_reason = f"Domain '{domain}' is an established general news publication"
    elif (
        _domain_matches(domain, EDUCATIONAL_REFERENCE_DOMAINS)
        or domain.endswith(".edu")
        or domain.endswith(".ac.uk")
        or domain.endswith(".ac.in")
    ):
        cat_key = "educational_reference"
        source_tier = "SECONDARY"
        base_reason = f"Domain '{domain}' is an educational or reference website"
    else:
        cat_key = "unclassified"
        source_tier = "UNKNOWN"
        base_reason = (
            f"Domain '{domain}' is not in verified registries; treated as unclassified "
            "(unknown publisher does not mean unreliable)"
        )

    cfg = SOURCE_CREDIBILITY_CATEGORIES[cat_key]
    score = cfg.default_score
    reasons = [base_reason]

    if is_republished:
        score -= 4
        source_tier = "SECONDARY"
        reasons.append("explicitly republishes or attributes wire/external reporting")
    elif source_tier == "PRIMARY":
        score += 2
        reasons.append("primary-document indicators present")

    if published_date:
        score += 1
        reasons.append(f"publication date available ({published_date})")
    else:
        reasons.append("publication date unavailable")

    score = max(cfg.min_score, min(cfg.max_score, score))

    return {
        "domain": domain,
        "publisher_identity": publisher_identity,
        "credibility_score": int(score),
        "credibility_category": cfg.name,
        "credibility_reason": "; ".join(reasons) + ".",
        "source_tier": source_tier,
        "priority_rank": cfg.priority_rank,
    }


def _normalize_text_for_similarity(text: str) -> str:
    """Normalizes title/snippet text for near-duplicate comparison."""
    cleaned = (text or "").lower()
    cleaned = re.sub(r"\s+[\-\|–—]\s+[^\-|–—]{2,40}$", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _text_similarity(a: str, b: str) -> float:
    """Computes hybrid token-Jaccard + sequence similarity on normalized text."""
    na = _normalize_text_for_similarity(a)
    nb = _normalize_text_for_similarity(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    tokens_a = set(na.split())
    tokens_b = set(nb.split())
    if not tokens_a or not tokens_b:
        return 0.0

    jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
    seq_ratio = difflib.SequenceMatcher(None, na[:300], nb[:300]).ratio()
    return max(jaccard, seq_ratio * 0.95)


def _detect_explicit_shared_origin(
    title: str,
    snippet: str,
    domain: str,
    syndicated_source: Optional[str] = None,
) -> Optional[str]:
    """
    Detects ONLY explicit wire-service syndication attribution, republication cues,
    or explicit metadata origin.

    IMPORTANT:
    - Does NOT classify an article as syndicated merely because it is published on
      reuters.com, apnews.com, afp.com, ptinews.com, or aninews.in.
    - Separately authored articles from the same wire publisher remain independent
      unless explicit syndication or strong content overlap links them.
    """
    if syndicated_source and str(syndicated_source).strip():
        return f"metadata:{str(syndicated_source).strip()}"

    combined = f"{title or ''} {snippet or ''}".lower()
    is_wire_own_domain = any(
        domain == wd or domain.endswith("." + wd) for wd in WIRE_PUBLISHER_NAMES
    )

    for origin_key, markers in WIRE_SYNDICATION_MARKERS.items():
        if any(m in combined for m in markers):
            # If published directly on the wire publisher's own domain (e.g. reuters.com
            # saying "Reuters staff"), that is publisher identity, not external syndication
            wire_label = origin_key.split(":", 1)[1].lower()
            if is_wire_own_domain and wire_label in WIRE_PUBLISHER_NAMES.get(domain, "").lower():
                continue
            return origin_key

    if any(cue in combined for cue in REPUBLICATION_CUES):
        return f"syndicated:{domain}"
    return None


def _clamp_unit_float(value: Any, default: float = 0.45) -> float:
    """Safely validates and clamps a float to [0.0, 1.0]."""
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return round(max(0.0, min(1.0, num)), 2)


_ANNOUNCEMENT_OR_PREP_CUES = (
    "preparing to", "is preparing", "preparing for", "gearing up", "readying for",
    "ahead of launch", "prior to launch", "countdown",
    "plans to launch", "announced launch", "announces launch", "announcing launch",
    "announced the launch", "announced its launch", "announcement of",
    "launch announcement", "launch date announcement", "announced launch date",
    "announces launch date", "isro announced", "has announced",
)

_SCHEDULED_EVENT_CUES = (
    "scheduled to", "scheduled for", "planned for",
    "slated for", "slated to", "expected to", "set to launch", "set for launch",
    "will launch", "to be launched", "proposed launch", "tentative launch",
    "target launch", "upcoming launch", "aims to launch", "targeted for",
)

_ATTEMPTED_EVENT_CUES = (
    "attempted", "aborted", "scrubbed", "postponed", "delayed", "called off",
)

_COMPLETED_LAUNCH_CUES = (
    "launched on", "was launched", "were launched", "lifted off", "liftoff", "lift-off",
    "blasted off", "successfully launched", "launch occurred", "completed launch",
    "launch took place", "entered orbit", "injected into orbit", "took off",
    "successfully placed", "launched from", "launched aboard", "launched by",
    "launched into", "launched in ", "launched at ",
)

_LANDING_CUES = (
    "landed", "landing", "soft-landed", "soft landing", "touchdown", "touched down",
)

_NON_EVENT_INSTITUTIONAL_CUES = (
    "collaboration", "collaborative", "partnership", "memorandum of understanding",
    "mou", "signed an agreement", "bilateral agreement", "joint workshop",
    "symposium", "outreach program", "exhibition", "agreement on data sharing",
    "scientific cooperation", "mission collaboration",
)

_LEADERSHIP_OR_TIMELINE_CONTEXT_CUES = (
    "chairman", "director", "chief", "project director", "mission director",
    "scientist", "team", "led by", "headed by", "department of space",
    "space programme", "space program", "timeline", "originally targeted",
    "earlier target", "initial target", "revised", "development history",
)

_COMPLETED_CLAIM_VERBS = (
    "launched", "landed", "passed", "enacted", "occurred", "completed",
    "achieved", "confirmed", "won", "happened", "signed", "built",
)

_FUTURE_OR_NEGATED_LAUNCH_PREFIX_RE = re.compile(
    r"\b(?:will\s+be|to\s+be|expected\s+to\s+be|scheduled\s+to\s+be|planned\s+to\s+be|"
    r"set\s+to\s+be|slated\s+to\s+be|not|never|did\s+not|failed\s+to)\s+launched\b"
)

_RETROSPECTIVE_LAUNCH_OBJECT_RE = re.compile(
    r"\blaunched\s+(?:[a-z0-9\-]+\s+){0,5}(?:on|in|from|aboard|by|into|to|successfully)\b"
)

_ENCYCLOPEDIC_LAUNCH_RECORD_RE = re.compile(
    r"\blaunch(?:ed)?\s+date\s*[:\-–|]\s*(?:\d{1,2}\s+[a-z]+\s+(?:19|20)\d{2}|[a-z]+\s+\d{1,2},?\s+(?:19|20)\d{2})"
)


def _detect_schedule_or_announcement(text_lower: str) -> Tuple[bool, bool]:
    """Returns (is_announcement_or_prep, is_explicit_schedule) without failing on bare 'launch date'."""
    is_ann_prep = any(c in text_lower for c in _ANNOUNCEMENT_OR_PREP_CUES) or bool(
        re.search(r"\bannounc(?:ed|es|ing|ement)\b[^.]{0,45}\blaunch\b", text_lower)
    )
    is_explicit_sched = any(c in text_lower for c in _SCHEDULED_EVENT_CUES) or bool(
        re.search(
            r"\blaunch\s+date\b[^.]{0,30}\b(?:announced|scheduled|expected|tentative|proposed|will|to\s+be)\b",
            text_lower,
        )
    )
    return is_ann_prep, is_explicit_sched


def _has_retrospective_launch_confirmation(
    text_lower: str,
    claim_years_int: set[int],
    text_years_int: set[int],
) -> bool:
    """
    Detects whether at least one clause explicitly confirms launch execution occurred
    (ignoring future-passive, negated, or announcement-only phrasings).
    """
    is_ann_prep, is_explicit_sched = _detect_schedule_or_announcement(text_lower)
    clauses = re.split(r"[.!?;]+", text_lower)
    for clause in clauses:
        clause = clause.strip()
        if not clause:
            continue
        if _FUTURE_OR_NEGATED_LAUNCH_PREFIX_RE.search(clause):
            continue
        if any(neg in clause for neg in ("did not launch", "never launched", "failed to launch", "not launch")):
            continue
        clause_ann = any(c in clause for c in _ANNOUNCEMENT_OR_PREP_CUES) or any(
            c in clause for c in _SCHEDULED_EVENT_CUES
        )
        if clause_ann and not any(c in clause for c in ("launched on", "was launched", "were launched", "lifted off")):
            continue
        if any(cue in clause for cue in _COMPLETED_LAUNCH_CUES) or _RETROSPECTIVE_LAUNCH_OBJECT_RE.search(clause):
            return True

    # Encyclopedic mission record (e.g. Wikipedia infobox 'Launch date: 14 July 2023')
    # only counts when no announcement/schedule framing exists and year matches if constrained.
    if not (is_ann_prep or is_explicit_sched):
        year_ok = (not claim_years_int) or bool(claim_years_int & text_years_int)
        if year_ok and (
            _ENCYCLOPEDIC_LAUNCH_RECORD_RE.search(text_lower)
            or "lists the launch date as" in text_lower
        ):
            return True
    return False


def calibrate_claim_evidence_relevance(
    claim: str,
    title: str,
    snippet: str,
    stance_tag: str,
    directness: str,
    llm_relevance_score: Any,
    relevance_explanation: str = "",
    published_date: Optional[str] = None,
    subclaims: Optional[Sequence[Any]] = None,
) -> Dict[str, Any]:
    """
    Applies deterministic claim-evidence event-state and temporal relevance guards:
    - Distinguishes scheduled/preparing/announced/attempted events from completed ones
      (reclassifying announcement/preparation-only items to NEUTRAL/CONTEXT, never SUPPORTING).
    - Keeps explicit retrospective launch statements DIRECT even when landing is also mentioned.
    - Reclassifies institutional collaboration/outreach articles lacking event verification to NEUTRAL/CONTEXT.
    - Preserves CONTEXT for earlier timeline/target (e.g. 2022 target) or institutional
      leadership articles, while keeping unrelated/future-mission articles (e.g. 2026 Chandrayaan-4) IRRELEVANT.
    - Treats landing-only reports as INDIRECT (capped <= 0.65) for launch claims.
    - Prevents blanket 100% (1.0) inflation without retrospective confirmation.
    """
    claim_lower = (claim or "").lower()
    text_lower = f"{title or ''} {snippet or ''}".lower()
    rel_score = _clamp_unit_float(llm_relevance_score, default=0.45)

    norm_stance = (stance_tag or "NEUTRAL").strip().upper()
    if norm_stance == "CONTEXT":
        norm_stance = "NEUTRAL"
    if norm_stance not in ("SUPPORTING", "OPPOSING", "NEUTRAL"):
        norm_stance = "NEUTRAL"

    norm_dir = (directness or "UNKNOWN").strip().upper()
    if norm_dir not in ("DIRECT", "INDIRECT", "CONTEXT", "IRRELEVANT", "UNKNOWN"):
        norm_dir = "UNKNOWN"

    notes: List[str] = [relevance_explanation.strip()] if relevance_explanation and relevance_explanation.strip() else []

    claim_years_int = {int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", claim_lower)}
    text_years_int = {int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text_lower)}
    pub_years_int = {int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", str(published_date or ""))}

    # Collect core mission/institutional keywords from claim and subclaims
    entity_tokens = set()
    for token in re.findall(r"[a-z0-9\-]{4,}", claim_lower):
        if token not in {"that", "this", "with", "from", "were", "launched", "actually", "indian", "government"}:
            entity_tokens.add(token)
    if subclaims:
        for sc in subclaims:
            ents = sc.get("entities", []) if isinstance(sc, dict) else getattr(sc, "entities", [])
            for ent in ents or []:
                for tok in re.findall(r"[a-z0-9\-]{3,}", str(ent).lower()):
                    entity_tokens.add(tok)

    has_entity_overlap = (not entity_tokens) or any(tok in text_lower for tok in entity_tokens)
    has_context_cue = any(cue in text_lower for cue in _LEADERSHIP_OR_TIMELINE_CONTEXT_CUES)

    is_ann_prep, is_explicit_sched = _detect_schedule_or_announcement(text_lower)
    has_scheduled = is_ann_prep or is_explicit_sched
    has_attempted = any(c in text_lower for c in _ATTEMPTED_EVENT_CUES)
    has_completed_launch = _has_retrospective_launch_confirmation(text_lower, claim_years_int, text_years_int)
    has_landing = any(c in text_lower for c in _LANDING_CUES)
    has_collab_only = any(
        re.search(rf"\b{re.escape(c)}\b", text_lower) for c in _NON_EVENT_INSTITUTIONAL_CUES
    )
    claim_asks_completed = any(v in claim_lower for v in _COMPLETED_CLAIM_VERBS)

    # 1. Temporal mismatch vs Timeline/Leadership Context vs Irrelevant
    all_ev_years = text_years_int | pub_years_int
    # A year mismatch exists only if text years contradict claim years, or (when text has no years) pub_date contradicts claim years
    has_year_mismatch = bool(claim_years_int) and (
        (bool(text_years_int) and not bool(claim_years_int & text_years_int))
        or (not text_years_int and bool(pub_years_int) and not bool(claim_years_int & pub_years_int))
    )
    max_claim_year = max(claim_years_int) if claim_years_int else None
    has_future_text_year = bool(max_claim_year) and bool(text_years_int) and all(y > max_claim_year for y in text_years_int)
    has_earlier_year = bool(max_claim_year) and bool(text_years_int) and any(y < max_claim_year for y in text_years_int)

    if norm_dir == "IRRELEVANT":
        if has_entity_overlap and (has_context_cue or has_collab_only or has_earlier_year) and not has_future_text_year:
            norm_dir = "CONTEXT"
            norm_stance = "NEUTRAL"
            rel_score = min(max(rel_score, 0.35), 0.50)
            if has_earlier_year:
                notes.append(
                    f"Provides earlier timeline/target context ({', '.join(str(y) for y in sorted(text_years_int))}), "
                    f"distinct from target {', '.join(str(y) for y in sorted(claim_years_int))} completion."
                )
            else:
                notes.append(
                    "Provides mission timeline, collaboration, or institutional leadership context relevant to claim background/attribution."
                )
        else:
            rel_score = min(rel_score, 0.20)
            norm_stance = "NEUTRAL"
    elif has_year_mismatch:
        if (has_earlier_year or has_context_cue or has_collab_only) and has_entity_overlap and not has_future_text_year:
            norm_dir = "CONTEXT"
            norm_stance = "NEUTRAL"
            rel_score = min(rel_score, 0.45)
            notes.append(
                f"Background context referencing {', '.join(str(y) for y in sorted(all_ev_years))} "
                f"(distinct from target {', '.join(str(y) for y in sorted(claim_years_int))} completion)."
            )
        else:
            norm_dir = "IRRELEVANT"
            norm_stance = "NEUTRAL"
            rel_score = min(rel_score, 0.15)
            notes.append(
                f"Temporal mismatch: source references {', '.join(str(y) for y in sorted(all_ev_years))} "
                f"without addressing target year(s) {', '.join(str(y) for y in sorted(claim_years_int))}."
            )

    # 2. Institutional collaboration / outreach background vs event verification
    if norm_dir != "IRRELEVANT" and claim_asks_completed and has_collab_only and not (has_completed_launch or has_landing):
        norm_dir = "CONTEXT"
        norm_stance = "NEUTRAL"
        rel_score = min(rel_score, 0.45)
        notes.append(
            "Discusses institutional collaboration or partnership background rather than verifying event completion."
        )

    # 3. Scheduled / preparing / announced / attempted vs completed event check
    if norm_dir != "IRRELEVANT" and claim_asks_completed and (has_scheduled or has_attempted) and not (has_completed_launch or has_landing):
        if is_ann_prep and not is_explicit_sched:
            norm_dir = "CONTEXT"
        else:
            norm_dir = "CONTEXT" if norm_dir == "CONTEXT" else "INDIRECT"
        if norm_stance == "SUPPORTING":
            norm_stance = "NEUTRAL"
        rel_score = min(rel_score, 0.45)
        notes.append(
            "Describes a preparing, scheduled, announced, or attempted plan rather than confirming completion."
        )

    # 4. Landing report vs Launch claim check (only when retrospective launch confirmation is absent)
    claim_about_launch_only = ("launch" in claim_lower) and ("land" not in claim_lower)
    if norm_dir != "IRRELEVANT" and claim_about_launch_only and has_landing and not has_completed_launch:
        norm_dir = "INDIRECT"
        rel_score = min(rel_score, 0.65)
        notes.append(
            "Landing report indirectly implies a prior launch occurred, without directly confirming the launch date."
        )

    # 5. Require retrospective completion confirmation for DIRECT supporting launch claims,
    #    and upgrade INDIRECT->DIRECT when explicit retrospective launch confirmation is present
    if norm_dir == "INDIRECT" and claim_about_launch_only and norm_stance == "SUPPORTING" and has_completed_launch:
        if not claim_years_int or bool(claim_years_int & text_years_int):
            norm_dir = "DIRECT"
            rel_score = min(0.95, max(rel_score, 0.80))
            notes.append(
                "Explicitly confirms retrospective launch execution in the target timeframe."
            )
    elif norm_dir == "DIRECT" and claim_about_launch_only and norm_stance == "SUPPORTING" and not has_completed_launch:
        if has_context_cue:
            norm_dir = "CONTEXT"
            norm_stance = "NEUTRAL"
            rel_score = min(rel_score, 0.50)
        else:
            norm_dir = "INDIRECT"
            rel_score = min(rel_score, 0.55)
            notes.append(
                "No explicit retrospective launch/liftoff confirmation in excerpt; downgraded from DIRECT."
            )

    # 6. Prevent blanket 100% (1.0) relevance & enforce category ceilings
    if norm_dir == "CONTEXT":
        rel_score = min(rel_score, 0.55)
    elif norm_dir == "INDIRECT":
        rel_score = min(rel_score, 0.65)
    elif norm_dir == "DIRECT":
        if rel_score >= 0.99:
            rel_score = 0.95
        if claim_years_int and not (claim_years_int & text_years_int):
            rel_score = min(rel_score, 0.80)

    return {
        "stance_tag": norm_stance,
        "evidence_directness": norm_dir,
        "relevance_score": round(max(0.0, min(1.0, rel_score)), 2),
        "relevance_explanation": " ".join(notes).strip(),
    }


def analyze_sources_and_independence(sources: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Runs URL canonicalization, exact URL deduplication, near-duplicate headline/excerpt
    detection, explicit syndication/content-overlap grouping, and source audit metrics.

    Key guarantees:
    - Distinct articles from the same domain are NOT collapsed into a single group.
    - Exact and near-duplicates map to the matched original item's group (never index 0).
    - Institution mentions alone do NOT trigger shared-origin grouping.
    - Missing URLs/titles/snippets/dates are handled safely.
    - Group IDs are deterministic within a run and include grouping_reason.
    """
    total_retrieved = len(sources)
    if total_retrieved == 0:
        return {
            "items": [],
            "audit": {
                "total_retrieved": 0,
                "unique_sources": 0,
                "duplicate_count": 0,
                "primary_sources_count": 0,
                "secondary_sources_count": 0,
                "unclassified_sources_count": 0,
                "primary_verifying_count": 0,
                "independent_groups_count": 0,
                "confirmed_independent_groups": 0,
                "confirmed_supporting_groups": 0,
                "confirmed_opposing_groups": 0,
                "shared_origin_groups": 0,
                "uncertain_independence_count": 0,
                "uncertain_supporting_groups": 0,
                "uncertain_opposing_groups": 0,
                "missing_primary_source": True,
            },
        }

    enriched: List[Dict[str, Any]] = []
    seen_canonical: Dict[str, int] = {}
    group_counter = 0
    origin_to_group: Dict[str, str] = {}
    domain_article_counts: Dict[str, int] = {}

    for src in sources:
        item = dict(src) if isinstance(src, dict) else {}
        url = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()
        snippet = str(item.get("snippet") or "").strip()
        pub_date = item.get("published_date") or None
        explicit_origin_meta = item.get("syndicated_from") or item.get("original_source")

        cred = assess_source_credibility(url, title=title, snippet=snippet, published_date=pub_date)
        canon = canonicalize_url(url)

        item["url"] = url
        item["title"] = title or "Untitled Source"
        item["snippet"] = snippet
        item["canonical_url"] = canon or None
        item["domain"] = item.get("domain") or cred["domain"]
        item["publisher_identity"] = item.get("publisher_identity") or cred["publisher_identity"]
        if "credibility_score" not in item or item.get("credibility_score") is None:
            item["credibility_score"] = cred["credibility_score"]
        item.setdefault("credibility_category", cred["credibility_category"])
        item.setdefault("credibility_reason", cred["credibility_reason"])
        if item.get("source_tier") not in ("PRIMARY", "SECONDARY"):
            item["source_tier"] = cred["source_tier"]
        item["priority_rank"] = cred["priority_rank"]

        is_dup = False
        matched_orig_idx: Optional[int] = None
        dup_of: Optional[str] = None
        dup_reason: Optional[str] = None
        content_shared_orig_idx: Optional[int] = None
        content_shared_reason: Optional[str] = None

        # 1. Exact canonical URL duplicate detection (only when canonical URL is non-empty)
        if canon and canon in seen_canonical:
            matched_orig_idx = seen_canonical[canon]
            is_dup = True
            dup_of = str(enriched[matched_orig_idx].get("url", ""))
            dup_reason = "Exact canonical URL match (after tracking parameter removal)"
        else:
            # 2. Near-duplicate headline / excerpt detection against non-duplicate items
            norm_title_words = len(_normalize_text_for_similarity(title).split())
            norm_snip_words = len(_normalize_text_for_similarity(snippet).split())
            for prev_idx, prev in enumerate(enriched):
                if prev.get("is_duplicate"):
                    continue
                t_sim = _text_similarity(title, str(prev.get("title", "")))
                s_sim = _text_similarity(snippet, str(prev.get("snippet", "")))

                if (norm_title_words >= 4 and t_sim >= 0.86) or (
                    norm_snip_words >= 7 and s_sim >= 0.78
                ) or (norm_title_words >= 4 and t_sim >= 0.68 and s_sim >= 0.60):
                    is_dup = True
                    matched_orig_idx = prev_idx
                    dup_of = str(prev.get("url", ""))
                    dup_reason = (
                        f"Near-duplicate headline/excerpt overlap "
                        f"(title sim={t_sim:.2f}, excerpt sim={s_sim:.2f})"
                    )
                    break
                # Strong matching content below duplicate threshold indicates shared reporting origin
                if content_shared_orig_idx is None and (
                    (norm_snip_words >= 7 and s_sim >= 0.56)
                    or (norm_title_words >= 4 and t_sim >= 0.62 and s_sim >= 0.45)
                ):
                    content_shared_orig_idx = prev_idx
                    content_shared_reason = (
                        f"Strong content overlap with '{prev.get('domain', 'prior source')}' "
                        f"(title sim={t_sim:.2f}, excerpt sim={s_sim:.2f})"
                    )

        curr_idx = len(enriched)
        if not is_dup and canon:
            seen_canonical[canon] = curr_idx

        item["is_duplicate"] = is_dup
        item["duplicate_of"] = dup_of
        item["duplicate_reason"] = dup_reason

        # 3. Source independence & explicit shared-origin grouping
        origin_hint = _detect_explicit_shared_origin(
            title, snippet, item["domain"], syndicated_source=explicit_origin_meta
        )
        item["shared_origin_hint"] = origin_hint

        if is_dup and matched_orig_idx is not None:
            orig_item = enriched[matched_orig_idx]
            item["independence_group_id"] = orig_item["independence_group_id"]
            item["independence_status"] = "DUPLICATE"
            item["grouping_reason"] = (
                f"Mapped to original item's group {orig_item['independence_group_id']}: {dup_reason}."
            )
        else:
            snip_words = len(_normalize_text_for_similarity(snippet).split())
            title_words = len(_normalize_text_for_similarity(title).split())
            missing_core_meta = (not url) or (title_words == 0 and snip_words == 0) or (snip_words < 2 and not pub_date)
            is_unverified_origin_tier = cred["credibility_category"] in (
                "Aggregator / Republication Website",
                "User-Generated / Social / Forum Content",
                "Unclassified Web Source",
            )

            # Case A: Insufficient metadata or unattributed aggregator/unclassified source -> UNCERTAIN
            if missing_core_meta or (is_unverified_origin_tier and not origin_hint and not pub_date and content_shared_orig_idx is None):
                group_counter += 1
                item["independence_group_id"] = f"G{group_counter}"
                item["independence_status"] = "UNCERTAIN"
                item["grouping_reason"] = (
                    "Independence uncertain: missing URL/date/excerpt or unattributed non-registry origin."
                )
            # Case B: Explicit wire syndication / metadata matches an existing origin group
            elif origin_hint and origin_hint in origin_to_group:
                gid = origin_to_group[origin_hint]
                item["independence_group_id"] = gid
                item["independence_status"] = "SHARED_ORIGIN"
                item["grouping_reason"] = f"Shared explicit wire/syndication attribution ({origin_hint})."
                for prev in enriched:
                    if prev.get("independence_group_id") == gid and not prev.get("is_duplicate"):
                        prev["independence_status"] = "SHARED_ORIGIN"
                        prev["grouping_reason"] = f"Shared explicit wire/syndication attribution ({origin_hint})."
            # Case C: Strong matching content across distinct URLs/domains -> SHARED_ORIGIN
            elif content_shared_orig_idx is not None:
                orig_item = enriched[content_shared_orig_idx]
                gid = orig_item["independence_group_id"]
                item["independence_group_id"] = gid
                item["independence_status"] = "SHARED_ORIGIN"
                item["grouping_reason"] = content_shared_reason or "Strong content overlap across distinct URLs."
                if not orig_item.get("is_duplicate"):
                    orig_item["independence_status"] = "SHARED_ORIGIN"
                    orig_item["grouping_reason"] = item["grouping_reason"]
            # Case D: Distinct independent reporting (including distinct articles from the same domain)
            else:
                group_counter += 1
                gid = f"G{group_counter}"
                item["independence_group_id"] = gid
                item["independence_status"] = "INDEPENDENT"
                if origin_hint:
                    origin_to_group[origin_hint] = gid
                item["grouping_reason"] = (
                    f"Assigned distinct independent group {gid} ({cred['credibility_category']})."
                )

            # Track publisher-level context without collapsing same-domain distinct articles
            dom = item["domain"]
            if dom and dom != "unknown":
                domain_article_counts[dom] = domain_article_counts.get(dom, 0) + 1

        enriched.append(item)

    # Annotate publisher-level context for domains with multiple distinct articles
    for item in enriched:
        dom = item.get("domain")
        cnt = domain_article_counts.get(dom, 0)
        if not item.get("is_duplicate") and cnt > 1:
            item["publisher_context"] = (
                f"Publisher-level note: {cnt} distinct articles from '{dom}' retained as separate groups."
            )
        else:
            item.setdefault("publisher_context", None)

    unique_items = [x for x in enriched if not x["is_duplicate"]]
    duplicate_count = total_retrieved - len(unique_items)
    primary_count = sum(1 for x in unique_items if x.get("source_tier") == "PRIMARY")
    secondary_count = sum(1 for x in unique_items if x.get("source_tier") == "SECONDARY")
    unclassified_count = sum(
        1 for x in unique_items if x.get("source_tier") not in ("PRIMARY", "SECONDARY")
    )
    uncertain_count = sum(1 for x in unique_items if x.get("independence_status") == "UNCERTAIN")

    confirmed_group_ids = {
        x.get("independence_group_id")
        for x in unique_items
        if x.get("independence_status") == "INDEPENDENT" and x.get("independence_group_id")
    }
    shared_group_ids = {
        x.get("independence_group_id")
        for x in unique_items
        if x.get("independence_status") == "SHARED_ORIGIN" and x.get("independence_group_id")
    }

    # Pre-compute confirmed/uncertain directional group counts when stances are already present
    grp_stances: Dict[str, List[str]] = {}
    grp_status: Dict[str, str] = {}
    for x in unique_items:
        gid = x.get("independence_group_id")
        if not gid:
            continue
        dir_val = str(x.get("evidence_directness", "UNKNOWN")).upper()
        st_val = str(x.get("stance_tag", "NEUTRAL")).upper()
        eff_st = "NEUTRAL" if dir_val in ("IRRELEVANT", "CONTEXT") else st_val
        grp_stances.setdefault(gid, []).append(eff_st)
        st = x.get("independence_status", "UNCERTAIN")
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

    primary_verifying = sum(
        1 for x in unique_items
        if x.get("source_tier") == "PRIMARY"
        and x.get("stance_tag") in ("SUPPORTING", "OPPOSING")
        and str(x.get("evidence_directness", "UNKNOWN")).upper() not in ("CONTEXT", "IRRELEVANT")
    )

    return {
        "items": enriched,
        "audit": {
            "total_retrieved": total_retrieved,
            "unique_sources": len(unique_items),
            "duplicate_count": duplicate_count,
            "primary_sources_count": primary_count,
            "secondary_sources_count": secondary_count,
            "unclassified_sources_count": unclassified_count,
            "primary_verifying_count": primary_verifying,
            # Canonical confirmed independent group count (NEVER includes UNCERTAIN)
            "independent_groups_count": len(confirmed_group_ids),
            "confirmed_independent_groups": len(confirmed_group_ids),
            "confirmed_supporting_groups": conf_sup_grps,
            "confirmed_opposing_groups": conf_opp_grps,
            "shared_origin_groups": len(shared_group_ids),
            "uncertain_independence_count": uncertain_count,
            "uncertain_supporting_groups": unc_sup_grps,
            "uncertain_opposing_groups": unc_opp_grps,
            "missing_primary_source": primary_count == 0,
        },
    }


def compute_deterministic_confidence(
    evidence_items: Sequence[Any],
    audit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Computes a transparent, deterministic heuristic confidence estimate from
    actual evidence quality, relevance, directness, independent agreement,
    and non-duplicated quantity.

    Explicitly separates:
    - Confirmed independent groups (weight 1.0 per group)
    - Shared-origin groups (collapsed to 1 group, weight 1.0)
    - Uncertain-independence sources (reduced weight 0.35, capped at 1.0 effective group)
    - Duplicates (weight 0.0)

    Explicitly NOT a statistically calibrated probability.
    """
    def _get(obj: Any, attr: str, default: Any = None) -> Any:
        if isinstance(obj, dict):
            return obj.get(attr, default)
        return getattr(obj, attr, default)

    if audit is None:
        raw_dicts = [
            {
                "title": _get(e, "title", ""),
                "url": _get(e, "url", ""),
                "snippet": _get(e, "snippet", ""),
                "domain": _get(e, "domain", ""),
                "published_date": _get(e, "published_date", None),
                "credibility_score": _get(e, "credibility_score", None),
                "source_tier": _get(e, "source_tier", None),
                "is_duplicate": _get(e, "is_duplicate", False),
                "independence_group_id": _get(e, "independence_group_id", None),
                "independence_status": _get(e, "independence_status", "UNCERTAIN"),
                "stance_tag": _get(e, "stance_tag", "NEUTRAL"),
                "relevance_score": _get(e, "relevance_score", None),
                "evidence_directness": _get(e, "evidence_directness", "UNKNOWN"),
            }
            for e in evidence_items
        ]
        analyzed = analyze_sources_and_independence(raw_dicts)
        items = analyzed["items"]
        audit = analyzed["audit"]
        for idx, e in enumerate(evidence_items):
            items[idx]["stance_tag"] = _get(e, "stance_tag", "NEUTRAL")
            items[idx]["relevance_score"] = _clamp_unit_float(_get(e, "relevance_score", None), default=0.45)
            items[idx]["evidence_directness"] = _get(e, "evidence_directness", "UNKNOWN")
    else:
        items = [
            {
                "credibility_score": _get(e, "credibility_score", 48),
                "source_tier": _get(e, "source_tier", "UNKNOWN"),
                "is_duplicate": _get(e, "is_duplicate", False),
                "independence_group_id": _get(e, "independence_group_id", f"G{i+1}"),
                "independence_status": _get(e, "independence_status", "UNCERTAIN"),
                "stance_tag": _get(e, "stance_tag", "NEUTRAL"),
                "relevance_score": _clamp_unit_float(_get(e, "relevance_score", None), default=0.45),
                "evidence_directness": _get(e, "evidence_directness", "UNKNOWN"),
            }
            for i, e in enumerate(evidence_items)
        ]

    unique_items = [x for x in items if not x.get("is_duplicate", False)]
    unique_count = len(unique_items)
    duplicate_count = int(audit.get("duplicate_count", 0))
    raw_primary_count = sum(1 for x in unique_items if x.get("source_tier") == "PRIMARY")
    secondary_raw_count = sum(1 for x in unique_items if x.get("source_tier") == "SECONDARY")
    unclassified_raw_count = sum(
        1 for x in unique_items if x.get("source_tier") not in ("PRIMARY", "SECONDARY")
    )
    verifying_primary_count = sum(
        1
        for x in unique_items
        if x.get("source_tier") == "PRIMARY"
        and x.get("stance_tag") in ("SUPPORTING", "OPPOSING")
        and str(x.get("evidence_directness", "UNKNOWN")).upper() not in ("CONTEXT", "IRRELEVANT")
    )
    primary_count = verifying_primary_count if "primary_verifying_count" in audit or any(
        "stance_tag" in x for x in unique_items
    ) else int(audit.get("primary_sources_count", raw_primary_count))
    missing_primary = (verifying_primary_count == 0)

    if unique_count == 0:
        return {
            "qualitative_level": "INCONCLUSIVE",
            "sufficiency_status": "INSUFFICIENT",
            "raw_heuristic_score": None,
            "calculated_score": None,
            "qualified_confidence_label": "INCONCLUSIVE (INSUFFICIENT EVIDENCE — 0 unique sources)",
            "source_reliability_score": 0.0,
            "source_relevance_score": 0.0,
            "consensus_agreement_score": 0.0,
            "evidence_quantity_score": 0.0,
            "confirmed_supporting_groups": 0,
            "confirmed_opposing_groups": 0,
            "uncertain_supporting_groups": 0,
            "uncertain_opposing_groups": 0,
            "neutral_context_excluded_count": 0,
            "score_explanation": (
                f"{HEURISTIC_CONFIDENCE_LABEL} No usable unique evidence items were retrieved, "
                "so confidence is INCONCLUSIVE."
            ),
            "limitations": "Zero usable unique web sources retrieved; cannot corroborate or refute claim.",
            "confidence_label_note": HEURISTIC_CONFIDENCE_LABEL,
        }

    # Only eligible directional sources (excluding NEUTRAL, CONTEXT, and IRRELEVANT) vote on agreement
    directional_items = [
        x
        for x in unique_items
        if x.get("stance_tag") in ("SUPPORTING", "OPPOSING")
        and str(x.get("evidence_directness", "UNKNOWN")).upper() not in ("IRRELEVANT", "CONTEXT")
    ]
    neutral_context_excluded_count = unique_count - len(directional_items)
    eval_items = directional_items if directional_items else unique_items

    # 1. Reliability (0.0-1.0): claim-verifying primary-weighted publisher/document credibility
    rel_weights: List[float] = []
    rel_vals: List[float] = []
    for x in eval_items:
        is_verifying_primary = (
            x.get("source_tier") == "PRIMARY"
            and x.get("stance_tag") in ("SUPPORTING", "OPPOSING")
            and str(x.get("evidence_directness", "UNKNOWN")).upper() not in ("CONTEXT", "IRRELEVANT")
        )
        w = 1.35 if is_verifying_primary else 1.0
        rel_weights.append(w)
        rel_vals.append((max(0.0, min(100.0, float(x.get("credibility_score", 48)))) / 100.0) * w)
    reliability = sum(rel_vals) / max(1e-6, sum(rel_weights))
    if missing_primary and reliability > 0.78:
        reliability = round(reliability - 0.06, 2)
    reliability = round(max(0.0, min(1.0, reliability)), 2)

    # 2. Relevance (0.0-1.0): never inflate DIRECT; down-weight indirect/context/irrelevant
    rev_vals: List[float] = []
    for x in eval_items:
        base_rev = _clamp_unit_float(x.get("relevance_score", None), default=0.45)
        directness = str(x.get("evidence_directness", "UNKNOWN")).upper()
        if directness == "IRRELEVANT":
            base_rev *= 0.20
        elif directness == "INDIRECT":
            base_rev *= 0.65
        elif directness == "CONTEXT":
            base_rev *= 0.55
        if x.get("stance_tag") in ("NEUTRAL", "CONTEXT"):
            base_rev *= 0.75
        rev_vals.append(base_rev)
    relevance = round(max(0.0, min(1.0, sum(rev_vals) / len(rev_vals))), 2)

    # 3. Agreement (0.0-1.0) over independence groups with explicit status weighting
    group_stances: Dict[str, List[str]] = {}
    group_usable_flags: Dict[str, bool] = {}
    group_quality: Dict[str, int] = {}
    group_status: Dict[str, str] = {}

    for idx, x in enumerate(unique_items):
        gid = str(x.get("independence_group_id") or f"G_auto_{idx}")
        raw_st = str(x.get("stance_tag", "NEUTRAL")).upper()
        directness = str(x.get("evidence_directness", "UNKNOWN")).upper()
        # Non-directional / CONTEXT / IRRELEVANT items NEVER vote in directional agreement
        eff_stance = "NEUTRAL" if directness in ("IRRELEVANT", "CONTEXT") else raw_st
        status = x.get("independence_status", "UNCERTAIN")
        group_stances.setdefault(gid, []).append(eff_stance)
        if directness != "IRRELEVANT":
            group_usable_flags[gid] = True
        group_quality[gid] = max(group_quality.get(gid, 0), int(x.get("credibility_score", 48)))
        if gid not in group_status or status == "SHARED_ORIGIN":
            group_status[gid] = status

    confirmed_sup_weight = 0.0
    confirmed_opp_weight = 0.0
    uncertain_sup_weight = 0.0
    uncertain_opp_weight = 0.0
    confirmed_dir_groups = 0
    uncertain_dir_groups = 0
    confirmed_supporting_groups = 0
    confirmed_opposing_groups = 0
    uncertain_supporting_groups = 0
    uncertain_opposing_groups = 0
    raw_sup_groups = 0
    raw_opp_groups = 0

    for gid, stances in group_stances.items():
        s_cnt = stances.count("SUPPORTING")
        o_cnt = stances.count("OPPOSING")
        if s_cnt == 0 and o_cnt == 0:
            continue

        st = group_status.get(gid, "UNCERTAIN")
        is_uncertain = (st == "UNCERTAIN")
        w = UNCERTAIN_GROUP_WEIGHT if is_uncertain else 1.0

        if s_cnt > o_cnt:
            raw_sup_groups += 1
            if is_uncertain:
                uncertain_sup_weight += w
                uncertain_dir_groups += 1
                uncertain_supporting_groups += 1
            else:
                confirmed_sup_weight += w
                confirmed_dir_groups += 1
                confirmed_supporting_groups += 1
        elif o_cnt > s_cnt:
            raw_opp_groups += 1
            if is_uncertain:
                uncertain_opp_weight += w
                uncertain_dir_groups += 1
                uncertain_opposing_groups += 1
            else:
                confirmed_opp_weight += w
                confirmed_dir_groups += 1
                confirmed_opposing_groups += 1
        else:
            raw_sup_groups += 1
            raw_opp_groups += 1
            if is_uncertain:
                uncertain_sup_weight += w * 0.5
                uncertain_opp_weight += w * 0.5
                uncertain_dir_groups += 1
                uncertain_supporting_groups += 1
                uncertain_opposing_groups += 1
            else:
                confirmed_sup_weight += 0.5
                confirmed_opp_weight += 0.5
                confirmed_dir_groups += 1
                confirmed_supporting_groups += 1
                confirmed_opposing_groups += 1

    # Cap total uncertain directional contribution so uncertain sources never equal multiple confirmed groups
    total_uncertain_w = uncertain_sup_weight + uncertain_opp_weight
    if total_uncertain_w > MAX_UNCERTAIN_EFFECTIVE_GROUPS:
        scale = MAX_UNCERTAIN_EFFECTIVE_GROUPS / total_uncertain_w
        uncertain_sup_weight *= scale
        uncertain_opp_weight *= scale

    confirmed_dir_total = confirmed_sup_weight + confirmed_opp_weight
    uncertain_dir_total = uncertain_sup_weight + uncertain_opp_weight
    eff_sup = confirmed_sup_weight + uncertain_sup_weight
    eff_opp = confirmed_opp_weight + uncertain_opp_weight
    eff_dir_total = eff_sup + eff_opp

    if eff_dir_total <= 0.0:
        # Zero directional evidence must never yield positive consensus
        agreement = 0.25
    else:
        imbalance = abs(eff_sup - eff_opp) / eff_dir_total
        if confirmed_dir_groups == 0:
            agreement = min(0.45, 0.25 + 0.20 * imbalance)
        elif confirmed_dir_groups == 1:
            # Uncertain sources must NOT push a single confirmed group into multi-group consensus
            base_single = 0.55 if verifying_primary_count > 0 else 0.48
            if eff_sup > 0 and eff_opp > 0:
                agreement = min(0.45, base_single * imbalance)
            elif uncertain_dir_total > 0:
                agreement = min(0.59 if verifying_primary_count > 0 else 0.52, base_single + 0.04)
            else:
                agreement = base_single
        else:
            if eff_sup > 0 and eff_opp > 0:
                agreement = min(0.50, 0.25 + 0.25 * imbalance)
            else:
                breadth_base = 0.50 + 0.10 * min(confirmed_dir_total, 4.0)
                bonus = (
                    0.05 * min(1.0, uncertain_dir_total)
                    if uncertain_dir_total > 0
                    else (0.05 if (confirmed_dir_total >= 4.0 or verifying_primary_count >= 1) else 0.0)
                )
                agreement = min(0.95, breadth_base + bonus)

        dir_qualities = [
            group_quality[g]
            for g, st_list in group_stances.items()
            if ("SUPPORTING" in st_list or "OPPOSING" in st_list)
        ]
        if dir_qualities and max(dir_qualities) < 50:
            agreement = min(agreement, 0.45)

    agreement = round(max(0.0, min(1.0, agreement)), 2)

    # 4. Quantity (0.0-1.0): weighted independent groups (duplicates = 0, uncertain = 0.35 capped, IRRELEVANT excluded)
    confirmed_usable_groups = sum(
        1 for g in group_stances
        if group_status.get(g) != "UNCERTAIN" and group_usable_flags.get(g, False)
    )
    uncertain_usable_groups = sum(
        1 for g in group_stances
        if group_status.get(g) == "UNCERTAIN" and group_usable_flags.get(g, False)
    )
    effective_total_groups = confirmed_usable_groups + min(
        MAX_UNCERTAIN_EFFECTIVE_GROUPS, uncertain_usable_groups * UNCERTAIN_GROUP_WEIGHT
    )

    if eff_dir_total <= 0.0:
        quantity = min(0.30, round(effective_total_groups / 6.0, 2))
    else:
        quantity = round(min(1.0, max(eff_dir_total, effective_total_groups) / 5.0), 2)

    raw_score = (0.35 * reliability) + (0.25 * relevance) + (0.25 * agreement) + (0.15 * quantity)
    raw_heuristic_score = round(max(0.0, min(1.0, raw_score)), 2)
    calculated_score = raw_heuristic_score

    # Sufficiency rules & hard caps
    limitations_list: List[str] = []
    uncertain_count = int(audit.get("uncertain_independence_count", 0))
    confirmed_indep_count = int(audit.get("confirmed_independent_groups", 0))
    shared_origin_groups = int(audit.get("shared_origin_groups", 0))

    if missing_primary:
        limitations_list.append(
            "No claim-verifying official primary source was retrieved; analysis relies on secondary corroboration."
        )
    if duplicate_count > 0:
        limitations_list.append(
            f"{duplicate_count} duplicate or near-duplicate source(s) excluded (0.0 weight) from independent confirmation."
        )
    if shared_origin_groups > 0:
        limitations_list.append(
            f"Shared-origin reporting detected across {shared_origin_groups} group(s); dependent outlets counted once."
        )
    if uncertain_count > 0:
        limitations_list.append(
            f"{uncertain_count} source(s) have uncertain reporting independence (weighted at {UNCERTAIN_GROUP_WEIGHT:.2f}x, capped at {MAX_UNCERTAIN_EFFECTIVE_GROUPS:.1f} effective group)."
        )
    if raw_opp_groups == 0 and raw_sup_groups > 0:
        limitations_list.append(
            "No opposing evidence found in the retrieved sources (absence of opposing results does not prove universal consensus)."
        )
    if raw_sup_groups > 0 and raw_opp_groups > 0:
        limitations_list.append(
            f"Retrieved evidence groups conflict ({confirmed_supporting_groups} confirmed supporting, {confirmed_opposing_groups} confirmed opposing)."
        )

    max_cred = max(int(x.get("credibility_score", 48)) for x in unique_items)
    confirmed_total_groups = confirmed_indep_count + shared_origin_groups

    if eff_dir_total <= 0.0:
        sufficiency_status = "INSUFFICIENT"
        calculated_score = min(calculated_score, 0.42)
        qualitative_level = "LOW"
        limitations_list.append(
            "No eligible directional supporting or opposing evidence retrieved; HIGH confidence is blocked."
        )
        qualified_confidence_label = (
            f"LOW (INSUFFICIENT EVIDENCE — raw heuristic score: {int(raw_heuristic_score * 100)}%, "
            f"capped at {int(calculated_score * 100)}%)"
        )
    elif confirmed_dir_groups == 0:
        sufficiency_status = "INSUFFICIENT"
        calculated_score = min(calculated_score, 0.46)
        qualitative_level = "LOW"
        limitations_list.append(
            "All directional evidence comes from sources with uncertain independence; confidence capped at LOW."
        )
        qualified_confidence_label = (
            f"LOW (INSUFFICIENT EVIDENCE — raw heuristic score: {int(raw_heuristic_score * 100)}%, "
            f"capped at {int(calculated_score * 100)}%)"
        )
    elif confirmed_total_groups < 2 and eff_dir_total < 1.5:
        sufficiency_status = "INSUFFICIENT"
        calculated_score = min(calculated_score, 0.48)
        qualitative_level = "LOW"
        limitations_list.append(
            "Insufficient confirmed independent evidence (< 2 independent groups); confidence capped at LOW."
        )
        qualified_confidence_label = (
            f"LOW (INSUFFICIENT EVIDENCE — raw heuristic score: {int(raw_heuristic_score * 100)}%, "
            f"capped at {int(calculated_score * 100)}%)"
        )
    elif max_cred < 50:
        sufficiency_status = "LIMITED"
        calculated_score = min(calculated_score, 0.49)
        qualitative_level = "LOW"
        limitations_list.append(
            "All retrieved sources fall in low-credibility or unclassified tiers; confidence capped at LOW."
        )
        qualified_confidence_label = (
            f"LOW (LIMITED EVIDENCE — raw heuristic score: {int(raw_heuristic_score * 100)}%, "
            f"capped at {int(calculated_score * 100)}%)"
        )
    elif raw_sup_groups > 0 and raw_opp_groups > 0:
        sufficiency_status = "LIMITED"
        calculated_score = min(calculated_score, 0.68)
        qualitative_level = "MODERATE" if calculated_score >= 0.48 else "LOW"
        qualified_confidence_label = (
            f"{qualitative_level} (LIMITED EVIDENCE due to conflicting groups; raw heuristic score: "
            f"{int(raw_heuristic_score * 100)}%, capped at {int(calculated_score * 100)}%)"
        )
    elif (
        calculated_score >= 0.75
        and confirmed_dir_groups >= 2
        and confirmed_total_groups >= 3
        and (verifying_primary_count >= 1 or (max_cred >= 75 and confirmed_dir_groups >= 3))
        and uncertain_dir_groups == 0
    ):
        if verifying_primary_count >= 1:
            sufficiency_status = "SUFFICIENT"
            qualitative_level = "HIGH"
            qualified_confidence_label = (
                f"HIGH (SUFFICIENT EVIDENCE; raw heuristic score: {int(raw_heuristic_score * 100)}%)"
            )
        else:
            # Keep raw heuristic score intact mathematically, but qualify level to MODERATE under PARTIAL sufficiency
            sufficiency_status = "PARTIAL"
            qualitative_level = "MODERATE"
            qualified_confidence_label = (
                f"MODERATE (Evidence-Qualified from {int(raw_heuristic_score * 100)}% raw secondary score — "
                "PARTIAL sufficiency: 0 claim-verifying primary sources)"
            )
            limitations_list.append(
                f"Confidence-Level Policy: Raw heuristic factor score is {int(raw_heuristic_score * 100)}%, "
                "but unqualified HIGH confidence requires SUFFICIENT evidence including at least one "
                "claim-verifying official primary source; level is qualified to MODERATE under PARTIAL sufficiency."
            )
    elif calculated_score >= 0.50:
        qualitative_level = "MODERATE"
        if confirmed_dir_groups >= 2 and not missing_primary and uncertain_dir_groups == 0 and confirmed_total_groups >= 3:
            sufficiency_status = "SUFFICIENT"
        elif confirmed_dir_groups >= 2:
            sufficiency_status = "PARTIAL"
        else:
            sufficiency_status = "LIMITED"
        qualified_confidence_label = (
            f"MODERATE ({sufficiency_status} sufficiency; raw heuristic score: {int(raw_heuristic_score * 100)}%)"
        )
    else:
        sufficiency_status = "LIMITED"
        qualitative_level = "LOW"
        qualified_confidence_label = (
            f"LOW (LIMITED sufficiency; raw heuristic score: {int(raw_heuristic_score * 100)}%)"
        )

    explanation = (
        f"{HEURISTIC_CONFIDENCE_LABEL} "
        f"Raw heuristic factor score: {int(raw_heuristic_score * 100)}% | "
        f"Evidence-qualified level: {qualified_confidence_label} across {unique_count} unique source(s) "
        f"({raw_primary_count} primary, {secondary_raw_count} secondary, {unclassified_raw_count} unclassified): "
        f"{confirmed_indep_count} confirmed independent group(s) "
        f"({confirmed_supporting_groups} supporting, {confirmed_opposing_groups} opposing), "
        f"{shared_origin_groups} shared-origin group(s), "
        f"{uncertain_count} uncertain-independence source(s) "
        f"(directional groups weighted at {UNCERTAIN_GROUP_WEIGHT:.2f}x, capped at {MAX_UNCERTAIN_EFFECTIVE_GROUPS:.1f} effective group; "
        f"{uncertain_supporting_groups} supporting, {uncertain_opposing_groups} opposing), "
        f"{neutral_context_excluded_count} neutral/context/irrelevant source(s) excluded from agreement, "
        f"and {duplicate_count} duplicate(s) excluded."
    )

    return {
        "qualitative_level": qualitative_level,
        "sufficiency_status": sufficiency_status,
        "raw_heuristic_score": raw_heuristic_score,
        "calculated_score": round(calculated_score, 2),
        "qualified_confidence_label": qualified_confidence_label,
        "source_reliability_score": reliability,
        "source_relevance_score": relevance,
        "consensus_agreement_score": agreement,
        "evidence_quantity_score": quantity,
        "confirmed_supporting_groups": confirmed_supporting_groups,
        "confirmed_opposing_groups": confirmed_opposing_groups,
        "uncertain_supporting_groups": uncertain_supporting_groups,
        "uncertain_opposing_groups": uncertain_opposing_groups,
        "neutral_context_excluded_count": neutral_context_excluded_count,
        "score_explanation": explanation,
        "limitations": " ".join(limitations_list) if limitations_list else "Evidence subject to live web retrieval scope.",
        "confidence_label_note": HEURISTIC_CONFIDENCE_LABEL,
    }
