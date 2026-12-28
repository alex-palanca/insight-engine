from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from ui import services


class _SessionCtx:
    def __init__(self, session):
        self._session = session

    def __enter__(self):
        return self._session

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeQuery:
    def __init__(self, rows):
        self._rows = rows

    def options(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def group_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None


class _FakeSession:
    def __init__(self, model_map, execute_error=None):
        self._model_map = model_map
        self._execute_error = execute_error

    def query(self, *entities):
        if len(entities) == 1 and entities[0] in self._model_map:
            return _FakeQuery(self._model_map[entities[0]])
        # Aggregation query (multiple columns)
        return _FakeQuery(self._model_map.get("__agg__", []))

    def execute(self, stmt):
        if self._execute_error:
            raise self._execute_error
        return 1


class _FakeDB:
    def __init__(self, session):
        self._SessionMarker = lambda: _SessionCtx(session)


class _MissingKeyError(Exception):
    def __init__(self):
        self.response = {"Error": {"Code": "NoSuchKey"}, "ResponseMetadata": {"HTTPStatusCode": 404}}


class _FakeCloud:
    def __init__(self, files=None, contents=None, error_keys=None):
        self._files = files or []
        self._contents = contents or {}
        self._error_keys = error_keys or {}

    def list_files(self, prefix):
        return list(self._files)

    def get_file_content(self, key):
        if key in self._error_keys:
            raise self._error_keys[key]
        return self._contents[key]


@pytest.fixture(autouse=True)
def clear_ui_cache():
    services.clear_all_caches()
    yield
    services.clear_all_caches()


def test_get_events_includes_lifecycle_material_change_and_articles(monkeypatch):
    from storage.db_service import Event

    src_a = SimpleNamespace(name="Reuters", category="geopolitics", tier="1")
    src_b = SimpleNamespace(name="Financial Times", category="economics", tier="1")
    art1 = SimpleNamespace(
        id=1,
        title="Initial report",
        link="https://reuters.com/world/a",
        published=datetime(2026, 11, 17, 9, 0),
        collected_at=datetime(2026, 11, 17, 10, 0),
        attached_at=None,
        enriched_at=datetime(2026, 11, 17, 10, 30),
        source_id=1,
        source=src_a,
        event_id=10,
        event=None,
        ai_summary="Summary 1",
        raw_summary="Raw 1",
        score=78,
        metrics={"immediacy": 16},
        justification="High immediacy",
        article_read=True,
        ai_model="gemini-3.5-flash",
        article_tags=["policy"],
    )
    art2 = SimpleNamespace(
        id=2,
        title="Follow-up filing",
        link="https://ft.com/content/b",
        published=datetime(2026, 11, 18, 11, 0),
        collected_at=datetime(2026, 11, 18, 12, 0),
        attached_at=datetime(2026, 11, 18, 12, 5),
        enriched_at=datetime(2026, 11, 18, 12, 10),
        source_id=2,
        source=src_b,
        event_id=10,
        event=None,
        ai_summary="Summary 2",
        raw_summary="Raw 2",
        score=91,
        metrics={"immediacy": 19},
        justification="Major shift",
        article_read=False,
        ai_model="gemini-3.5-flash",
        article_tags=["trade"],
    )
    upd = SimpleNamespace(
        created_at=datetime(2026, 11, 18, 12, 15),
        delta_text="Second ministry joined the sanctions package.",
        material_change=True,
        article_ids=[2],
    )
    ev = SimpleNamespace(
        id=10,
        name="Trade controls expand",
        summary="Full canonical event summary.",
        event_type="policy_change",
        domains=["Geopolitics", "Economics / Markets"],
        entities=[{"name": "united_states", "type": "country"}],
        status="open",
        merged_into_id=None,
        article_count=2,
        source_count=2,
        first_seen_at=datetime(2026, 11, 17, 9, 0),
        last_updated_at=datetime(2026, 11, 18, 12, 15),
        closed_at=None,
        articles=[art1, art2],
        updates=[upd],
    )

    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_FakeSession({Event: [ev]})))
    events = services.get_events()

    assert len(events) == 1
    e = events[0]
    assert e["event_type"] == "policy_change"
    assert e["latest_material_change"] is True
    assert e["delta_text"] == "Second ministry joined the sanctions package."
    # Articles sorted by score descending
    assert [a["score"] for a in e["articles"]] == [91, 78]
    assert len(e["timeline"]) == 2
    assert e["timeline"][1]["material_change"] is True
    assert e["timeline"][1]["source_names"] == ["Financial Times"]


