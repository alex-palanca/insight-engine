from __future__ import annotations

import html
import math
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

METRIC_LABELS: dict[str, str] = {
    "immediacy": "Immediacy",
    "scale": "Scale",
    "permanence": "Permanence",
    "reverberance": "Reverberance",
    "novelty": "Novelty",
}

ARTICLE_SORT_OPTIONS: list[str] = ["Total"] + list(METRIC_LABELS.values())

ARTICLE_SORT_KEYS: dict[str, str | None] = {
    "Total": None,
    **{label: key for key, label in METRIC_LABELS.items()},
}

KNOWN_TERMS: dict[str, str] = {
    "ai": "AI",
    "agi": "AGI",
    "amd": "AMD",
    "api": "API",
    "ap": "AP",
    "asml": "ASML",
    "aws": "AWS",
    "bis": "BIS",
    "cepr": "CEPR",
    "cern": "CERN",
    "cisa": "CISA",
    "cnbc": "CNBC",
    "cpu": "CPU",
    "csis": "CSIS",
    "darpa": "DARPA",
    "dft": "DFT",
    "doj": "DOJ",
    "ecb": "ECB",
    "ecfr": "ECFR",
    "ee": "EE",
    "esa": "ESA",
    "eu": "EU",
    "fda": "FDA",
    "fed": "Fed",
    "ft": "FT",
    "ftc": "FTC",
    "gdp": "GDP",
    "gpu": "GPU",
    "iaea": "IAEA",
    "ibm": "IBM",
    "iea": "IEA",
    "ieee": "IEEE",
    "imf": "IMF",
    "llm": "LLM",
    "llms": "LLMs",
    "mit": "MIT",
    "ml": "ML",
    "nasa": "NASA",
    "nato": "NATO",
    "nih": "NIH",
    "nvidia": "NVIDIA",
    "oecd": "OECD",
    "openai": "OpenAI",
    "opec": "OPEC",
    "osint": "OSINT",
    "piie": "PIIE",
    "rand": "RAND",
    "rss": "RSS",
    "sans": "SANS",
    "scmp": "SCMP",
    "sec": "SEC",
    "tsmc": "TSMC",
    "uk": "UK",
    "un": "UN",
    "us": "US",
    "usa": "USA",
    "vlm": "VLM",
    "vlms": "VLMs",
    "who": "WHO",
    "wsj": "WSJ",
    "wto": "WTO",
}

EVENT_TYPE_LABELS: dict[str, str] = {
    "announcement": "Announcement",
    "policy_change": "Policy Change",
    "conflict": "Conflict",
    "market_move": "Market Move",
    "breakthrough": "Breakthrough",
    "incident": "Incident",
    "personnel": "Personnel",
    "other": "Other",
}

ENTITY_TYPE_SHORT: dict[str, str] = {
    "person": "Person",
    "organization": "Org",
    "country": "Country",
    "technology": "Tech",
    "other": "Other",
}

PENDING_EVENT_NAME = "Pending AI Title and Summary"

EVENT_STATE_LABELS: dict[str, str] = {
    "new": "New",
    "developing": "Developing",
    "signal": "Single-source",
    "closed": "Closed",
    "wip": "Pending",
    "unchanged": "Unchanged",
}


def esc(value: Any) -> str:
    """Normalize whitespace and HTML-escape any value for safe rendering."""
    if value is None:
        return ""
    normalized = " ".join(str(value).split())
    return html.escape(normalized, quote=True)


def safe_url(value: Any) -> str:
    """Allow only http:// and https:// URLs; return empty string otherwise."""
    if not value:
        return ""
    raw = str(value).strip()
    try:
        parsed = urlparse(raw)
    except Exception:
        return ""
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return raw
    return ""


def safe_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def safe_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        result = float(value)
        return default if math.isnan(result) or math.isinf(result) else result
    except (TypeError, ValueError):
        return default


def parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    raw = str(value).strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except ValueError:
            continue
    return None


_parse_datetime = parse_datetime


def format_timestamp(value: Any) -> str:
    """Format a datetime or ISO string as 'YYYY-MM-DD HH:MM'."""
    dt = _parse_datetime(value)
    if dt is not None:
        return dt.strftime("%Y-%m-%d %H:%M")
    if not value:
        return "Unknown time"
    return (
        str(value)
        .replace("T", " ")
        .replace("Z", "")
        .replace("+00:00", "")[:16]
    )


