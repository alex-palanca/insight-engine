from contextlib import ExitStack
import logging
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

SAMPLE_BRIEFING = """# Daily Intelligence Briefing — November 18, 2026

## What's New Today
- **US regulators** expanded export restrictions covering additional lithography nodes. [Reuters](https://reuters.com/world/chips)

## Cross-Domain Signals
- Energy grid storage delays intersect with hyperscaler data-center buildouts.

## Developments in Detail
### Export Controls Expanded — NEW
- **What changed:** Additional tools were placed on the restricted list.
- **Why it matters:** Slows foundry expansion timelines across Asia.
- **Confidence:** High — two distinct outlets.
- **Sources:** [Reuters](https://reuters.com/world/chips)
"""

SAMPLE_EVENTS = [
    {
        "id": 1,
        "name": "Semiconductor export controls expanded",
        "summary": "Regulators added additional lithography nodes to the export control schedule affecting two major suppliers.",
        "event_type": "policy_change",
        "domains": ["Geopolitics", "Technology"],
        "entities": [{"name": "united_states", "type": "country"}, {"name": "asml", "type": "organization"}],
        "status": "open",
        "article_count": 3,
        "source_count": 2,
        "first_seen_at": "2026-11-17T09:00:00",
        "last_updated_at": "2026-11-18T12:00:00",
        "closed_at": None,
        "delta_text": "Second supplier confirmed delivery pause.",
        "latest_material_change": True,
        "classification": "developing",
        "timeline": [
            {
                "type": "created",
                "timestamp": "2026-11-17T09:00:00",
                "delta_text": None,
                "material_change": True,
                "articles_added": 2,
                "sources_added": 1,
                "source_names": ["Reuters"],
            },
            {
                "type": "update",
                "timestamp": "2026-11-18T12:00:00",
                "delta_text": "Second supplier confirmed delivery pause.",
                "material_change": True,
                "articles_added": 1,
                "sources_added": 1,
                "source_names": ["Financial Times"],
            },
        ],
        "article_links": [{"url": "https://reuters.com/world/chips", "label": "Reuters | World"}],
        "articles": [
            {
                "id": 101,
                "title": "Export controls tightened further",
                "url": "https://reuters.com/world/chips",
                "source": "Reuters",
                "published": "2026-11-18",
                "score": 88,
                "article_read": True,
                "ai_summary": "Key summary.",
            }
        ],
    },
    {
        "id": 2,
        "name": "Legacy trade dispute resolved",
        "summary": "Tariff dispute concluded after bilateral agreement.",
        "event_type": "announcement",
        "domains": ["Economics / Markets"],
        "entities": [{"name": "european_union", "type": "organization"}],
        "status": "closed",
        "article_count": 2,
        "source_count": 2,
        "first_seen_at": "2026-11-01T08:00:00",
        "last_updated_at": "2026-11-05T14:00:00",
        "closed_at": "2026-11-12T14:00:00",
        "delta_text": None,
        "latest_material_change": None,
        "classification": "new",
        "timeline": [],
        "article_links": [],
        "articles": [],
    },
]

SAMPLE_ARTICLES = [
    {
        "id": 101,
        "title": "Export controls tightened further",
        "link": "https://reuters.com/world/chips",
        "url": "https://reuters.com/world/chips",
        "published": "2026-11-18",
        "collected_at": "2026-11-18T11:00:00",
        "source": "Reuters",
        "category": "geopolitics",
        "ai_summary": "Controls now span additional equipment categories.",
        "raw_summary": "Raw excerpt.",
        "score": 88,
        "metrics": {"immediacy": 18, "scale": 19, "permanence": 17, "reverberance": 18, "novelty": 16},
        "justification": "Structural shift in global semiconductor supply chains.",
        "article_read": True,
        "ai_model": "gemini-3.5-flash",
        "article_tags": ["semiconductors", "export_controls"],
        "event_id": 1,
        "event_name": "Semiconductor export controls expanded",
    },
    {
        "id": 102,
        "title": "Utility battery costs hit new low",
        "link": "https://ft.com/energy/battery",
        "url": "https://ft.com/energy/battery",
        "published": "2026-11-18",
        "collected_at": "2026-11-18T10:00:00",
        "source": "Financial Times",
        "category": "energy",
        "ai_summary": "Grid-scale storage auction cleared 18% below last year.",
        "raw_summary": "Raw excerpt.",
        "score": 72,
        "metrics": {"immediacy": 12, "scale": 16, "permanence": 17, "reverberance": 14, "novelty": 13},
        "justification": "Accelerates renewable firming economics.",
        "article_read": False,
        "ai_model": "gemini-2.5-flash",
        "article_tags": ["grid_storage"],
        "event_id": None,
        "event_name": None,
    },
]

