from __future__ import annotations

import streamlit as st

from ui import services
from ui.components import (
    render_article_card,
    render_discarded_article_card,
    render_empty_state,
    render_event_card,
    render_metric_ledger,
    render_notice,
    render_page_header,
    render_pagination,
    render_reset_filters_button,
    sync_pagination_filter,
)
from ui.formatting import (
    ARTICLE_SORT_KEYS,
    ARTICLE_SORT_OPTIONS,
    article_matches_query,
    esc,
    estimate_reading_time,
    extract_markdown_sections,
    format_date,
    format_number,
    format_slug,
    is_pending_event,
    paginate,
    safe_dict,
    safe_float,
    safe_int,
    slugify_heading,
)

ARTICLES_PER_PAGE = 20
DISCARDED_PER_PAGE = 30


def _select_edition(target_key: str) -> None:
    """Safely update selected edition and URL query param via callback."""
    st.session_state["briefing_edition"] = target_key
    st.query_params["edition"] = services.get_briefing_date(target_key)


def _set_briefing_mode(mode: str) -> None:
    st.session_state["briefing_view_mode"] = mode


def _reset_article_filters(date_str: str) -> None:
    st.session_state[f"brief_art_q_{date_str}"] = ""
    st.session_state[f"brief_art_cat_{date_str}"] = []
    st.session_state[f"brief_art_min_{date_str}"] = 0
    st.session_state[f"brief_art_sort_{date_str}"] = "Total"
    st.session_state[f"brief_art_page_{date_str}"] = 1


def _reset_audit_filters(date_str: str) -> None:
    st.session_state[f"audit_q_{date_str}"] = ""
    st.session_state[f"audit_cat_{date_str}"] = []
    st.session_state[f"audit_sort_{date_str}"] = "Highest relevance (borderline)"
    st.session_state[f"audit_page_{date_str}"] = 1


def _render_edition_desk(briefing_content: str) -> None:
    """Render actionable right-hand Edition Desk rail with anchor links, view jumps, and archive search."""
    sections = extract_markdown_sections(briefing_content)
    if sections:
        links_html = "".join(
            f'<a class="desk-anchor" href="#{esc(slugify_heading(s))}">{esc(s)}</a>'
            for s in sections
        )
        st.markdown(
            '<div class="desk-panel">'
            '<div class="desk-title">In This Edition</div>'
            f"{links_html}"
            "</div>",
            unsafe_allow_html=True,
        )

    st.markdown('<div class="desk-title" style="margin-top:0.4rem;">Go Deeper</div>', unsafe_allow_html=True)
    with st.container(horizontal=False, gap="small"):
        st.button(
            "Edition events →",
            key="desk_jump_events",
            width="stretch",
            on_click=_set_briefing_mode,
            args=("Events",),
        )
        st.button(
            "Edition articles →",
            key="desk_jump_articles",
            width="stretch",
            on_click=_set_briefing_mode,
            args=("Articles",),
        )
        st.button(
            "Filter audit →",
            key="desk_jump_audit",
            width="stretch",
            on_click=_set_briefing_mode,
            args=("Filter Audit",),
        )

    with st.expander("Search past editions", expanded=False):
        archive_q = st.text_input(
            "Archive query",
            placeholder="Keyword across recent briefings",
            label_visibility="collapsed",
            key="briefing_archive_search",
        )
        if archive_q.strip():
            hits = services.search_briefings(archive_q, max_editions=14)
            if not hits:
                st.caption("No matching editions found in the recent archive.")
            else:
                st.caption(f"{len(hits)} matching edition{'s' if len(hits) != 1 else ''}")
                for hit in hits[:6]:
                    st.markdown(
                        f"**{esc(format_date(hit['date']))}** ({hit['matches_count']} hit{'s' if hit['matches_count'] != 1 else ''})  \n"
                        f"<span style='font-size:0.78rem; color:var(--muted);'>{esc(hit['snippet'])}</span>",
                        unsafe_allow_html=True,
                    )
                    st.button(
                        f"Open {hit['date']}",
                        key=f"archive_open_{hit['date']}",
                        type="tertiary",
                        on_click=_select_edition,
                        args=(hit["key"],),
                    )


