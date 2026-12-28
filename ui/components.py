from __future__ import annotations

import streamlit as st

from ui.formatting import (
    ENTITY_TYPE_SHORT,
    EVENT_STATE_LABELS,
    METRIC_LABELS,
    classify_event,
    esc,
    format_date,
    format_duration_ms,
    format_entity_name,
    format_number,
    format_relative_time,
    format_slug,
    format_timestamp,
    safe_dict,
    safe_float,
    safe_int,
    safe_list,
    safe_url,
    score_tier,
)
from ui.services import PIPELINE_STAGE_ORDER


def sync_pagination_filter(page_key: str, filter_signature: tuple) -> None:
    """Reset pagination to page 1 whenever the active filter signature changes."""
    sig_key = f"{page_key}__sig"
    if st.session_state.get(sig_key) != filter_signature:
        st.session_state[sig_key] = filter_signature
        st.session_state[page_key] = 1


def _step_page(page_key: str, target_page: int) -> None:
    st.session_state[page_key] = target_page


def render_pagination(page_key: str, clamped: int, total_pages: int) -> None:
    """Render a compact horizontal pager that stays single-row on smartphones."""
    if total_pages <= 1:
        return
    with st.container(
        horizontal=True,
        horizontal_alignment="distribute",
        vertical_alignment="center",
        gap="small",
    ):
        st.button(
            "← Prev",
            disabled=clamped <= 1,
            key=f"{page_key}_prev",
            on_click=_step_page,
            args=(page_key, clamped - 1),
        )
        st.markdown(
            f'<div class="pager-label">Page {clamped} / {total_pages}</div>',
            unsafe_allow_html=True,
        )
        st.button(
            "Next →",
            disabled=clamped >= total_pages,
            key=f"{page_key}_next",
            on_click=_step_page,
            args=(page_key, clamped + 1),
        )


def render_code_block(text: str) -> None:
    """Render theme-native, touch-scrollable preformatted text/JSON."""
    st.markdown(
        f'<pre class="editorial-code">{esc_multiline(text)}</pre>',
        unsafe_allow_html=True,
    )


def esc_multiline(text: str) -> str:
    """HTML-escape multiline text while preserving newlines and indentation."""
    import html

    return html.escape(text or "", quote=True)


def _render_inline_bar(value: float | None, suffix: str, tone_cls: str = "") -> str:
    if value is None:
        return "—"
    pct = max(0, min(100, int(round(value))))
    label = f"{value:.1f}{suffix}" if suffix == "" else f"{value:.0f}{suffix}"
    cls = f" {tone_cls}" if tone_cls else ""
    return (
        '<div class="tbl-bar">'
        f"<span>{esc(label)}</span>"
        f'<div class="tbl-bar-track"><div class="tbl-bar-fill{cls}" style="width:{pct}%"></div></div>'
        "</div>"
    )