def test_get_edition_articles_db_hit_and_s3_fallback(monkeypatch):
    from storage.db_service import Article

    src = SimpleNamespace(name="AP News", category="world", tier="1")
    art = SimpleNamespace(
        id=7,
        title="DB Article",
        link="https://apnews.com/story",
        published=datetime(2026, 11, 18, 8, 0),
        collected_at=datetime(2026, 11, 18, 9, 0),
        attached_at=None,
        enriched_at=datetime(2026, 11, 18, 9, 5),
        source_id=1,
        source=src,
        event_id=None,
        event=None,
        ai_summary="AI summary",
        raw_summary="Raw",
        score=82,
        metrics={"immediacy": 17},
        justification="Why",
        article_read=True,
        ai_model="gemini-3.5-flash",
        article_tags=["world"],
    )
    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_FakeSession({Article: [art]})))
    monkeypatch.setattr(services, "get_cloud", lambda: _FakeCloud())

    rows, origin = services.get_edition_articles("2026-11-18")
    assert origin == "database"
    assert rows[0]["title"] == "DB Article"

    # Now DB returns empty -> falls back to S3
    services.clear_all_caches()
    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_FakeSession({Article: []})))
    monkeypatch.setattr(
        services,
        "get_cloud",
        lambda: _FakeCloud(contents={"articles/2026-11-18.json": '[{"title": "S3 Article", "score": 65}]'}),
    )
    rows, origin = services.get_edition_articles("2026-11-18")
    assert origin == "storage"
    assert rows[0]["title"] == "S3 Article"


def test_get_discarded_articles_handles_missing_key_quietly(monkeypatch):
    cloud = _FakeCloud(
        contents={"discarded_articles/2026-11-18.json": '[{"title": "Book list", "relevance_probability": 0.12}]'},
        error_keys={"discarded_articles/2026-10-01.json": _MissingKeyError()},
    )
    monkeypatch.setattr(services, "get_cloud", lambda: cloud)

    found = services.get_discarded_articles("2026-11-18")
    assert len(found) == 1
    assert found[0]["title"] == "Book list"

    missing = services.get_discarded_articles("2026-10-01")
    assert missing == []


def test_get_sources_merges_article_aggregates(monkeypatch):
    from storage.db_service import Source

    src = SimpleNamespace(
        id=1,
        name="Reuters",
        category="world",
        tier="1",
        region="global",
        source_tags=["wire_service"],
        url="https://reuters.com/rss",
    )
    agg = SimpleNamespace(
        source_id=1,
        total_count=20,
        recent_7d_count=8,
        avg_score=74.36,
        scraped_count=15,
        last_collected_at=datetime(2026, 11, 18, 12, 0),
    )
    monkeypatch.setattr(
        services,
        "get_db_service",
        lambda: _FakeDB(_FakeSession({Source: [src], "__agg__": [agg]})),
    )

    result = services.get_sources()
    assert len(result) == 1
    assert result[0]["article_count"] == 20
    assert result[0]["recent_7d_count"] == 8
    assert result[0]["avg_score"] == 74.4
    assert result[0]["scrape_rate"] == 75.0