def format_date(value: Any) -> str:
    """Format a date/datetime/ISO string as 'Nov 18, 2026'."""
    dt = _parse_datetime(value)
    if dt is not None:
        return f"{dt:%b} {dt.day}, {dt:%Y}"
    if not value:
        return "—"
    return str(value)[:10]


def format_relative_time(value: Any, now: datetime | None = None) -> str:
    """Format a datetime or ISO string relative to now, safely handling naive/aware values."""
    dt = _parse_datetime(value)
    if dt is None:
        return "—"

    ref = now or datetime.now(tz=UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=UTC)

    seconds = int((ref - dt).total_seconds())
    if seconds < 0:
        seconds = abs(seconds)
        if seconds < 60:
            return "in <1m"
        if seconds < 3600:
            return f"in {seconds // 60}m"
        if seconds < 86400:
            return f"in {seconds // 3600}h"
        return f"in {seconds // 86400}d"

    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"
    days = seconds // 86400
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def format_duration_ms(ms: Any) -> str:
    """Format milliseconds into a compact human-readable duration."""
    if ms is None:
        return "—"
    value = safe_float(ms, -1.0)
    if value < 0:
        return "—"
    if value < 1000:
        return f"{int(round(value))}ms"
    seconds = value / 1000.0
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes = int(seconds // 60)
    rem_seconds = int(round(seconds % 60))
    if rem_seconds == 60:
        minutes += 1
        rem_seconds = 0
    if minutes < 60:
        return f"{minutes}m {rem_seconds}s"
    hours = minutes // 60
    rem_minutes = minutes % 60
    return f"{hours}h {rem_minutes}m"


def format_number(value: Any) -> str:
    """Format integers concisely (e.g. 1,240 or 48.2k)."""
    if value is None:
        return "—"
    num = safe_float(value, float("nan"))
    if math.isnan(num):
        return "—"
    abs_num = abs(num)
    if abs_num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if abs_num >= 10_000:
        return f"{num / 1_000:.1f}k"
    if float(num).is_integer():
        return f"{int(num):,}"
    return f"{num:,.1f}"


def _format_token(token: str) -> str:
    lower = token.lower()
    if lower in KNOWN_TERMS:
        return KNOWN_TERMS[lower]
    if lower in {"of", "and", "in", "on", "for", "the", "to", "at", "by"}:
        return lower
    return token.capitalize()


def format_slug(value: Any) -> str:
    """Convert snake_case or slug text into human-readable title case."""
    if not value:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if text.lower() in EVENT_TYPE_LABELS:
        return EVENT_TYPE_LABELS[text.lower()]

    cleaned = text.replace("_", " ").replace("-", " ")
    parts = [p for p in cleaned.split() if p]
    if not parts:
        return ""
    formatted = [_format_token(p) for p in parts]
    # Ensure first word is capitalized unless it's a known brand/acronym
    if parts[0].lower() not in KNOWN_TERMS:
        formatted[0] = parts[0].capitalize()
    return " ".join(formatted)


def format_entity_name(raw: Any) -> str:
    """Convert normalized entity names like 'united_states' into 'United States'."""
    if not raw:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    if "_" not in text and "-" not in text and text.lower() not in KNOWN_TERMS and any(c.isupper() for c in text):
        return text
    cleaned = text.replace("_", " ").replace("-", " ")
    parts = [p for p in cleaned.split() if p]
    if not parts:
        return ""
    formatted = [_format_token(p) for p in parts]
    if parts[0].lower() not in KNOWN_TERMS:
        formatted[0] = parts[0].capitalize()
    return " ".join(formatted)


def estimate_reading_time(markdown_text: str | None) -> tuple[int, int]:
    """Return (word_count, estimated_minutes) for markdown content."""
    if not markdown_text:
        return 0, 0
    # Strip markdown links keeping anchor text, and formatting characters
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown_text)
    plain = re.sub(r"[#*_>`~|\-]+", " ", plain)
    words = [w for w in plain.split() if any(ch.isalnum() for ch in w)]
    count = len(words)
    if count == 0:
        return 0, 0
    minutes = max(1, math.ceil(count / 225))
    return count, minutes


