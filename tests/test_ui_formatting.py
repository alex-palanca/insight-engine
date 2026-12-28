from datetime import UTC, datetime, timedelta

from ui.formatting import (
    article_matches_query,
    classify_event,
    esc,
    estimate_reading_time,
    event_matches_query,
    extract_markdown_sections,
    format_date,
    format_duration_ms,
    format_entity_name,
    format_number,
    format_relative_time,
    format_slug,
    format_timestamp,
    is_pending_event,
    paginate,
    safe_dict,
    safe_float,
    safe_int,
    safe_list,
    safe_url,
    score_tier,
    slugify_heading,
)


def test_esc_normalizes_and_escapes_html():
    assert esc(None) == ""
    assert esc("  Hello   <script>alert('x')</script>  ") == (
        "Hello &lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;"
    )
    assert esc('a "quoted" & value') == "a &quot;quoted&quot; &amp; value"


def test_safe_url_allows_only_http_and_https():
    assert safe_url("https://reuters.com/world") == "https://reuters.com/world"
    assert safe_url("http://example.com/feed.xml") == "http://example.com/feed.xml"
    assert safe_url("javascript:alert(1)") == ""
    assert safe_url("data:text/html,<h1>hi</h1>") == ""
    assert safe_url("/relative/path") == ""
    assert safe_url("") == ""
    assert safe_url(None) == ""


def test_safe_coercions():
    assert safe_dict({"a": 1}) == {"a": 1}
    assert safe_dict([1, 2]) == {}
    assert safe_list([1, 2]) == [1, 2]
    assert safe_list("nope") == []
    assert safe_int("42") == 42
    assert safe_int(True, default=5) == 5
    assert safe_int("bad", default=-1) == -1
    assert safe_float("0.75") == 0.75
    assert safe_float(float("nan"), default=0.0) == 0.0
    assert safe_float(False, default=1.5) == 1.5


def test_format_entity_name_and_slug():
    assert format_entity_name("united_states") == "United States"
    assert format_entity_name("openai") == "OpenAI"
    assert format_entity_name("nvidia") == "NVIDIA"
    assert format_entity_name("european_central_bank") == "European Central Bank"
    assert format_entity_name("nato") == "NATO"
    assert format_entity_name("department_of_defense") == "Department of Defense"
    assert format_entity_name("OpenAI") == "OpenAI"
    assert format_entity_name("") == ""

    assert format_slug("policy_change") == "Policy Change"
    assert format_slug("artificial_intelligence") == "Artificial Intelligence"
    assert format_slug("middle_east") == "Middle East"
    assert format_slug("us") == "US"
    assert format_slug("market_move") == "Market Move"


def test_format_dates_and_relative_time_naive_and_aware():
    assert format_timestamp("2026-11-18T14:35:00+00:00") == "2026-11-18 14:35"
    assert format_timestamp(None) == "Unknown time"
    assert format_date("2026-11-18") == "Nov 18, 2026"
    assert format_date("2026-11-05T09:10:00Z") == "Nov 5, 2026"
    assert format_date(None) == "—"

    ref = datetime(2026, 11, 18, 12, 0, 0, tzinfo=UTC)
    assert format_relative_time(ref - timedelta(seconds=20), now=ref) == "just now"
    assert format_relative_time(ref - timedelta(minutes=15), now=ref) == "15m ago"
    assert format_relative_time(ref - timedelta(hours=3), now=ref) == "3h ago"
    assert format_relative_time(ref - timedelta(days=5), now=ref) == "5d ago"
    # Naive datetime compared safely against aware now
    naive = datetime(2026, 11, 18, 10, 0, 0)
    assert format_relative_time(naive, now=ref) == "2h ago"
    # Aware datetime compared against naive now
    assert format_relative_time(ref - timedelta(hours=4), now=datetime(2026, 11, 18, 12, 0, 0)) == "4h ago"


def test_format_duration_and_number():
    assert format_duration_ms(None) == "—"
    assert format_duration_ms(420) == "420ms"
    assert format_duration_ms(12400) == "12.4s"
    assert format_duration_ms(134000) == "2m 14s"
    assert format_duration_ms(3900000) == "1h 5m"

    assert format_number(1240) == "1,240"
    assert format_number(48200) == "48.2k"
    assert format_number(1_500_000) == "1.5M"
    assert format_number(None) == "—"


