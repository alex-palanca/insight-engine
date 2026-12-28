from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any

import streamlit as st
from sqlalchemy import func, text
from sqlalchemy.orm import selectinload

from config import env_ini
from storage.s3_client import S3Storage
from ui.formatting import PENDING_EVENT_NAME, is_pending_event
from utils.text_utils import build_link_label

logger = logging.getLogger(__name__)

PIPELINE_STAGE_ORDER = [
    "ingest",
    "enrich",
    "cluster",
    "describe",
    "assemble",
    "synthesize",
]

__all__ = [
    "PIPELINE_STAGE_ORDER",
    "briefing_loader",
    "build_link_label",
    "clear_all_caches",
    "ensure_environment",
    "get_active_environment",
    "get_briefing_date",
    "get_briefing_files",
    "get_cloud",
    "get_db_service",
    "get_discarded_articles",
    "get_edition_articles",
    "get_event_stats_for_date",
    "get_events",
    "get_events_for_date",
    "get_live_events",
    "get_markdown_report",
    "get_pipeline_runs",
    "get_raw_articles",
    "get_signals",
    "get_sources",
    "get_system_health",
    "search_briefings",
]


def ensure_environment() -> str:
    """Load local .env.{APP_ENV|prod} only if required vars aren't already resolved."""
    db_url = env_ini.get_env_var("DATABASE_URL")
    bucket = env_ini.get_env_var("AWS_BUCKET_NAME")
    if db_url and bucket:
        return (os.getenv("APP_ENV") or "prod").lower()

    target_env = (os.getenv("APP_ENV") or "prod").lower()
    if target_env not in {"dev", "prod"}:
        target_env = "prod"
    try:
        return env_ini.load_environment(target_env)
    except Exception:
        logger.debug("Optional local .env.%s load skipped.", target_env, exc_info=True)
        return target_env


def get_active_environment() -> str:
    """Return active environment label ('prod' or 'dev')."""
    return (os.getenv("APP_ENV") or "prod").lower()


@st.cache_resource(show_spinner=False)
def get_cloud() -> S3Storage | None:
    """Lazily initialize and cache the S3 storage client."""
    ensure_environment()
    if not env_ini.get_env_var("AWS_BUCKET_NAME"):
        logger.warning("AWS_BUCKET_NAME is not configured; object storage unavailable.")
        return None
    try:
        return S3Storage()
    except Exception:
        logger.exception("Object storage initialization failed.")
        return None


@st.cache_resource(show_spinner=False)
def get_db_service():
    """Lazily initialize and cache the PostgreSQL database service."""
    ensure_environment()
    if not env_ini.get_env_var("DATABASE_URL"):
        logger.warning("DATABASE_URL is not configured; database unavailable.")
        return None
    try:
        from storage.db_service import NeonDatabaseService

        return NeonDatabaseService()
    except Exception:
        logger.exception("Database connection failed.")
        return None


def clear_all_caches() -> None:
    """Clear all cached UI data queries."""
    st.cache_data.clear()


def _is_missing_s3_key(exc: Exception) -> bool:
    """Detect S3 NoSuchKey/404 errors without relying solely on botocore imports."""
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        code = str(response.get("Error", {}).get("Code", ""))
        status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in {"NoSuchKey", "404", "NotFound"} or status == 404:
            return True
    name = type(exc).__name__
    return name in {"NoSuchKey", "FileNotFoundError"}


def _serialize_article_row(article) -> dict[str, Any]:
    """Serialize an ORM Article row (with eager-loaded source/event) to a plain dict."""
    source_name = article.source.name if article.source else None
    source_category = article.source.category if article.source else None
    source_tier = article.source.tier if article.source else None
    raw_event_name = article.event.name if getattr(article, "event", None) else None
    event_name = None if is_pending_event(raw_event_name) else raw_event_name
    return {
        "id": article.id,
        "title": article.title,
        "link": article.link,
        "url": article.link,
        "label": build_link_label(article.link, source_name),
        "published": article.published.isoformat() if article.published else None,
        "collected_at": article.collected_at.isoformat() if article.collected_at else None,
        "attached_at": article.attached_at.isoformat() if article.attached_at else None,
        "enriched_at": article.enriched_at.isoformat() if article.enriched_at else None,
        "source": source_name or "Unknown source",
        "category": source_category or "",
        "tier": source_tier,
        "ai_summary": article.ai_summary,
        "raw_summary": article.raw_summary,
        "score": article.score,
        "metrics": article.metrics or {},
        "justification": article.justification,
        "article_read": bool(article.article_read) if article.article_read is not None else False,
        "ai_model": article.ai_model,
        "article_tags": article.article_tags or [],
        "event_id": article.event_id,
        "event_name": event_name,
    }