SAMPLE_DISCARDED = [
    {
        "title": "Best science books for your holiday list",
        "link": "https://newscientist.com/books",
        "published": "2026-11-18",
        "source": "New Scientist",
        "category": "science",
        "relevance_probability": 0.12,
        "filter_confidence": 0.88,
        "reason": "Decision 1 relevance probability: 0.12",
    }
]

SAMPLE_SOURCES = [
    {
        "id": 1,
        "name": "Reuters",
        "category": "world",
        "tier": "1",
        "region": "global",
        "source_tags": ["wire_service"],
        "url": "https://reuters.com/rss",
        "link_label": "Reuters",
        "article_count": 45,
        "recent_7d_count": 12,
        "avg_score": 76.5,
        "scraped_count": 36,
        "scrape_rate": 80.0,
        "last_collected_at": "2026-11-18T11:00:00",
    },
    {
        "id": 2,
        "name": "DigiTimes",
        "category": "semiconductors",
        "tier": "2",
        "region": "asia",
        "source_tags": ["supply_chain"],
        "url": "https://digitimes.com/rss",
        "link_label": "DigiTimes",
        "article_count": 0,
        "recent_7d_count": 0,
        "avg_score": None,
        "scraped_count": 0,
        "scrape_rate": None,
        "last_collected_at": None,
    },
]

SAMPLE_RUNS = [
    {
        "run_id": 102,
        "version": "v1",
        "status": "success",
        "started_at": "2026-11-18T06:00:00+00:00",
        "finished_at": "2026-11-18T06:05:00+00:00",
        "metrics": {},
        "total_duration_ms": 210000,
        "prompt_tokens": 15000,
        "completion_tokens": 4200,
        "total_tokens": 19200,
        "articles_collected": 120,
        "articles_kept": 80,
        "articles_dropped": 40,
        "articles_scored": 79,
        "scrape_success_rate": 0.78,
        "events_created": 4,
        "matched_articles": 11,
        "models_used": ["gemini-3.5-flash"],
        "models_usage": {"gemini-3.5-flash": 8},
        "synthesis_model": "gemini-4-hydrogen",
        "stages": [
            {"stage_name": "ingest", "status": "success", "duration_ms": 45000, "started_at": "2026-11-18T06:00:00+00:00", "metrics": {"articles_collected": 120, "kept_articles": 80, "dropped_articles": 40}, "error_type": None},
            {"stage_name": "enrich", "status": "success", "duration_ms": 95000, "started_at": "2026-11-18T06:01:00+00:00", "metrics": {"articles_scored": 79, "total_tokens": 13000, "rate_limit_errors": 1}, "error_type": None},
            {"stage_name": "cluster", "status": "success", "duration_ms": 15000, "started_at": "2026-11-18T06:03:00+00:00", "metrics": {"events_created": 4, "matched_articles": 11}, "error_type": None},
            {"stage_name": "describe", "status": "success", "duration_ms": 25000, "started_at": "2026-11-18T06:03:20+00:00", "metrics": {"enriched_new_events": 4, "updated_delta_events_descriptions": 3}, "error_type": None},
            {"stage_name": "assemble", "status": "success", "duration_ms": 5000, "started_at": "2026-11-18T06:03:50+00:00", "metrics": {"articles_count": 30, "events_count": 7}, "error_type": None},
            {"stage_name": "synthesize", "status": "success", "duration_ms": 25000, "started_at": "2026-11-18T06:04:00+00:00", "metrics": {"model": "gemini-4-hydrogen", "tokens_used": 6200}, "error_type": None},
        ],
    },
    {
        "run_id": 101,
        "version": "v1",
        "status": "failed",
        "started_at": "2026-11-17T06:00:00+00:00",
        "finished_at": "2026-11-17T06:02:00+00:00",
        "metrics": {},
        "total_duration_ms": 90000,
        "prompt_tokens": 8000,
        "completion_tokens": 1500,
        "total_tokens": 9500,
        "articles_collected": 95,
        "articles_kept": 62,
        "articles_dropped": 33,
        "articles_scored": 40,
        "scrape_success_rate": 0.65,
        "events_created": 2,
        "matched_articles": 6,
        "models_used": ["gemini-2.5-flash"],
        "models_usage": {"gemini-2.5-flash": 5},
        "synthesis_model": None,
        "stages": [
            {"stage_name": "ingest", "status": "success", "duration_ms": 40000, "started_at": "2026-11-17T06:00:00+00:00", "metrics": {"articles_collected": 95, "kept_articles": 62}, "error_type": None},
            {"stage_name": "enrich", "status": "failed", "duration_ms": 50000, "started_at": "2026-11-17T06:01:00+00:00", "metrics": {"error_type": "APIError"}, "error_type": "APIError"},
        ],
    },
]