def _render_edition_events_view(date_str: str) -> None:
    with st.spinner("Loading edition events..."):
        events = [
            e
            for e in services.get_events_for_date(date_str)
            if isinstance(e, dict) and not is_pending_event(e)
        ]

    if not events:
        render_empty_state(
            "No linked events recorded for this edition",
            f"No open events had articles collected on {format_date(date_str)}, or the database is offline.",
        )
        return

    group = st.segmented_control(
        "Event group",
        ["All", "New", "Developing", "Unchanged"],
        default="All",
        required=True,
        key=f"briefing_ev_group_{date_str}",
        label_visibility="collapsed",
        width="stretch",
    )
    active_group = group or "All"

    if active_group == "New":
        visible = [e for e in events if e.get("classification") == "new"]
    elif active_group == "Developing":
        visible = [e for e in events if e.get("classification") == "developing"]
    elif active_group == "Unchanged":
        visible = [e for e in events if e.get("classification") == "unchanged"]
    else:
        visible = events

    if not visible:
        render_empty_state(
            f"No {active_group.lower()} events in this edition",
            "Select another group above to inspect the remaining events.",
        )
        return

    if active_group == "All":
        sections = [
            ("New in this edition", [e for e in visible if e.get("classification") == "new"]),
            ("Developing", [e for e in visible if e.get("classification") == "developing"]),
            ("Still developing (no material shift)", [e for e in visible if e.get("classification") == "unchanged"]),
        ]
        for label, group_events in sections:
            if not group_events:
                continue
            st.markdown(
                f'<div class="section-subhead">{esc(label)} ({len(group_events)})</div>',
                unsafe_allow_html=True,
            )
            for ev in group_events:
                render_event_card(ev)
    else:
        for ev in visible:
            render_event_card(ev)


def _render_edition_articles_view(date_str: str, on_open_event=None) -> None:
    with st.spinner("Loading edition articles..."):
        articles, source_origin = services.get_edition_articles(date_str)

    if not articles:
        render_empty_state(
            "No articles stored for this edition",
            f"Neither PostgreSQL nor object storage returned articles for {format_date(date_str)}.",
        )
        return

    origin_label = (
        "Loaded from PostgreSQL with full enrichment metadata."
        if source_origin == "database"
        else "Loaded from archived S3 JSON (database had no rows for this date)."
    )
    st.caption(origin_label)

    q_key = f"brief_art_q_{date_str}"
    cat_key = f"brief_art_cat_{date_str}"
    min_key = f"brief_art_min_{date_str}"
    sort_key = f"brief_art_sort_{date_str}"
    detail_key = f"brief_art_detail_{date_str}"

    query = st.text_input(
        "Search",
        placeholder="Search title, summary, justification, tag",
        key=q_key,
        label_visibility="collapsed",
    )

    categories = sorted({str(a.get("category")) for a in articles if a.get("category")})
    if cat_key in st.session_state:
        st.session_state[cat_key] = [c for c in st.session_state[cat_key] if c in categories]

    active_count = (
        int(bool(st.session_state.get(cat_key)))
        + int(safe_int(st.session_state.get(min_key)) > 0)
        + int(st.session_state.get(sort_key, "Total") != "Total")
    )
    suffix = f" ({active_count} active)" if active_count else ""

    with st.expander(f"Filters & display{suffix}", expanded=False):
        c_cat, c_score, c_sort = st.columns([1.5, 1.1, 1.1])
        with c_cat:
            selected_cats = st.multiselect(
                "Category",
                categories,
                format_func=format_slug,
                placeholder="All categories",
                key=cat_key,
            )
        with c_score:
            min_score = st.slider(
                "Min score",
                min_value=0,
                max_value=100,
                value=0,
                step=5,
                key=min_key,
            )
        with c_sort:
            sort_label = st.selectbox(
                "Sort by",
                ARTICLE_SORT_OPTIONS,
                key=sort_key,
            )
        detailed = st.toggle("Show 5-dimension score breakdown", value=False, key=detail_key)

    has_any_filter = bool(query.strip() or selected_cats or min_score > 0 or sort_label != "Total")
    if has_any_filter:
        render_reset_filters_button(
            key=f"brief_art_reset_{date_str}",
            on_reset=lambda: _reset_article_filters(date_str),
        )

    filtered = [a for a in articles if article_matches_query(a, query)]
    if selected_cats:
        filtered = [a for a in filtered if a.get("category") in selected_cats]
    if min_score > 0:
        filtered = [a for a in filtered if safe_int(a.get("score")) >= min_score]

    metric_key = ARTICLE_SORT_KEYS.get(sort_label)

    def _sort_val(item: dict) -> tuple[bool, int]:
        if metric_key is None:
            raw = item.get("score")
            return (raw is not None, safe_int(raw))
        raw = safe_dict(item.get("metrics")).get(metric_key)
        return (raw is not None, safe_int(raw))

    filtered.sort(key=_sort_val, reverse=True)

    if not filtered:
        render_empty_state(
            "No articles match the current filters",
            "Lower the minimum score or reset filters to see all articles in this edition.",
        )
        return

    page_key = f"brief_art_page_{date_str}"
    sync_pagination_filter(page_key, (query, tuple(selected_cats), min_score, sort_label))
    current_page = st.session_state.get(page_key, 1)
    page_items, clamped, total_pages, start = paginate(filtered, current_page, ARTICLES_PER_PAGE)
    st.session_state[page_key] = clamped

    st.caption(f"Showing {start + 1}–{start + len(page_items)} of {len(filtered)} articles")
    for article in page_items:
        render_article_card(
            article,
            detailed=detailed,
            on_open_event=on_open_event,
            key_prefix=f"ba_{date_str}",
        )

    render_pagination(page_key, clamped, total_pages)