def extract_markdown_sections(markdown_text: str | None) -> list[str]:
    """Extract top-level '## ' section headings from markdown text."""
    if not markdown_text:
        return []
    sections: list[str] = []
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## ") and not stripped.startswith("### "):
            heading = stripped[3:].strip()
            if heading:
                sections.append(heading)
    return sections


def slugify_heading(text: str | None) -> str:
    """Create a GitHub/Streamlit-compatible anchor slug for a markdown heading."""
    if not text:
        return ""
    slug = text.strip().lower()
    # Remove apostrophes and punctuation (matching github-slugger used by Streamlit)
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug


def is_pending_event(value: Any) -> bool:
    """Return True when an event dict or name is the unenriched placeholder."""
    name = value.get("name") if isinstance(value, dict) else value
    return str(name or "").strip().lower() == PENDING_EVENT_NAME.lower()


def classify_event(event: dict) -> tuple[str, str]:
    """Classify an event into (css_class, label_key)."""
    status = event.get("status")
    name = str(event.get("name") or "")
    first_seen = event.get("first_seen_at")
    last_updated = event.get("last_updated_at")
    article_count = event.get("article_count")

    if status == "closed":
        return "closed", "closed"

    if (
        is_pending_event(name)
        or any(v is None for v in (status, first_seen, last_updated, article_count))
    ):
        return "wip", "wip"

    if first_seen == last_updated:
        return "new", "new"

    if safe_int(article_count) <= 1:
        return "signal", "signal"

    return "developing", "developing"


def score_tier(value: int, maximum: int) -> str:
    """Map a numeric score to editorial tier: 'high', 'mid', or 'low'."""
    if maximum <= 0:
        return "low"
    ratio = value / maximum
    if ratio > 0.8:
        return "high"
    if ratio >= 0.5:
        return "mid"
    return "low"


def event_matches_query(event: dict, query: str) -> bool:
    """Case-insensitive AND match across event text, delta, type, entities, and domains."""
    words = (query or "").lower().split()
    if not words:
        return True

    entity_parts: list[str] = []
    for entity in safe_list(event.get("entities")):
        if isinstance(entity, dict):
            raw_name = str(entity.get("name") or "")
            entity_parts.append(raw_name)
            entity_parts.append(format_entity_name(raw_name))
            entity_parts.append(str(entity.get("type") or ""))
        elif entity:
            entity_parts.append(str(entity))

    domains = [str(d) for d in safe_list(event.get("domains")) if d]
    event_type = str(event.get("event_type") or "")

    haystack = " ".join(
        [
            str(event.get("name") or ""),
            str(event.get("summary") or ""),
            str(event.get("delta_text") or ""),
            event_type,
            format_slug(event_type),
            " ".join(entity_parts),
            " ".join(domains),
        ]
    ).lower()

    return all(word in haystack for word in words)


def article_matches_query(article: dict, query: str) -> bool:
    """Case-insensitive AND match across article metadata, summaries, justification, and tags."""
    words = (query or "").lower().split()
    if not words:
        return True

    tags = [str(t) for t in safe_list(article.get("article_tags")) if t]
    formatted_tags = [format_slug(t) for t in tags]

    haystack = " ".join(
        [
            str(article.get("title") or ""),
            str(article.get("ai_summary") or ""),
            str(article.get("raw_summary") or ""),
            str(article.get("summary") or ""),
            str(article.get("justification") or ""),
            str(article.get("reason") or ""),
            str(article.get("source") or ""),
            str(article.get("category") or ""),
            format_slug(article.get("category") or ""),
            str(article.get("event_name") or ""),
            " ".join(tags),
            " ".join(formatted_tags),
        ]
    ).lower()

    return all(word in haystack for word in words)


def paginate(items: list, page: int, page_size: int) -> tuple[list, int, int, int]:
    """Slice a list for 1-indexed pagination.

    Returns (page_items, clamped_page, total_pages, start_index_zero_based).
    """
    if page_size <= 0:
        page_size = 20
    total = len(items)
    if total == 0:
        return [], 1, 1, 0
    total_pages = max(1, math.ceil(total / page_size))
    clamped = max(1, min(safe_int(page, 1), total_pages))
    start = (clamped - 1) * page_size
    end = start + page_size
    return items[start:end], clamped, total_pages, start