HEALTH_OK = {
    "db_ok": True,
    "s3_ok": True,
    "environment": "prod",
    "last_run_id": 102,
    "last_run_status": "success",
    "last_run_at": "2026-11-18T06:05:00+00:00",
}

HEALTH_OFFLINE = {
    "db_ok": False,
    "s3_ok": False,
    "environment": "dev",
    "last_run_id": None,
    "last_run_status": None,
    "last_run_at": None,
}


def _patch_fixtures(
    briefing_files=None,
    briefing_content=SAMPLE_BRIEFING,
    events_for_date=None,
    edition_articles=None,
    discarded=None,
    events=None,
    signals=None,
    sources=None,
    runs=None,
    health=None,
):
    stack = ExitStack()
    stack.enter_context(patch("ui.services.get_system_health", return_value=health if health is not None else HEALTH_OK))
    stack.enter_context(
        patch(
            "ui.services.get_briefing_files",
            return_value=briefing_files if briefing_files is not None else ["briefings/IB_2026-11-18.md", "briefings/IB_2026-11-17.md"],
        )
    )
    stack.enter_context(patch("ui.services.briefing_loader", return_value=briefing_content))
    stack.enter_context(patch("ui.services.get_events_for_date", return_value=events_for_date if events_for_date is not None else [SAMPLE_EVENTS[0]]))
    stack.enter_context(patch("ui.services.get_edition_articles", return_value=edition_articles if edition_articles is not None else (SAMPLE_ARTICLES, "database")))
    stack.enter_context(patch("ui.services.get_discarded_articles", return_value=discarded if discarded is not None else SAMPLE_DISCARDED))
    stack.enter_context(patch("ui.services.get_events", return_value=events if events is not None else SAMPLE_EVENTS))
    stack.enter_context(patch("ui.services.get_signals", return_value=signals if signals is not None else SAMPLE_ARTICLES))
    stack.enter_context(patch("ui.services.get_sources", return_value=sources if sources is not None else SAMPLE_SOURCES))
    stack.enter_context(patch("ui.services.get_pipeline_runs", return_value=runs if runs is not None else SAMPLE_RUNS))
    return stack