def _render_filter_audit_view(date_str: str) -> None:
    with st.spinner("Loading filter audit..."):
        discarded = services.get_discarded_articles(date_str)
        kept_articles, _ = services.get_edition_articles(date_str)

    if not discarded:
        render_empty_state(
            "No filter audit log for this edition",
            "Discarded articles are archived to S3 (discarded_articles/YYYY-MM-DD.json) when LLM relevance filtering runs. Older editions predating this stage won't have an audit log.",
        )
        return

    kept_count = len(kept_articles)
    total_evaluated = kept_count + len(discarded)
    keep_rate = (kept_count / total_evaluated * 100) if total_evaluated > 0 else 0.0
    render_metric_ledger(
        [
            ("Evaluated", format_number(total_evaluated), "", "kept + filtered"),
            ("Kept", format_number(kept_count), "sage", f"{keep_rate:.0f}% pass rate"),
            ("Discarded", format_number(len(discarded)), "crimson", "blocked before enrichment"),
            (
                "Avg Rel. Prob",
                (
                    f"{sum(safe_float(d.get('relevance_probability')) for d in discarded) / len(discarded) * 100:.0f}%"
                    if any(d.get("relevance_probability") is not None for d in discarded)
                    else "—"
                ),
                "brass",
                "mean score of dropped items",
            ),
        ]
    )

    q_key = f"audit_q_{date_str}"
    cat_key = f"audit_cat_{date_str}"
    sort_key = f"audit_sort_{date_str}"
    default_sort = "Highest relevance (borderline)"

    query = st.text_input(
        "Search",
        placeholder="Search dropped headline, source, or filter reason",
        key=q_key,
        label_visibility="collapsed",
    )

    categories = sorted({str(d.get("category")) for d in discarded if d.get("category")})
    if cat_key in st.session_state:
        st.session_state[cat_key] = [c for c in st.session_state[cat_key] if c in categories]

    active_count = (
        int(bool(st.session_state.get(cat_key)))
        + int(st.session_state.get(sort_key, default_sort) != default_sort)
    )
    suffix = f" ({active_count} active)" if active_count else ""

    with st.expander(f"Filters & sorting{suffix}", expanded=False):
        c_cat, c_sort = st.columns([1.4, 1.2])
        with c_cat:
            selected_cats = st.multiselect(
                "Category",
                categories,
                format_func=format_slug,
                placeholder="All categories",
                key=cat_key,
            )
        with c_sort:
            sort_mode = st.selectbox(
                "Sort by",
                [default_sort, "Lowest relevance", "Source"],
                key=sort_key,
            )

    if query.strip() or selected_cats or sort_mode != default_sort:
        render_reset_filters_button(
            key=f"audit_reset_{date_str}",
            on_reset=lambda: _reset_audit_filters(date_str),
        )

    filtered = [d for d in discarded if article_matches_query(d, query)]
    if selected_cats:
        filtered = [d for d in filtered if d.get("category") in selected_cats]

    if sort_mode == default_sort:
        filtered.sort(key=lambda d: safe_float(d.get("relevance_probability")), reverse=True)
    elif sort_mode == "Lowest relevance":
        filtered.sort(key=lambda d: safe_float(d.get("relevance_probability")))
    else:
        filtered.sort(key=lambda d: str(d.get("source") or "").lower())

    if not filtered:
        render_empty_state(
            "No discarded articles match your filters",
            "Reset filters above to inspect the full audit log.",
        )
        return

    page_key = f"audit_page_{date_str}"
    sync_pagination_filter(page_key, (query, tuple(selected_cats), sort_mode))
    current_page = st.session_state.get(page_key, 1)
    page_items, clamped, total_pages, start = paginate(filtered, current_page, DISCARDED_PER_PAGE)
    st.session_state[page_key] = clamped

    st.caption(f"Showing {start + 1}–{start + len(page_items)} of {len(filtered)} discarded articles")
    for item in page_items:
        render_discarded_article_card(item)

    render_pagination(page_key, clamped, total_pages)