def _dt_sort_key(value: datetime | None) -> datetime:
    """Normalize naive/aware datetimes to UTC-aware values for safe sorting."""
    if value is None:
        return datetime.min.replace(tzinfo=UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _build_event_timeline(row) -> list[dict[str, Any]]:
    """Build exact creation + EventUpdate round timeline for an ORM Event row."""
    creation_articles = [a for a in row.articles if a.attached_at is None]
    articles_by_id = {a.id: a for a in row.articles}
    seen_source_ids = {a.source_id for a in creation_articles}

    timeline: list[dict[str, Any]] = [
        {
            "type": "created",
            "timestamp": row.first_seen_at.isoformat() if row.first_seen_at else None,
            "delta_text": None,
            "material_change": True,
            "articles_added": len(creation_articles),
            "sources_added": len(seen_source_ids),
            "source_names": sorted({a.source.name for a in creation_articles if a.source}),
        }
    ]

    for update in sorted(row.updates, key=lambda u: _dt_sort_key(u.created_at)):
        round_articles = [
            articles_by_id[aid] for aid in (update.article_ids or []) if aid in articles_by_id
        ]
        round_source_ids = {a.source_id for a in round_articles}
        new_source_ids = round_source_ids - seen_source_ids
        seen_source_ids |= round_source_ids

        timeline.append(
            {
                "type": "update",
                "timestamp": update.created_at.isoformat() if update.created_at else None,
                "delta_text": update.delta_text,
                "material_change": update.material_change,
                "articles_added": len(round_articles),
                "sources_added": len(new_source_ids),
                "source_names": sorted(
                    {
                        a.source.name
                        for a in round_articles
                        if a.source_id in new_source_ids and a.source
                    }
                ),
            }
        )

    return timeline


@st.cache_data(ttl=120, show_spinner=False)
def get_system_health() -> dict[str, Any]:
    """Check real connectivity for PostgreSQL, S3, and latest pipeline telemetry run."""
    env_name = ensure_environment()
    db_ok = False
    s3_ok = False
    last_run_id = None
    last_run_status = None
    last_run_at = None

    db_service = get_db_service()
    if db_service:
        try:
            with db_service._SessionMarker() as session:
                session.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            logger.warning("Database health check failed.", exc_info=True)

    if db_ok and db_service:
        try:
            from telemetry.recorder import PipelineRun

            with db_service._SessionMarker() as session:
                latest = (
                    session.query(PipelineRun)
                    .order_by(PipelineRun.started_at.desc())
                    .first()
                )
                if latest:
                    last_run_id = latest.run_id
                    last_run_status = latest.status
                    last_run_at = (
                        latest.finished_at.isoformat()
                        if latest.finished_at
                        else (latest.started_at.isoformat() if latest.started_at else None)
                    )
        except Exception:
            logger.debug("Telemetry table check skipped or unavailable.", exc_info=True)

    cloud = get_cloud()
    if cloud:
        try:
            cloud.list_files("briefings")
            s3_ok = True
        except Exception:
            logger.warning("Object storage health check failed.", exc_info=True)

    return {
        "db_ok": db_ok,
        "s3_ok": s3_ok,
        "environment": env_name,
        "last_run_id": last_run_id,
        "last_run_status": last_run_status,
        "last_run_at": last_run_at,
        "checked_at": datetime.now(tz=UTC).isoformat(),
    }


@st.cache_data(ttl=600, show_spinner=False)
def get_events() -> list[dict[str, Any]]:
    """Fetch all events (open and closed) with eager-loaded articles, sources, and updates."""
    db_service = get_db_service()
    if not db_service:
        return []

    from storage.db_service import Article, Event

    with db_service._SessionMarker() as session:
        try:
            rows = (
                session.query(Event)
                .options(
                    selectinload(Event.articles).selectinload(Article.source),
                    selectinload(Event.updates),
                )
                .filter(Event.name != PENDING_EVENT_NAME)
                .order_by(Event.source_count.desc(), Event.last_updated_at.desc())
                .all()
            )
            result: list[dict[str, Any]] = []
            for row in rows:
                if is_pending_event(row.name):
                    continue
                attached_articles = sorted(
                    [_serialize_article_row(a) for a in row.articles],
                    key=lambda a: (a.get("score") is not None, a.get("score") or 0),
                    reverse=True,
                )
                article_links = [
                    {"url": a["url"], "label": a["label"]}
                    for a in attached_articles
                    if a.get("url")
                ]
                timeline = _build_event_timeline(row)
                latest_update = timeline[-1]

                result.append(
                    {
                        "id": row.id,
                        "name": row.name,
                        "summary": row.summary,
                        "event_type": row.event_type,
                        "domains": row.domains or [],
                        "entities": row.entities or [],
                        "status": row.status,
                        "merged_into_id": row.merged_into_id,
                        "article_count": row.article_count,
                        "source_count": row.source_count,
                        "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
                        "last_updated_at": row.last_updated_at.isoformat() if row.last_updated_at else None,
                        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
                        "delta_text": latest_update.get("delta_text"),
                        "latest_material_change": latest_update.get("material_change"),
                        "timeline": timeline,
                        "article_links": article_links,
                        "articles": attached_articles,
                    }
                )
            return result
        except Exception:
            logger.exception("Failed to load events.")
            return []


@st.cache_data(ttl=600, show_spinner=False)
def get_live_events() -> list[dict[str, Any]]:
    """Open events only, most recently active first."""
    events = [e for e in get_events() if e.get("status") == "open"]
    return sorted(events, key=lambda e: e.get("last_updated_at") or "", reverse=True)


@st.cache_data(ttl=600, show_spinner=False)
def get_events_for_date(date_str: str) -> list[dict[str, Any]]:
    """Fetch open events touched on date_str with briefing-compatible classification."""
    db_service = get_db_service()
    if not db_service or not date_str:
        return []

    from storage.db_service import Article, Event, _day_bounds

    try:
        start, end = _day_bounds(date_str)
    except ValueError:
        logger.warning("Invalid date string passed to get_events_for_date: %s", date_str)
        return []

    with db_service._SessionMarker() as session:
        try:
            rows = (
                session.query(Event)
                .options(
                    selectinload(Event.articles).selectinload(Article.source),
                    selectinload(Event.updates),
                )
                .filter(Event.status == "open")
                .filter(Event.name != PENDING_EVENT_NAME)
                .filter(Event.articles.any(Article.collected_at.between(start, end)))
                .order_by(Event.last_updated_at.desc())
                .all()
            )
            result: list[dict[str, Any]] = []
            for row in rows:
                if is_pending_event(row.name):
                    continue
                sorted_updates = sorted(
                    row.updates,
                    key=lambda u: _dt_sort_key(u.created_at),
                )
                latest = sorted_updates[-1] if sorted_updates else None
                is_new = (
                    row.first_seen_at is not None
                    and row.first_seen_at == row.last_updated_at
                )
                material_change = latest.material_change if latest else None

                if is_new:
                    classification = "new"
                elif material_change is False:
                    classification = "unchanged"
                else:
                    classification = "developing"

                attached_articles = sorted(
                    [_serialize_article_row(a) for a in row.articles],
                    key=lambda a: (a.get("score") is not None, a.get("score") or 0),
                    reverse=True,
                )
                article_links = [
                    {"url": a["url"], "label": a["label"]}
                    for a in attached_articles
                    if a.get("url")
                ]
                timeline = _build_event_timeline(row)

                result.append(
                    {
                        "id": row.id,
                        "name": row.name,
                        "summary": row.summary,
                        "event_type": row.event_type,
                        "domains": row.domains or [],
                        "entities": row.entities or [],
                        "status": row.status,
                        "article_count": row.article_count,
                        "source_count": row.source_count,
                        "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
                        "last_updated_at": row.last_updated_at.isoformat() if row.last_updated_at else None,
                        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
                        "delta_text": latest.delta_text if latest else None,
                        "material_change": material_change,
                        "latest_material_change": material_change,
                        "classification": classification,
                        "timeline": timeline,
                        "article_links": article_links,
                        "articles": attached_articles,
                    }
                )
            return result
        except Exception:
            logger.exception("Failed to load events for date %s.", date_str)
            return []


@st.cache_data(ttl=600, show_spinner=False)
def get_event_stats_for_date(date_str: str) -> tuple[int | None, int | None]:
    """Return (new_count, developing_count) for open events touched on date_str."""
    db_service = get_db_service()
    if not db_service:
        return None, None

    events = get_events_for_date(date_str)
    new_count = sum(1 for e in events if e.get("classification") == "new")
    return new_count, len(events) - new_count


@st.cache_data(ttl=1800, show_spinner=False)
def get_sources() -> list[dict[str, Any]]:
    """Fetch all sources merged with aggregated Article activity statistics."""
    db_service = get_db_service()
    if not db_service:
        return []

    from storage.db_service import Article, Source

    cutoff_7d = (datetime.now(tz=UTC) - timedelta(days=7)).replace(tzinfo=None)

    with db_service._SessionMarker() as session:
        try:
            source_rows = (
                session.query(Source)
                .order_by(Source.category.asc(), Source.name.asc())
                .all()
            )
            stats_rows = (
                session.query(
                    Article.source_id.label("source_id"),
                    func.count(Article.id).label("total_count"),
                    func.count(Article.id)
                    .filter(Article.collected_at >= cutoff_7d)
                    .label("recent_7d_count"),
                    func.avg(Article.score).label("avg_score"),
                    func.count(Article.id)
                    .filter(Article.article_read.is_(True))
                    .label("scraped_count"),
                    func.max(Article.collected_at).label("last_collected_at"),
                )
                .group_by(Article.source_id)
                .all()
            )
            stats_by_source = {row.source_id: row for row in stats_rows}

            result: list[dict[str, Any]] = []
            for row in source_rows:
                stat = stats_by_source.get(row.id)
                total = int(stat.total_count) if stat and stat.total_count else 0
                recent_7d = int(stat.recent_7d_count) if stat and stat.recent_7d_count else 0
                avg_score = round(float(stat.avg_score), 1) if stat and stat.avg_score is not None else None
                scraped = int(stat.scraped_count) if stat and stat.scraped_count else 0
                scrape_rate = round((scraped / total) * 100, 1) if total > 0 else None
                last_collected = (
                    stat.last_collected_at.isoformat()
                    if stat and stat.last_collected_at
                    else None
                )

                result.append(
                    {
                        "id": row.id,
                        "name": row.name,
                        "category": row.category,
                        "tier": row.tier,
                        "region": row.region,
                        "source_tags": row.source_tags or [],
                        "url": row.url,
                        "link_label": build_link_label(row.url, row.name),
                        "article_count": total,
                        "recent_7d_count": recent_7d,
                        "avg_score": avg_score,
                        "scraped_count": scraped,
                        "scrape_rate": scrape_rate,
                        "last_collected_at": last_collected,
                    }
                )
            return result
        except Exception:
            logger.exception("Failed to load sources.")
            return []


@st.cache_data(ttl=600, show_spinner=False)
def get_briefing_files() -> list[str]:
    """List available markdown briefing keys from object storage, newest first."""
    cloud = get_cloud()
    if not cloud:
        return []
    try:
        files = cloud.list_files("briefings")
        md_files = [f for f in files if isinstance(f, str) and f.endswith(".md")]
        return sorted(md_files, reverse=True)
    except Exception:
        logger.exception("Failed to list briefing files.")
        return []


@st.cache_data(ttl=3600, show_spinner=False)
def briefing_loader(key: str) -> str | None:
    """Fetch and cache a briefing markdown file by S3 key."""
    cloud = get_cloud()
    if not cloud or not key:
        return None
    try:
        return cloud.get_file_content(key)
    except Exception:
        logger.exception("Failed to load briefing %s.", key)
        return None


def get_briefing_date(key: str) -> str:
    """Extract YYYY-MM-DD from a briefing object key."""
    filename = key.split("/")[-1]
    return filename.replace("IB_", "").replace(".md", "")


def search_briefings(query: str, max_editions: int = 14) -> list[dict[str, Any]]:
    """Search across recent cached briefing markdown files for all query terms."""
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return []

    files = get_briefing_files()
    matches: list[dict[str, Any]] = []
    for key in files[:max_editions]:
        content = briefing_loader(key) or ""
        if not content:
            continue
        lower = content.lower()
        if not all(w in lower for w in words):
            continue

        matches_count = sum(lower.count(w) for w in words)
        first_pos = min(lower.find(w) for w in words)
        start = max(0, first_pos - 60)
        end = min(len(content), first_pos + 140)
        snippet = " ".join(content[start:end].replace("#", "").replace("*", "").split())
        if start > 0:
            snippet = "…" + snippet
        if end < len(content):
            snippet = snippet + "…"

        matches.append(
            {
                "key": key,
                "date": get_briefing_date(key),
                "matches_count": matches_count,
                "snippet": snippet,
            }
        )
    return matches


@st.cache_data(ttl=3600, show_spinner=False)
def get_markdown_report(date: str) -> str | None:
    """Fetch the intermediate markdown context for a specific date."""
    cloud = get_cloud()
    if not cloud or not date:
        return None
    try:
        return cloud.get_file_content(f"markdown/{date}.md")
    except Exception as exc:
        if _is_missing_s3_key(exc):
            return None
        logger.exception("Failed to fetch markdown for %s.", date)
        return None


@st.cache_data(ttl=600, show_spinner=False)
def get_raw_articles(date: str) -> list[dict[str, Any]]:
    """Fetch and parse archived article JSON for a specific date from S3."""
    cloud = get_cloud()
    if not cloud or not date:
        return []
    try:
        content = cloud.get_file_content(S3Storage.article_key(date))
        parsed = json.loads(content)
        return parsed if isinstance(parsed, list) else []
    except Exception as exc:
        if _is_missing_s3_key(exc):
            return []
        logger.exception("Failed to fetch article JSON for %s.", date)
        return []


@st.cache_data(ttl=600, show_spinner=False)
def get_edition_articles(date_str: str) -> tuple[list[dict[str, Any]], str]:
    """Load edition articles from PostgreSQL first, falling back to S3 JSON archive."""
    db_service = get_db_service()
    if db_service and date_str:
        from storage.db_service import Article, _day_bounds

        try:
            start, end = _day_bounds(date_str)
            with db_service._SessionMarker() as session:
                rows = (
                    session.query(Article)
                    .options(
                        selectinload(Article.source),
                        selectinload(Article.event),
                    )
                    .filter(Article.collected_at.between(start, end))
                    .order_by(Article.score.desc().nullslast(), Article.collected_at.desc())
                    .all()
                )
                if rows:
                    return [_serialize_article_row(r) for r in rows], "database"
        except Exception:
            logger.warning("DB article lookup failed for %s; falling back to S3.", date_str, exc_info=True)

    archived = get_raw_articles(date_str)
    if archived:
        return archived, "storage"
    return [], "none"


@st.cache_data(ttl=600, show_spinner=False)
def get_discarded_articles(date_str: str) -> list[dict[str, Any]]:
    """Fetch LLM-filtered discarded articles for a date from S3; returns [] when absent."""
    cloud = get_cloud()
    if not cloud or not date_str:
        return []
    try:
        content = cloud.get_file_content(S3Storage.discarded_article_key(date_str))
        parsed = json.loads(content)
        return parsed if isinstance(parsed, list) else []
    except Exception as exc:
        if _is_missing_s3_key(exc):
            return []
        logger.warning("Failed to fetch discarded articles for %s.", date_str, exc_info=True)
        return []


@st.cache_data(ttl=600, show_spinner=False)
def get_signals(days: int | None = 7, limit: int = 500) -> list[dict[str, Any]]:
    """Query enriched/collected articles across dates from PostgreSQL."""
    db_service = get_db_service()
    if not db_service:
        return []

    from storage.db_service import Article

    with db_service._SessionMarker() as session:
        try:
            query = session.query(Article).options(
                selectinload(Article.source),
                selectinload(Article.event),
            )
            if days is not None and days > 0:
                cutoff = (datetime.now(tz=UTC) - timedelta(days=days)).replace(tzinfo=None)
                query = query.filter(Article.collected_at >= cutoff)
            rows = (
                query.order_by(Article.score.desc().nullslast(), Article.collected_at.desc())
                .limit(limit)
                .all()
            )
            return [_serialize_article_row(r) for r in rows]
        except Exception:
            logger.exception("Failed to load cross-date signals.")
            return []


def _stage_sort_key(stage_name: str) -> tuple[int, str]:
    try:
        return (PIPELINE_STAGE_ORDER.index(stage_name), stage_name)
    except ValueError:
        return (len(PIPELINE_STAGE_ORDER), stage_name)


def _compute_duration_ms(metrics: dict, started_at, finished_at) -> int | None:
    raw = metrics.get("duration_ms")
    if isinstance(raw, (int, float)) and raw >= 0:
        return int(raw)
    if started_at and finished_at:
        start = started_at if started_at.tzinfo else started_at.replace(tzinfo=UTC)
        end = finished_at if finished_at.tzinfo else finished_at.replace(tzinfo=UTC)
        delta_ms = int((end - start).total_seconds() * 1000)
        return max(0, delta_ms)
    return None


@st.cache_data(ttl=120, show_spinner=False)
def get_pipeline_runs(limit: int = 30) -> list[dict[str, Any]]:
    """Fetch recent pipeline runs and their ordered stage telemetry from PostgreSQL."""
    db_service = get_db_service()
    if not db_service:
        return []

    from telemetry.recorder import PipelineRun, StageRun

    with db_service._SessionMarker() as session:
        try:
            run_rows = (
                session.query(PipelineRun)
                .order_by(PipelineRun.started_at.desc(), PipelineRun.run_id.desc())
                .limit(limit)
                .all()
            )
            if not run_rows:
                return []

            run_ids = [r.run_id for r in run_rows]
            stage_rows = (
                session.query(StageRun)
                .filter(StageRun.run_id.in_(run_ids))
                .all()
            )
            stages_by_run: dict[int, list[dict[str, Any]]] = {rid: [] for rid in run_ids}
            for s in stage_rows:
                s_metrics = s.metrics if isinstance(s.metrics, dict) else {}
                stages_by_run.setdefault(s.run_id, []).append(
                    {
                        "run_id": s.run_id,
                        "stage_name": s.stage_name,
                        "status": s.status,
                        "started_at": s.started_at.isoformat() if s.started_at else None,
                        "finished_at": s.finished_at.isoformat() if s.finished_at else None,
                        "duration_ms": _compute_duration_ms(s_metrics, s.started_at, s.finished_at),
                        "metrics": s_metrics,
                        "error_type": s_metrics.get("error_type"),
                    }
                )

            result: list[dict[str, Any]] = []
            for run in run_rows:
                r_metrics = run.metrics if isinstance(run.metrics, dict) else {}
                ordered_stages = sorted(
                    stages_by_run.get(run.run_id, []),
                    key=lambda item: _stage_sort_key(item["stage_name"]),
                )
                stage_map = {s["stage_name"]: s["metrics"] for s in ordered_stages}
                ingest_m = stage_map.get("ingest", {})
                enrich_m = stage_map.get("enrich", {})
                cluster_m = stage_map.get("cluster", {})
                synth_m = stage_map.get("synthesize", {})

                total_duration = sum(
                    s["duration_ms"] for s in ordered_stages if s["duration_ms"] is not None
                )
                if not total_duration:
                    total_duration = _compute_duration_ms({}, run.started_at, run.finished_at) or 0

                enrich_prompt_tok = int(enrich_m.get("prompt_tokens") or 0)
                enrich_comp_tok = int(enrich_m.get("completion_tokens") or 0)
                enrich_total_tok = int(enrich_m.get("total_tokens") or (enrich_prompt_tok + enrich_comp_tok))

                synth_prompt_tok = int(synth_m.get("prompt_tokens") or 0)
                synth_comp_tok = int(synth_m.get("completion_tokens") or 0)
                synth_total_tok = int(synth_m.get("tokens_used") or (synth_prompt_tok + synth_comp_tok))

                models_usage = enrich_m.get("models_usage") if isinstance(enrich_m.get("models_usage"), dict) else {}

                result.append(
                    {
                        "run_id": run.run_id,
                        "version": run.version,
                        "status": run.status,
                        "started_at": run.started_at.isoformat() if run.started_at else None,
                        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                        "metrics": r_metrics,
                        "stages": ordered_stages,
                        "total_duration_ms": total_duration,
                        "prompt_tokens": enrich_prompt_tok + synth_prompt_tok,
                        "completion_tokens": enrich_comp_tok + synth_comp_tok,
                        "total_tokens": enrich_total_tok + synth_total_tok,
                        "articles_collected": ingest_m.get("articles_collected"),
                        "articles_kept": ingest_m.get("kept_articles"),
                        "articles_dropped": ingest_m.get("dropped_articles"),
                        "articles_scored": enrich_m.get("articles_scored"),
                        "scrape_success_rate": enrich_m.get("scrape_success_rate"),
                        "events_created": cluster_m.get("events_created"),
                        "matched_articles": cluster_m.get("matched_articles"),
                        "models_used": enrich_m.get("models_used") or [],
                        "models_usage": models_usage,
                        "synthesis_model": synth_m.get("model"),
                    }
                )
            return result
        except Exception:
            logger.warning("Failed to load pipeline telemetry runs.", exc_info=True)
            return []