def test_briefings_lazy_loads_secondary_views_only_when_selected():
    mock_events_date = MagicMock(return_value=[SAMPLE_EVENTS[0]])
    mock_articles = MagicMock(return_value=(SAMPLE_ARTICLES, "database"))
    mock_discarded = MagicMock(return_value=SAMPLE_DISCARDED)

    with (
        patch("ui.services.get_system_health", return_value=HEALTH_OK),
        patch("ui.services.get_briefing_files", return_value=["briefings/IB_2026-11-18.md"]),
        patch("ui.services.briefing_loader", return_value=SAMPLE_BRIEFING),
        patch("ui.services.get_events_for_date", mock_events_date),
        patch("ui.services.get_edition_articles", mock_articles),
        patch("ui.services.get_discarded_articles", mock_discarded),
    ):
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception
        # Default Briefing mode must NOT eagerly load Events/Articles/Filter Audit
        mock_events_date.assert_not_called()
        mock_articles.assert_not_called()
        mock_discarded.assert_not_called()

        # Verify section anchor links exist in Edition Desk
        html = "\n".join(m.value for m in at.markdown)
        assert 'href="#whats-new-today"' in html

        # Switching to Events triggers only get_events_for_date
        at.segmented_control(key="briefing_view_mode").set_value("Events").run()
        assert not at.exception
        mock_events_date.assert_called_once()
        mock_articles.assert_not_called()

        # Switching to Articles triggers get_edition_articles
        at.segmented_control(key="briefing_view_mode").set_value("Articles").run()
        assert not at.exception
        mock_articles.assert_called()

        # Switching to Filter Audit triggers get_discarded_articles
        at.segmented_control(key="briefing_view_mode").set_value("Filter Audit").run()
        assert not at.exception
        mock_discarded.assert_called()


def test_all_pages_both_themes_and_no_deprecation_warnings(caplog):
    with _patch_fixtures(), caplog.at_level(logging.WARNING):
        for theme_override in ("ink", "paper"):
            at = AppTest.from_file("ui/app.py", default_timeout=15)
            at.session_state["_theme_override"] = theme_override
            at.run()
            assert not at.exception

            for nav_key in ["nav_events", "nav_signals", "nav_sources", "nav_pipeline", "nav_briefings"]:
                at.button(key=nav_key).click().run()
                assert not at.exception, f"Exception on {nav_key} ({theme_override}): {at.exception}"

            # Refresh buttons work
            at.button(key="refresh_data_btn").click().run()
            assert not at.exception
            at.button(key="mobile_refresh_btn").click().run()
            assert not at.exception

    assert "use_container_width" not in caplog.text


def test_briefings_older_newer_query_params_and_archive_search():
    with _patch_fixtures():
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception
        assert at.session_state["briefing_edition"] == "briefings/IB_2026-11-18.md"
        assert at.query_params["edition"] == ["2026-11-18"]

        at.button(key="edition_older").click().run()
        assert not at.exception
        assert at.session_state["briefing_edition"] == "briefings/IB_2026-11-17.md"
        assert at.query_params["edition"] == ["2026-11-17"]

        at.button(key="edition_newer").click().run()
        assert not at.exception
        assert at.session_state["briefing_edition"] == "briefings/IB_2026-11-18.md"

        # Cross-edition archive search
        at.text_input(key="briefing_archive_search").set_value("lithography").run()
        assert not at.exception
        html = "\n".join(m.value for m in at.markdown)
        assert "Nov 18, 2026" in html


def test_cross_linking_signal_to_event_and_pipeline_to_silent_sources():
    with _patch_fixtures():
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception

        # Signals -> click linked event button -> focused Events view
        at.button(key="nav_signals").click().run()
        assert not at.exception
        at.button(key="sig_ev_101").click().run()
        assert not at.exception
        assert at.session_state["page"] == "Events"
        assert at.session_state["focused_event_id"] == 1
        assert at.query_params["event"] == ["1"]

        # Clear focus returns to all events
        at.button(key="events_clear_focus").click().run()
        assert not at.exception
        assert "focused_event_id" not in at.session_state

        # Pipeline -> Inspect silent feeds -> jumps to Sources pre-filtered to Silent
        at.button(key="nav_pipeline").click().run()
        assert not at.exception
        html = "\n".join(m.value for m in at.markdown)
        assert "Operational diagnostics" in html
        assert "rate-limit" in html
        at.button(key="pipeline_inspect_silent").click().run()
        assert not at.exception
        assert at.session_state["page"] == "Sources"
        assert at.session_state["sources_activity"] == "Silent (0 articles)"

        # Sources Table view renders native st.dataframe cleanly
        at.segmented_control(key="sources_view").set_value("Table").run()
        assert not at.exception
        assert len(at.dataframe) == 1

        # 1-tap Reset filters restores default activity filter
        at.button(key="sources_reset_btn").click().run()
        assert not at.exception
        assert at.session_state["sources_activity"] == "All"