def test_get_pipeline_runs_orders_stages_and_computes_totals(monkeypatch):
    from telemetry.recorder import PipelineRun, StageRun

    run = SimpleNamespace(
        run_id=42,
        version="v1",
        status="success",
        started_at=datetime(2026, 11, 18, 6, 0, tzinfo=UTC),
        finished_at=datetime(2026, 11, 18, 6, 5, tzinfo=UTC),
        metrics={"completed_stages": ["ingest", "enrich", "synthesize"]},
    )
    s_synth = SimpleNamespace(
        run_id=42,
        stage_name="synthesize",
        status="success",
        started_at=datetime(2026, 11, 18, 6, 4, tzinfo=UTC),
        finished_at=datetime(2026, 11, 18, 6, 5, tzinfo=UTC),
        metrics={"duration_ms": 60000, "model": "gemini-4-hydrogen", "prompt_tokens": 5000, "completion_tokens": 1200, "tokens_used": 6200},
    )
    s_ingest = SimpleNamespace(
        run_id=42,
        stage_name="ingest",
        status="success",
        started_at=datetime(2026, 11, 18, 6, 0, tzinfo=UTC),
        finished_at=datetime(2026, 11, 18, 6, 1, tzinfo=UTC),
        metrics={"duration_ms": 45000, "articles_collected": 120, "kept_articles": 80, "dropped_articles": 40},
    )
    s_enrich = SimpleNamespace(
        run_id=42,
        stage_name="enrich",
        status="success",
        started_at=datetime(2026, 11, 18, 6, 1, tzinfo=UTC),
        finished_at=datetime(2026, 11, 18, 6, 3, tzinfo=UTC),
        metrics={"duration_ms": 90000, "articles_scored": 79, "prompt_tokens": 10000, "completion_tokens": 3000, "total_tokens": 13000, "models_usage": {"gemini-3.5-flash": 8}},
    )
    monkeypatch.setattr(
        services,
        "get_db_service",
        lambda: _FakeDB(_FakeSession({PipelineRun: [run], StageRun: [s_synth, s_ingest, s_enrich]})),
    )

    runs = services.get_pipeline_runs()
    assert len(runs) == 1
    r = runs[0]
    assert [s["stage_name"] for s in r["stages"]] == ["ingest", "enrich", "synthesize"]
    assert r["total_duration_ms"] == 195000
    assert r["total_tokens"] == 19200
    assert r["articles_kept"] == 80
    assert r["synthesis_model"] == "gemini-4-hydrogen"


def test_get_system_health_and_graceful_missing_credentials(monkeypatch):
    monkeypatch.setattr(services, "get_db_service", lambda: None)
    monkeypatch.setattr(services, "get_cloud", lambda: None)
    monkeypatch.setattr(services, "ensure_environment", lambda: "dev")

    health = services.get_system_health()
    assert health["db_ok"] is False
    assert health["s3_ok"] is False
    assert health["environment"] == "dev"
    assert services.get_briefing_files() == []
    assert services.get_events() == []
    assert services.get_pipeline_runs() == []


def test_mixed_naive_and_aware_updates_sort_without_typeerror(monkeypatch):
    from storage.db_service import Event

    src = SimpleNamespace(name="Reuters", category="world", tier="1")
    art = SimpleNamespace(
        id=1,
        title="Update test",
        link="https://reuters.com/u",
        published=datetime(2026, 11, 18, 8, 0),
        collected_at=datetime(2026, 11, 18, 8, 30),
        attached_at=None,
        enriched_at=datetime(2026, 11, 18, 8, 45),
        source_id=1,
        source=src,
        event_id=10,
        event=None,
        ai_summary="Summary",
        raw_summary="Raw",
        score=80,
        metrics={},
        justification="Why",
        article_read=True,
        ai_model="gemini-3.5-flash",
        article_tags=[],
    )
    upd_naive = SimpleNamespace(
        created_at=datetime(2026, 11, 18, 9, 0),
        delta_text="Earlier naive update",
        material_change=False,
        article_ids=[1],
    )
    upd_aware = SimpleNamespace(
        created_at=datetime(2026, 11, 18, 11, 0, tzinfo=UTC),
        delta_text="Later aware update",
        material_change=True,
        article_ids=[1],
    )
    ev = SimpleNamespace(
        id=10,
        name="Mixed TZ event",
        summary="Summary",
        event_type="incident",
        domains=["Technology"],
        entities=[],
        status="open",
        merged_into_id=None,
        article_count=1,
        source_count=1,
        first_seen_at=None,
        last_updated_at=None,
        closed_at=None,
        articles=[art],
        updates=[upd_aware, upd_naive],
    )
    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_FakeSession({Event: [ev]})))

    events = services.get_events()
    assert [u["delta_text"] for u in events[0]["timeline"][1:]] == [
        "Earlier naive update",
        "Later aware update",
    ]

    dated = services.get_events_for_date("2026-11-18")
    # None == None must NOT classify as 'new'
    assert dated[0]["classification"] == "developing"
    assert dated[0]["delta_text"] == "Later aware update"


def test_get_pipeline_runs_recovers_when_tables_missing(monkeypatch):
    class _BrokenSession:
        def query(self, *args, **kwargs):
            raise RuntimeError("relation log_pipeline does not exist")

    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_BrokenSession()))
    assert services.get_pipeline_runs() == []