def render_briefings_page(on_open_event=None) -> None:
    with st.spinner("Loading editions..."):
        files = services.get_briefing_files()

    if not files:
        render_page_header("Briefings", "Daily synthesized intelligence editions.")
        render_notice(
            "No briefing files were returned from object storage. Verify AWS credentials and bucket configuration.",
            tone="error",
        )
        render_empty_state(
            "No briefings published yet",
            "Editions appear here automatically once the pipeline completes the synthesize stage.",
        )
        return

    # Honor deep-linked edition query param on initial load
    pending_date = st.session_state.pop("pending_edition_date", None)
    if pending_date:
        matching_key = next((k for k in files if services.get_briefing_date(k) == pending_date), None)
        if matching_key:
            st.session_state["briefing_edition"] = matching_key

    if st.session_state.get("briefing_edition") not in files:
        st.session_state["briefing_edition"] = files[0]

    selected_key = st.session_state["briefing_edition"]
    current_idx = files.index(selected_key)
    older_key = files[current_idx + 1] if current_idx < len(files) - 1 else files[-1]
    newer_key = files[current_idx - 1] if current_idx > 0 else files[0]

    # Compact editorial masthead: heading + edition picker + single-row controls
    render_page_header(
        "Briefings",
        right_meta=f"{len(files)} edition{'s' if len(files) != 1 else ''}",
    )

    selected = st.selectbox(
        "Edition",
        files,
        format_func=lambda k: f"{services.get_briefing_date(k)}  ·  {format_date(services.get_briefing_date(k))}",
        label_visibility="collapsed",
        key="briefing_edition",
    )
    date_str = services.get_briefing_date(selected)
    st.query_params["edition"] = date_str

    with st.spinner("Loading briefing..."):
        briefing_content = services.briefing_loader(selected) or ""

    with st.container(horizontal=True, gap="small"):
        st.button(
            "← Older",
            disabled=current_idx >= len(files) - 1,
            key="edition_older",
            on_click=_select_edition,
            args=(older_key,),
            width="stretch",
        )
        st.button(
            "Newer →",
            disabled=current_idx <= 0,
            key="edition_newer",
            on_click=_select_edition,
            args=(newer_key,),
            width="stretch",
        )
        st.download_button(
            "Download",
            icon=":material/download:",
            data=briefing_content,
            file_name=f"ISOLATE_{date_str}.md",
            mime="text/markdown",
            disabled=not briefing_content,
            key=f"download_briefing_{date_str}",
            width="stretch",
        )

    word_count, read_minutes = estimate_reading_time(briefing_content)
    dateline_bits = [f"<strong>{esc(format_date(date_str))}</strong>"]
    if read_minutes:
        dateline_bits.append(f"~{read_minutes} min read")
        dateline_bits.append(f"{format_number(word_count)} words")
    else:
        dateline_bits.append("Empty edition")

    st.markdown(
        f'<div class="dateline">{" · ".join(dateline_bits)}</div>',
        unsafe_allow_html=True,
    )

    # Lazy-loading view switcher: only fetches Events / Articles / Filter Audit when selected
    view_mode = st.segmented_control(
        "Briefing view",
        ["Briefing", "Events", "Articles", "Filter Audit"],
        default="Briefing",
        required=True,
        label_visibility="collapsed",
        width="stretch",
        key="briefing_view_mode",
    )
    active_mode = view_mode or "Briefing"

    if active_mode == "Briefing":
        if not briefing_content:
            render_empty_state(
                "This briefing is empty",
                "The archived markdown file could not be read or contains no content.",
            )
        else:
            col_main, col_rail = st.columns([3.2, 1], gap="medium")
            with col_main:
                with st.container(key="briefing_prose"):
                    st.markdown(briefing_content)
            with col_rail:
                _render_edition_desk(briefing_content)
    elif active_mode == "Events":
        _render_edition_events_view(date_str)
    elif active_mode == "Articles":
        _render_edition_articles_view(date_str, on_open_event=on_open_event)
    elif active_mode == "Filter Audit":
        _render_filter_audit_view(date_str)