def test_pagination_reset_and_stale_entity_pill_and_reset_filters():
    many_articles = [
        {
            **SAMPLE_ARTICLES[0],
            "id": i,
            "title": f"Special signal {i}" if i == 0 else f"Routine article {i}",
            "score": max(10, 95 - i),
        }
        for i in range(26)
    ]
    with _patch_fixtures(edition_articles=(many_articles, "database"), signals=many_articles):
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception

        at.button(key="nav_signals").click().run()
        at.button(key="signals_page_num_next").click().run()
        assert at.session_state["signals_page_num"] == 2

        at.text_input(key="signals_search").set_value("Special").run()
        assert at.session_state["signals_page_num"] == 1
        # Reset filters button clears search
        at.button(key="signals_reset_btn").click().run()
        assert at.session_state["signals_search"] == ""

        # Events stale entity pill recovery
        at.button(key="nav_events").click().run()
        at.pills(key="events_entity_pill").set_value("asml").run()
        assert not at.exception
        at.text_input(key="events_search").set_value("nonexistent_term_xyz").run()
        assert not at.exception
        at.button(key="events_reset_btn").click().run()
        assert at.session_state["events_search"] == ""


def test_hostile_xss_and_invalid_urls_are_sanitized():
    evil_token = "X" * 180
    evil_event = {
        **SAMPLE_EVENTS[0],
        "name": f"<script>alert(1)</script> {evil_token}",
        "summary": '<img src=x onerror="alert(2)"> Summary',
        "delta_text": "<b>bold?</b>",
        "entities": [{"name": "<script>ent</script>", "type": "organization"}],
        "article_links": [{"url": "javascript:alert(3)", "label": "bad"}],
        "articles": [
            {
                "id": 999,
                "title": "<script>art</script>",
                "url": "javascript:alert(4)",
                "source": "Evil<Src>",
                "published": "2026-11-18",
                "score": 50,
            }
        ],
    }
    evil_article = {
        **SAMPLE_ARTICLES[0],
        "title": "<script>xss</script>",
        "link": "javascript:alert(5)",
        "url": "data:text/html,<h1>evil</h1>",
        "justification": "<script>just</script>",
    }
    with _patch_fixtures(
        events=[evil_event],
        events_for_date=[evil_event],
        edition_articles=([evil_article], "database"),
        signals=[evil_article],
        runs=[SAMPLE_RUNS[0]],
    ):
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception
        for nav_key in ["nav_events", "nav_signals", "nav_sources", "nav_pipeline"]:
            at.button(key=nav_key).click().run()
            assert not at.exception
            combined = "\n".join(m.value for m in at.markdown)
            assert "<script>" not in combined
            assert "<img " not in combined
            assert 'href="javascript:' not in combined
            assert 'href="data:' not in combined


def test_all_pages_render_gracefully_when_offline_or_empty():
    with _patch_fixtures(
        briefing_files=[],
        briefing_content=None,
        events_for_date=[],
        edition_articles=([], "none"),
        discarded=[],
        events=[],
        signals=[],
        sources=[],
        runs=[],
        health=HEALTH_OFFLINE,
    ):
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception

        for nav_key in ["nav_events", "nav_signals", "nav_sources", "nav_pipeline", "nav_briefings"]:
            at.button(key=nav_key).click().run()
            assert not at.exception, f"Offline exception on {nav_key}: {at.exception}"