def render_sources_table(sources: list[dict]) -> None:
    """Render a theme-native, mobile-scrollable sources registry table."""
    header_html = (
        "<thead><tr>"
        "<th>Source</th>"
        "<th>Category</th>"
        "<th>Tier</th>"
        "<th>Region</th>"
        '<th class="num">Total</th>'
        '<th class="num">7d Vol</th>'
        '<th class="num">Avg Score</th>'
        '<th class="num">Full Text</th>'
        "<th>Last Seen</th>"
        "<th>Feed</th>"
        "</tr></thead>"
    )
    rows_html = []
    for s in sources:
        name = esc(s.get("name") or "Unnamed")
        cat = esc(format_slug(s.get("category") or ""))
        tier_raw = s.get("tier")
        tier_badge = (
            f'<span class="badge {"badge-accent" if str(tier_raw) == "1" else "badge-neutral"}">T{esc(tier_raw)}</span>'
            if tier_raw
            else "—"
        )
        region = esc(format_slug(s.get("region") or "") or "—")
        total = esc(format_number(safe_int(s.get("article_count"))))
        vol_7d = esc(format_number(safe_int(s.get("recent_7d_count"))))

        avg_val = s.get("avg_score")
        if isinstance(avg_val, (int, float)):
            avg_tone = "sage" if avg_val > 75 else ("brass" if avg_val >= 50 else "muted")
            avg_html = _render_inline_bar(float(avg_val), "", avg_tone)
        else:
            avg_html = "—"

        scrape_val = s.get("scrape_rate")
        scrape_html = (
            _render_inline_bar(float(scrape_val), "%", "sage")
            if isinstance(scrape_val, (int, float))
            else "—"
        )

        last_seen = esc(format_date(s.get("last_collected_at")))
        url = safe_url(s.get("url"))
        feed_html = (
            f'<a class="editorial-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open ↗</a>'
            if url
            else "—"
        )
        rows_html.append(
            "<tr>"
            f'<td class="tbl-name">{name}</td>'
            f"<td>{cat}</td>"
            f"<td>{tier_badge}</td>"
            f"<td>{region}</td>"
            f'<td class="num">{total}</td>'
            f'<td class="num">{vol_7d}</td>'
            f'<td class="num">{avg_html}</td>'
            f'<td class="num">{scrape_html}</td>'
            f"<td>{last_seen}</td>"
            f"<td>{feed_html}</td>"
            "</tr>"
        )

    st.markdown(
        f'<div class="editorial-table-wrap"><table class="editorial-table">{header_html}<tbody>{"".join(rows_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def render_pipeline_stages_table(stages: list[dict]) -> None:
    """Render a theme-native, mobile-scrollable stage telemetry table."""
    header_html = (
        "<thead><tr>"
        "<th>Stage</th>"
        "<th>Status</th>"
        '<th class="num">Duration</th>'
        "<th>Started</th>"
        "<th>Error</th>"
        "<th>Key Metrics</th>"
        "</tr></thead>"
    )
    rows_html = []
    for s in stages:
        name = esc(s.get("stage_name") or "—")
        status = str(s.get("status") or "unknown").lower()
        status_cls = (
            "badge-sage"
            if status == "success"
            else ("badge-crimson" if status == "failed" else "badge-brass")
        )
        status_html = f'<span class="badge {status_cls}">{esc(status)}</span>'
        dur = esc(format_duration_ms(s.get("duration_ms")))
        started = esc(format_timestamp(s.get("started_at")))
        err = esc(s.get("error_type") or "—")

        m = safe_dict(s.get("metrics"))
        bits = []
        for k, v in m.items():
            if k in {"duration_ms", "error_type"} or isinstance(v, (dict, list)):
                continue
            bits.append(f"{k}={v}")
        metrics_text = esc(", ".join(bits[:6]) or "—")

        rows_html.append(
            "<tr>"
            f'<td class="tbl-name">{name}</td>'
            f"<td>{status_html}</td>"
            f'<td class="num">{dur}</td>'
            f'<td style="white-space:nowrap;">{started}</td>'
            f"<td>{err}</td>"
            f"<td>{metrics_text}</td>"
            "</tr>"
        )

    st.markdown(
        f'<div class="editorial-table-wrap"><table class="editorial-table">{header_html}<tbody>{"".join(rows_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def render_reset_filters_button(
    key: str,
    on_reset,
    label: str = "Reset filters",
) -> None:
    """Render a compact 1-tap reset button backed by an on_click callback."""
    st.button(
        label,
        icon=":material/filter_alt_off:",
        key=key,
        on_click=on_reset,
    )


def render_page_header(title: str, subtitle: str = "", right_meta: str = "") -> None:
    sub_html = f'<div class="page-subtitle">{esc(subtitle)}</div>' if subtitle else ""
    meta_html = f'<div class="page-right-meta">{esc(right_meta)}</div>' if right_meta else ""
    st.markdown(
        '<div class="page-header">'
        f'<div><h1 class="page-title">{esc(title)}</h1>{sub_html}</div>'
        f"{meta_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def render_metric_ledger(items: list[tuple[str, str, str, str]]) -> None:
    """Render a horizontal hairline ledger of (label, value, tone, caption) entries."""
    cells = []
    for label, value, tone, caption in items:
        tone_cls = f" {esc(tone)}" if tone else ""
        cap_html = f'<div class="ledger-caption">{esc(caption)}</div>' if caption else ""
        cells.append(
            '<div class="ledger-cell">'
            f'<div class="ledger-label">{esc(label)}</div>'
            f'<div class="ledger-value{tone_cls}">{esc(value)}</div>'
            f"{cap_html}"
            "</div>"
        )
    st.markdown(f'<div class="ledger">{"".join(cells)}</div>', unsafe_allow_html=True)


def render_empty_state(title: str, detail: str = "") -> None:
    detail_html = f'<div class="empty-detail">{esc(detail)}</div>' if detail else ""
    st.markdown(
        '<div class="empty-state">'
        f'<div class="empty-title">{esc(title)}</div>'
        f"{detail_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def render_notice(message: str, tone: str = "warn") -> None:
    cls = "notice"
    if tone == "error":
        cls += " error"
    elif tone == "info":
        cls += " info"
    st.markdown(f'<div class="{cls}">{esc(message)}</div>', unsafe_allow_html=True)


def _render_score_strip(metrics: dict) -> str:
    cells = []
    for key, label in METRIC_LABELS.items():
        val = max(0, min(20, safe_int(metrics.get(key))))
        tier = score_tier(val, 20)
        pct = round((val / 20) * 100)
        cells.append(
            '<div class="score-cell">'
            '<div class="score-cell-head">'
            f"<span>{esc(label)}</span>"
            f'<span class="score-cell-val">{val}</span>'
            "</div>"
            '<div class="score-bar-track">'
            f'<div class="score-bar-fill {tier}" style="width:{pct}%"></div>'
            "</div>"
            "</div>"
        )
    return f'<div class="score-strip">{"".join(cells)}</div>'


def _render_event_timeline_html(timeline: list[dict]) -> str:
    entries = []
    for entry in reversed(timeline):
        entry = safe_dict(entry)
        entry_type = entry.get("type")
        timestamp = format_timestamp(entry.get("timestamp"))
        articles_added = safe_int(entry.get("articles_added"))
        sources_added = safe_int(entry.get("sources_added"))
        names = [str(n) for n in safe_list(entry.get("source_names")) if n]
        material_change = entry.get("material_change")

        if entry_type == "created":
            dot_cls = "created"
            badge_html = '<span class="badge badge-sage">Created</span>'
            summary = (
                f"Initial cluster · {articles_added} article{'s' if articles_added != 1 else ''} "
                f"across {sources_added} source{'s' if sources_added != 1 else ''}"
            )
        else:
            if material_change is True:
                dot_cls = "material"
                badge_html = '<span class="badge badge-accent">Material shift</span>'
            elif material_change is False:
                dot_cls = ""
                badge_html = '<span class="badge badge-neutral">Corroboration</span>'
            else:
                dot_cls = ""
                badge_html = '<span class="badge badge-wip">Update</span>'

            parts = []
            if articles_added:
                parts.append(f"+{articles_added} article{'s' if articles_added != 1 else ''}")
            if sources_added:
                src_text = f"+{sources_added} new source{'s' if sources_added != 1 else ''}"
                if names:
                    src_text += f" ({', '.join(names[:4])})"
                parts.append(src_text)
            summary = " · ".join(parts) or "Matched without additional source count"

        delta_text = entry.get("delta_text")
        delta_html = f'<div class="tl-delta">{esc(delta_text)}</div>' if delta_text else ""

        entries.append(
            '<div class="tl-entry">'
            f'<span class="tl-dot {dot_cls}"></span>'
            f'<div class="tl-head"><span>{esc(timestamp)}</span>{badge_html}</div>'
            f'<div class="tl-summary">{esc(summary)}</div>'
            f"{delta_html}"
            "</div>"
        )

    return f'<div class="tl-list">{"".join(entries)}</div>'


def _render_coverage_html(articles: list[dict], fallback_links: list[dict]) -> str:
    rows = []
    if articles:
        for art in articles:
            art = safe_dict(art)
            url = safe_url(art.get("url") or art.get("link"))
            title = esc(art.get("title") or art.get("label") or "Untitled article")
            if url:
                title_html = f'<a class="cov-title" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{title}</a>'
            else:
                title_html = f'<span class="cov-title">{title}</span>'

            meta_bits = []
            if art.get("source"):
                meta_bits.append(esc(art["source"]))
            if art.get("published"):
                meta_bits.append(esc(format_date(art["published"])))
            if art.get("article_read"):
                meta_bits.append("Full text")
            elif art.get("ai_summary"):
                meta_bits.append("RSS fallback")

            score = art.get("score")
            if score is not None:
                s_val = max(0, min(100, safe_int(score)))
                s_tier = score_tier(s_val, 100)
                score_html = f'<span class="badge badge-{s_tier}">{s_val}</span>'
            else:
                score_html = '<span class="badge badge-neutral">—</span>'

            rows.append(
                '<div class="cov-row">'
                f'<div class="cov-main">{title_html}<div class="cov-meta">{" · ".join(meta_bits)}</div></div>'
                f"{score_html}"
                "</div>"
            )
    else:
        for link in fallback_links:
            link = safe_dict(link)
            url = safe_url(link.get("url"))
            if not url:
                continue
            label = esc(link.get("label") or "Source link")
            rows.append(
                '<div class="cov-row">'
                f'<div class="cov-main"><a class="cov-title" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{label}</a></div>'
                '<span class="badge badge-neutral">Link</span>'
                "</div>"
            )

    if not rows:
        return '<div class="cov-meta">No attached articles recorded.</div>'
    return "".join(rows)


def render_event_card(event: dict, show_dossier: bool = True) -> None:
    """Render an editorial event card with full summary, metadata, entities, and dossier."""
    state_cls, state_key = classify_event(event)
    status_label = EVENT_STATE_LABELS.get(state_key, "Developing")

    badges_html = f'<span class="badge badge-{state_cls}">{esc(status_label)}</span>'
    event_type = event.get("event_type")
    if event_type:
        badges_html = (
            f'<span class="badge badge-neutral">{esc(format_slug(event_type))}</span>'
            + badges_html
        )

    source_count = event.get("source_count")
    article_count = event.get("article_count")
    meta_parts = []
    if isinstance(source_count, int) and isinstance(article_count, int):
        meta_parts.append(
            f"{source_count} source{'s' if source_count != 1 else ''} · "
            f"{article_count} article{'s' if article_count != 1 else ''}"
        )
    domains = [str(d) for d in safe_list(event.get("domains")) if d]
    if domains:
        meta_parts.append(" / ".join(domains[:3]))

    title = esc(event.get("name") or "Untitled event")
    summary = esc(event.get("summary") or "No canonical summary generated yet.")

    delta_html = ""
    if event.get("delta_text"):
        delta_html = (
            '<div class="card-callout">'
            "<strong>Latest development:</strong>"
            f'{esc(event["delta_text"])}'
            "</div>"
        )

    entities = [e for e in safe_list(event.get("entities")) if isinstance(e, dict) and e.get("name")]
    entity_html = ""
    if entities:
        formatted_ents = []
        for ent in entities[:10]:
            ent_name = esc(format_entity_name(ent.get("name")))
            ent_type = ENTITY_TYPE_SHORT.get(str(ent.get("type") or "").lower(), "")
            if ent_type and ent_type != "Other":
                formatted_ents.append(f"{ent_name} ({esc(ent_type)})")
            else:
                formatted_ents.append(ent_name)
        entity_html = (
            '<div class="inline-meta-list">'
            '<span class="inline-meta-key">Entities</span>'
            f'{" · ".join(formatted_ents)}'
            "</div>"
        )

    first_seen = format_date(event.get("first_seen_at"))
    last_updated_rel = format_relative_time(event.get("last_updated_at"))
    last_updated_abs = format_timestamp(event.get("last_updated_at"))
    lifespan_text = f"First seen {first_seen} · Updated {last_updated_rel} ({last_updated_abs})"
    if event.get("status") == "closed" and event.get("closed_at"):
        lifespan_text += f" · Closed {format_date(event['closed_at'])}"

    st.markdown(
        f'<div class="editorial-card edge-{state_cls}">'
        '<div class="card-top">'
        f'<div class="card-meta-line">{esc(" · ".join(meta_parts)) if meta_parts else "Pending metadata"}</div>'
        f'<div class="card-badges">{badges_html}</div>'
        "</div>"
        f'<div class="card-headline">{title}</div>'
        f'<div class="card-body">{summary}</div>'
        f"{delta_html}"
        f"{entity_html}"
        '<div class="card-foot">'
        f"<span>{esc(lifespan_text)}</span>"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    if not show_dossier:
        return

    timeline = [e for e in safe_list(event.get("timeline")) if isinstance(e, dict)]
    attached_articles = [a for a in safe_list(event.get("articles")) if isinstance(a, dict)]
    fallback_links = [l for l in safe_list(event.get("article_links")) if isinstance(l, dict)]

    update_count = sum(1 for e in timeline if e.get("type") == "update")
    coverage_count = len(attached_articles) or len(fallback_links)

    if not timeline and coverage_count == 0:
        return

    label = (
        f"Dossier · {update_count} update{'s' if update_count != 1 else ''}"
        f" · {coverage_count} article{'s' if coverage_count != 1 else ''}"
    )
    with st.expander(label):
        tab_tl, tab_cov = st.tabs(
            [f"Timeline ({len(timeline)})", f"Coverage ({coverage_count})"]
        )
        with tab_tl:
            if timeline:
                st.markdown(_render_event_timeline_html(timeline), unsafe_allow_html=True)
            else:
                st.caption("No timeline entries recorded.")
        with tab_cov:
            st.markdown(
                _render_coverage_html(attached_articles, fallback_links),
                unsafe_allow_html=True,
            )


def render_article_card(
    article: dict,
    detailed: bool = False,
    on_open_event=None,
    key_prefix: str = "",
) -> None:
    """Render an editorial article card (compact by default, optional 5-bar breakdown)."""
    title_raw = article.get("title") or "Untitled article"
    url = safe_url(article.get("link") or article.get("url"))
    if url:
        title_html = f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(title_raw)}</a>'
    else:
        title_html = esc(title_raw)

    ai_summary = article.get("ai_summary")
    raw_summary = article.get("raw_summary") or article.get("summary")
    if ai_summary:
        summary_text = ai_summary
        summary_prefix = ""
    elif raw_summary:
        summary_text = raw_summary
        summary_prefix = "RSS excerpt: "
    else:
        summary_text = "No summary available."
        summary_prefix = ""

    source = article.get("source") or "Unknown source"
    category = format_slug(article.get("category") or "")
    published = format_date(article.get("published") or article.get("collected_at"))

    meta_parts = [esc(source)]
    if category:
        meta_parts.append(esc(category))
    if published != "—":
        meta_parts.append(esc(published))

    score_raw = article.get("score")
    if score_raw is not None:
        score = max(0, min(100, safe_int(score_raw)))
        score_cls = "badge-accent" if score > 80 else "badge-neutral"
        score_badge = f'<span class="badge {score_cls}">{score} / 100</span>'
    else:
        score_badge = '<span class="badge badge-neutral">Unscored</span>'

    justification_html = ""
    if article.get("justification"):
        justification_html = f'<div class="card-justification">{esc(article["justification"])}</div>'

    metrics = safe_dict(article.get("metrics"))
    score_strip_html = _render_score_strip(metrics) if (detailed and metrics) else ""

    provenance_parts = []
    if "article_read" in article:
        if article.get("article_read"):
            provenance_parts.append("Full text")
        elif ai_summary:
            provenance_parts.append("RSS fallback")
    if detailed and article.get("ai_model"):
        provenance_parts.append(esc(article["ai_model"]))

    tags = [format_slug(str(t)) for t in safe_list(article.get("article_tags")) if t]
    tags_html = ""
    if tags:
        limit = 8 if detailed else 4
        tags_html = (
            '<div class="inline-meta-list">'
            '<span class="inline-meta-key">Tags</span>'
            f'{esc(" · ".join(tags[:limit]))}'
            "</div>"
        )

    foot_left = (
        f'<a class="editorial-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open source ↗</a>'
        if url
        else "<span>No source link</span>"
    )
    foot_right = " · ".join(provenance_parts)

    st.markdown(
        '<div class="editorial-card">'
        '<div class="card-top">'
        f'<div class="card-meta-line">{" · ".join(meta_parts)}</div>'
        f'<div class="card-badges">{score_badge}</div>'
        "</div>"
        f'<div class="card-headline compact">{title_html}</div>'
        f'<div class="card-body">{esc(summary_prefix + str(summary_text))}</div>'
        f"{justification_html}"
        f"{score_strip_html}"
        f"{tags_html}"
        '<div class="card-foot">'
        f"<div>{foot_left}</div>"
        f"<span>{foot_right}</span>"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    event_id = article.get("event_id")
    event_name = article.get("event_name")
    if on_open_event is not None and event_id is not None and event_name:
        short_name = str(event_name)
        if len(short_name) > 46:
            short_name = short_name[:43].rstrip() + "…"
        btn_key = f"{key_prefix}_ev_{article.get('id', event_id)}"
        st.button(
            f"Open event: {short_name} →",
            key=btn_key,
            on_click=on_open_event,
            args=(event_id,),
            type="tertiary",
        )


def render_discarded_article_card(article: dict) -> None:
    """Render a compact audit row for an LLM-filtered discarded article."""
    title_raw = article.get("title") or "Untitled article"
    url = safe_url(article.get("link") or article.get("url"))
    if url:
        title_html = f'<a class="discard-title" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(title_raw)}</a>'
    else:
        title_html = f'<span class="discard-title">{esc(title_raw)}</span>'

    source = article.get("source") or "Unknown source"
    category = format_slug(article.get("category") or "")
    published = format_date(article.get("published"))
    meta_parts = [esc(source)]
    if category:
        meta_parts.append(esc(category))
    if published != "—":
        meta_parts.append(esc(published))

    prob_html = ""
    rel_prob = article.get("relevance_probability")
    if rel_prob is not None:
        pct = max(0, min(100, int(round(safe_float(rel_prob) * 100))))
        fill_cls = "mid" if pct >= 30 else ""
        conf_text = ""
        if article.get("filter_confidence") is not None:
            conf_pct = max(0, min(100, int(round(safe_float(article["filter_confidence"]) * 100))))
            conf_text = f" · {conf_pct}% conf"
        prob_html = (
            '<div class="discard-prob">'
            f"<span>{pct}% rel{esc(conf_text)}</span>"
            f'<div class="prob-track"><div class="prob-fill {fill_cls}" style="width:{pct}%"></div></div>'
            "</div>"
        )

    reason = article.get("reason") or "Dropped during relevance filtering."

    st.markdown(
        '<div class="discard-card">'
        f'<div class="discard-top">{title_html}{prob_html}</div>'
        f'<div class="discard-meta">{" · ".join(meta_parts)}</div>'
        f'<div class="discard-reason">{esc(reason)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_source_card(source: dict) -> None:
    """Render a single enriched source card."""
    name = esc(source.get("name") or "Unnamed source")
    category = format_slug(source.get("category") or "uncategorized")
    tier_raw = source.get("tier")
    tier_label = f"Tier {tier_raw}" if tier_raw else "Unrated"
    tier_cls = "badge-accent" if str(tier_raw) == "1" else "badge-neutral"
    region = format_slug(source.get("region") or "")

    total = format_number(source.get("article_count", 0))
    recent_7d = format_number(source.get("recent_7d_count", 0))
    avg_score = source.get("avg_score")
    avg_text = f"{avg_score:.1f}" if isinstance(avg_score, (int, float)) else "—"
    scrape_rate = source.get("scrape_rate")
    scrape_text = f"{scrape_rate:.0f}%" if isinstance(scrape_rate, (int, float)) else "—"

    tags = [format_slug(str(t)) for t in safe_list(source.get("source_tags")) if t]
    tags_html = ""
    if tags:
        tags_html = (
            '<div class="inline-meta-list">'
            '<span class="inline-meta-key">Tags</span>'
            f'{esc(" · ".join(tags[:6]))}'
            "</div>"
        )

    url = safe_url(source.get("url"))
    link_html = (
        f'<a class="editorial-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open feed ↗</a>'
        if url
        else "<span>No feed URL</span>"
    )
    last_seen = format_relative_time(source.get("last_collected_at"))

    meta_parts = [esc(category)]
    if region:
        meta_parts.append(esc(region))

    st.markdown(
        '<div class="source-card">'
        '<div class="card-top">'
        f'<div class="card-meta-line">{" · ".join(meta_parts)}</div>'
        f'<span class="badge {tier_cls}">{esc(tier_label)}</span>'
        "</div>"
        f'<div class="source-name">{name}</div>'
        '<div class="source-stats">'
        f'<div><div class="source-stat-label">Total</div><div class="source-stat-val">{esc(total)}</div></div>'
        f'<div><div class="source-stat-label">7d Vol</div><div class="source-stat-val">{esc(recent_7d)}</div></div>'
        f'<div><div class="source-stat-label">Avg Score</div><div class="source-stat-val">{esc(avg_text)}</div></div>'
        f'<div><div class="source-stat-label">Full Text</div><div class="source-stat-val">{esc(scrape_text)}</div></div>'
        "</div>"
        f"{tags_html}"
        '<div class="card-foot">'
        f"<span>Last seen {esc(last_seen)}</span>"
        f"{link_html}"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def _summarize_stage_metric(stage_name: str, metrics: dict) -> str:
    if not metrics:
        return "—"
    if stage_name == "ingest":
        collected = metrics.get("articles_collected")
        kept = metrics.get("kept_articles")
        if kept is not None:
            return f"{kept} kept / {collected or '?'} collected"
        if collected is not None:
            return f"{collected} collected"
    elif stage_name == "enrich":
        scored = metrics.get("articles_scored")
        tokens = metrics.get("total_tokens")
        bits = []
        if scored is not None:
            bits.append(f"{scored} scored")
        if tokens:
            bits.append(f"{format_number(tokens)} tok")
        if bits:
            return " · ".join(bits)
    elif stage_name == "cluster":
        matched = metrics.get("matched_articles")
        created = metrics.get("events_created")
        bits = []
        if matched is not None:
            bits.append(f"{matched} matched")
        if created is not None:
            bits.append(f"{created} new")
        if bits:
            return " · ".join(bits)
    elif stage_name == "describe":
        updated = metrics.get("updated_delta_events_descriptions")
        enriched = metrics.get("enriched_new_events")
        bits = []
        if updated is not None:
            bits.append(f"{updated} deltas")
        if enriched is not None:
            bits.append(f"{enriched} new")
        if bits:
            return " · ".join(bits)
    elif stage_name == "assemble":
        arts = metrics.get("articles_count")
        evs = metrics.get("events_count")
        if arts is not None or evs is not None:
            return f"{arts or 0} art · {evs or 0} ev"
    elif stage_name == "synthesize":
        model = metrics.get("model")
        tokens = metrics.get("tokens_used")
        if model:
            return f"{model}"
        if tokens:
            return f"{format_number(tokens)} tok"
    if metrics.get("error_type"):
        return str(metrics["error_type"])
    return "recorded"


def render_stage_stepper(stages: list[dict]) -> None:
    """Render a 6-column horizontal visual stepper across the canonical pipeline stages."""
    by_name = {s.get("stage_name"): s for s in stages if isinstance(s, dict)}
    ordered_names = list(PIPELINE_STAGE_ORDER)
    for name in by_name:
        if name and name not in ordered_names:
            ordered_names.append(name)

    cells = []
    for name in ordered_names:
        stage = by_name.get(name)
        if not stage:
            cells.append(
                '<div class="stage-step skipped">'
                f'<div class="stage-name">{esc(name)}</div>'
                '<div class="stage-status">Not run</div>'
                '<div class="stage-duration">—</div>'
                '<div class="stage-metric">—</div>'
                "</div>"
            )
            continue

        status = str(stage.get("status") or "unknown").lower()
        status_cls = status if status in {"success", "failed", "running"} else ""
        dur = format_duration_ms(stage.get("duration_ms"))
        summary = _summarize_stage_metric(name, safe_dict(stage.get("metrics")))

        cells.append(
            f'<div class="stage-step {status_cls}">'
            f'<div class="stage-name">{esc(name)}</div>'
            f'<div class="stage-status {status_cls}">{esc(status.capitalize())}</div>'
            f'<div class="stage-duration">{esc(dur)}</div>'
            f'<div class="stage-metric">{esc(summary)}</div>'
            "</div>"
        )

    st.markdown(f'<div class="stage-stepper">{"".join(cells)}</div>', unsafe_allow_html=True)