def test_reading_time_and_sections():
    md = (
        "# Daily Briefing\n\n"
        "## What's New Today\n"
        + ("signal " * 230)
        + "\n## Cross-Domain Signals\n"
        + "See [Reuters](https://reuters.com/test) for details.\n"
        + "### Subheading ignored\n"
        + "## Developments in Detail\n"
    )
    words, mins = estimate_reading_time(md)
    assert words >= 240
    assert mins == 2
    assert extract_markdown_sections(md) == [
        "What's New Today",
        "Cross-Domain Signals",
        "Developments in Detail",
    ]
    assert estimate_reading_time("") == (0, 0)
    assert extract_markdown_sections(None) == []


def test_classify_event_and_score_tier():
    base = {
        "name": "Semiconductor controls expanded",
        "status": "open",
        "first_seen_at": "2026-11-18T10:00:00",
        "last_updated_at": "2026-11-18T10:00:00",
        "article_count": 2,
    }
    assert classify_event(base) == ("new", "new")
    assert classify_event({**base, "last_updated_at": "2026-11-19T10:00:00"}) == ("developing", "developing")
    assert classify_event({**base, "status": "closed"}) == ("closed", "closed")
    assert classify_event({**base, "last_updated_at": "2026-11-19T10:00:00", "article_count": 1}) == ("signal", "signal")
    assert classify_event({**base, "name": "Pending AI Title and Summary"}) == ("wip", "wip")
    assert classify_event({"status": "open"}) == ("wip", "wip")

    assert is_pending_event("Pending AI Title and Summary") is True
    assert is_pending_event("  pending ai title and summary  ") is True
    assert is_pending_event({"name": "Pending AI Title and Summary"}) is True
    assert is_pending_event({"name": "Semiconductor controls expanded"}) is False
    assert is_pending_event(None) is False
    assert is_pending_event({}) is False

    assert score_tier(85, 100) == "high"
    assert score_tier(80, 100) == "mid"
    assert score_tier(50, 100) == "mid"
    assert score_tier(49, 100) == "low"
    assert score_tier(10, 0) == "low"


def test_matching_and_pagination():
    event = {
        "name": "Export controls tightened",
        "summary": "New lithography restrictions announced.",
        "delta_text": "Two additional suppliers added.",
        "event_type": "policy_change",
        "entities": [{"name": "united_states", "type": "country"}],
        "domains": ["Geopolitics", "Technology"],
    }
    assert event_matches_query(event, "united states")
    assert event_matches_query(event, "policy change suppliers")
    assert not event_matches_query(event, "quantum")

    article = {
        "title": "Grid storage milestone",
        "ai_summary": "Battery costs dropped sharply.",
        "justification": "Structural shift for utilities.",
        "source": "Financial Times",
        "category": "energy",
        "article_tags": ["lithium_ion"],
        "event_name": "Clean Energy Buildout",
    }
    assert article_matches_query(article, "structural lithium")
    assert article_matches_query(article, "clean energy")
    assert not article_matches_query(article, "semiconductor")

    items = list(range(10))
    page_items, clamped, total_pages, start = paginate(items, page=2, page_size=4)
    assert page_items == [4, 5, 6, 7]
    assert clamped == 2
    assert total_pages == 3
    assert start == 4

    empty_items, clamped, total_pages, start = paginate([], page=5, page_size=4)
    assert (empty_items, clamped, total_pages, start) == ([], 1, 1, 0)


def test_slugify_heading():
    assert slugify_heading("What's New Today") == "whats-new-today"
    assert slugify_heading("Cross-Domain Signals") == "cross-domain-signals"
    assert slugify_heading("Developments in Detail") == "developments-in-detail"
    assert slugify_heading("Still Developing") == "still-developing"
    assert slugify_heading("  Energy / Climate: 2026  ") == "energy-climate-2026"
    assert slugify_heading("") == ""
    assert slugify_heading(None) == ""