def test_pending_events_hidden_in_events_and_briefings_views():
    pending_event = {
        **SAMPLE_EVENTS[0],
        "id": 99,
        "name": "Pending AI Title and Summary",
        "summary": None,
        "status": "open",
    }
    with _patch_fixtures(
        events=[SAMPLE_EVENTS[0], pending_event, SAMPLE_EVENTS[1]],
        events_for_date=[SAMPLE_EVENTS[0], pending_event],
    ):
        at = AppTest.from_file("ui/app.py", default_timeout=15)
        at.run()
        assert not at.exception

        # Briefings -> Events must hide placeholder event
        at.segmented_control(key="briefing_view_mode").set_value("Events").run()
        assert not at.exception
        brief_html = "\n".join(m.value for m in at.markdown)
        assert "Pending AI Title and Summary" not in brief_html
        assert "Semiconductor export controls expanded" in brief_html

        # Events page must hide placeholder event and exclude it from counts
        at.button(key="nav_events").click().run()
        assert not at.exception
        ev_html = "\n".join(m.value for m in at.markdown)
        assert "Pending AI Title and Summary" not in ev_html
        assert "1 open · 1 closed" in ev_html
        assert "Semiconductor export controls expanded" in ev_html


def test_pipeline_trend_charts_pick_latest_20_runs_in_sorted_order():
    import random

    from ui.views.pipeline import _build_trend_charts, _ordered_recent_runs

    all_runs = []
    for i in range(1, 26):
        day = f"2026-11-{i:02d}T06:00:00+00:00"
        # Vary stage count across runs to reproduce the Vega-Lite shuffling scenario
        stage_count = 1 + (i % 6)
        stage_names = ["ingest", "enrich", "cluster", "describe", "assemble", "synthesize"][:stage_count]
        all_runs.append(
            {
                "run_id": i,
                "status": "success",
                "started_at": day,
                "prompt_tokens": 1000 + i * 10,
                "completion_tokens": 200 + i,
                "total_tokens": 1200 + i * 11,
                "articles_collected": 100 + i,
                "articles_kept": 60 + i,
                "articles_dropped": 40,
                "articles_scored": 60 + i,
                "models_usage": {"gemini-3.5-flash": 2},
                "synthesis_model": "gemini-4-hydrogen",
                "stages": [
                    {"stage_name": name, "duration_ms": 1000 * (idx + 1)}
                    for idx, name in enumerate(stage_names)
                ],
            }
        )

    shuffled = list(all_runs)
    random.Random(42).shuffle(shuffled)

    recent = _ordered_recent_runs(shuffled, max_runs=20)
    assert [r["run_id"] for r in recent] == list(range(6, 26))

    charts = _build_trend_charts(shuffled, "ink")
    expected_labels = [f"#{i}" for i in range(6, 26)]
    for key in ("tokens", "duration", "yield"):
        spec = charts[key].to_dict()
        assert spec["encoding"]["x"]["sort"] == expected_labels
    assert charts["yield"].to_dict()["encoding"]["order"]["field"] == "seq"


def test_persistent_top_bar_branding_tracks_page_and_group_across_themes():
    with _patch_fixtures():
        for theme_override in ("ink", "paper"):
            at = AppTest.from_file("ui/app.py", default_timeout=15)
            at.session_state["_theme_override"] = theme_override
            at.run()
            assert not at.exception
            html = "\n".join(m.value for m in at.markdown)
            assert "<svg " not in html
            assert "<img " not in html
            assert "sidebar-mark" not in html
            assert 'content: "ISOLATE";' in html
            assert 'content: "Intelligence Desk  ·  Briefings";' in html
            assert 'content: "Desk  /  Briefings";' in html

            at.button(key="nav_events").click().run()
            assert not at.exception
            ev_html = "\n".join(m.value for m in at.markdown)
            assert 'content: "Intelligence Desk  ·  Events";' in ev_html
            assert 'content: "Desk  /  Events";' in ev_html

            at.button(key="nav_pipeline").click().run()
            assert not at.exception
            pipe_html = "\n".join(m.value for m in at.markdown)
            assert 'content: "Intelligence Desk  ·  Pipeline";' in pipe_html
            assert 'content: "Operations  /  Pipeline";' in pipe_html