def test_get_signals_serializes_rows(monkeypatch):
    from storage.db_service import Article

    src = SimpleNamespace(name="FT", category="economics", tier="1")
    ev = SimpleNamespace(name="Rate decision")
    art = SimpleNamespace(
        id=99,
        title="Central bank holds rates",
        link="https://ft.com/rates",
        published=datetime(2026, 11, 18, 12, 0),
        collected_at=datetime(2026, 11, 18, 12, 15),
        attached_at=None,
        enriched_at=datetime(2026, 11, 18, 12, 30),
        source_id=1,
        source=src,
        event_id=5,
        event=ev,
        ai_summary="Rates unchanged.",
        raw_summary="Raw",
        score=85,
        metrics={"immediacy": 19},
        justification="Market moving",
        article_read=True,
        ai_model="gemini-3.5-flash",
        article_tags=["rates"],
    )
    monkeypatch.setattr(services, "get_db_service", lambda: _FakeDB(_FakeSession({Article: [art]})))
    signals = services.get_signals(days=7, limit=50)
    assert len(signals) == 1
    assert signals[0]["event_name"] == "Rate decision"
    assert signals[0]["score"] == 85


def test_search_briefings_matches_and_builds_snippets(monkeypatch):
    contents = {
        "briefings/IB_2026-11-18.md": "# Briefing\n\nUS regulators expanded export controls on lithography tools.",
        "briefings/IB_2026-11-17.md": "# Briefing\n\nCentral bank left policy rates unchanged.",
    }
    monkeypatch.setattr(services, "get_briefing_files", lambda: list(contents.keys()))
    monkeypatch.setattr(services, "briefing_loader", lambda k: contents.get(k, ""))

    hits = services.search_briefings("export controls", max_editions=10)
    assert len(hits) == 1
    assert hits[0]["date"] == "2026-11-18"
    assert hits[0]["matches_count"] == 2
    assert "lithography" in hits[0]["snippet"]

    assert services.search_briefings("") == []
    assert services.search_briefings("nonexistent_keyword") == []


def test_pending_events_excluded_from_events_and_signal_links(monkeypatch):
    from storage.db_service import Article, Event

    real_ev = SimpleNamespace(
        id=1,
        name="Real event",
        summary="Canonical summary.",
        event_type="policy_change",
        domains=["Geopolitics"],
        entities=[],
        status="open",
        merged_into_id=None,
        article_count=2,
        source_count=2,
        first_seen_at=datetime(2026, 11, 18, 9, 0),
        last_updated_at=datetime(2026, 11, 18, 12, 0),
        closed_at=None,
        articles=[],
        updates=[],
    )
    pending_ev = SimpleNamespace(
        id=2,
        name="Pending AI Title and Summary",
        summary=None,
        event_type=None,
        domains=[],
        entities=[],
        status="open",
        merged_into_id=None,
        article_count=2,
        source_count=2,
        first_seen_at=datetime(2026, 11, 18, 10, 0),
        last_updated_at=datetime(2026, 11, 18, 10, 0),
        closed_at=None,
        articles=[],
        updates=[],
    )
    src = SimpleNamespace(name="Reuters", category="world", tier="1")
    art_linked_pending = SimpleNamespace(
        id=10,
        title="Article in pending cluster",
        link="https://reuters.com/pending",
        published=datetime(2026, 11, 18, 10, 0),
        collected_at=datetime(2026, 11, 18, 10, 5),
        attached_at=None,
        enriched_at=datetime(2026, 11, 18, 10, 10),
        source_id=1,
        source=src,
        event_id=2,
        event=pending_ev,
        ai_summary="Summary",
        raw_summary="Raw",
        score=70,
        metrics={},
        justification="Why",
        article_read=True,
        ai_model="gemini-3.5-flash",
        article_tags=[],
    )
    monkeypatch.setattr(
        services,
        "get_db_service",
        lambda: _FakeDB(_FakeSession({Event: [real_ev, pending_ev], Article: [art_linked_pending]})),
    )

    events = services.get_events()
    assert [e["id"] for e in events] == [1]

    dated = services.get_events_for_date("2026-11-18")
    assert [e["id"] for e in dated] == [1]

    signals = services.get_signals(days=7, limit=10)
    assert len(signals) == 1
    assert signals[0]["event_name"] is None

