from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ui import services
from ui.components import (
    render_article_card,
    render_empty_state,
    render_metric_ledger,
    render_page_header,
    render_pagination,
    render_reset_filters_button,
    sync_pagination_filter,
)
from ui.formatting import (
    ARTICLE_SORT_KEYS,
    METRIC_LABELS,
    article_matches_query,
    format_number,
    format_slug,
    paginate,
    safe_dict,
    safe_int,
)
from ui.styles import get_theme_tokens, style_altair_chart

SIGNALS_PER_PAGE = 20

WINDOW_OPTIONS: dict[str, int | None] = {
    "24h": 1,
    "7 days": 7,
    "30 days": 30,
    "All": None,
}


def _reset_signal_filters() -> None:
    st.session_state["signals_window"] = "7 days"
    st.session_state["signals_search"] = ""
    st.session_state["signals_cats"] = []
    st.session_state["signals_min_score"] = 0
    st.session_state["signals_cluster"] = "All"
    st.session_state["signals_scrape"] = "All"
    st.session_state["signals_model"] = "All"
    st.session_state["signals_sort"] = "Score"
    st.session_state["signals_page_num"] = 1


def _render_analytics(articles: list[dict], theme_name: str) -> None:
    scored = [a for a in articles if a.get("score") is not None]
    if len(scored) < 2:
        st.caption("Collect at least two scored articles in the current filter to render charts.")
        return

    tokens = get_theme_tokens(theme_name)
    df = pd.DataFrame(
        [
            {
                "score": safe_int(a.get("score")),
                "category": format_slug(a.get("category") or "uncategorized"),
            }
            for a in scored
        ]
    )

    c_left, c_right = st.columns(2, gap="medium")
    with c_left:
        hist = (
            alt.Chart(df)
            .mark_bar(color=tokens["accent"], cornerRadiusTopLeft=2, cornerRadiusTopRight=2)
            .encode(
                x=alt.X("score:Q", bin=alt.Bin(step=10, extent=[0, 100]), title="Score bucket"),
                y=alt.Y("count():Q", title="Articles"),
                tooltip=[alt.Tooltip("count():Q", title="Articles")],
            )
            .properties(title="Score distribution", height=220)
        )
        st.altair_chart(style_altair_chart(hist, theme_name), theme=None, width="stretch")

    with c_right:
        cat_df = (
            df.groupby("category", as_index=False)
            .agg(articles=("score", "count"), avg_score=("score", "mean"))
            .sort_values("articles", ascending=False)
            .head(8)
        )
        bars = (
            alt.Chart(cat_df)
            .mark_bar(color=tokens["slate"], cornerRadiusEnd=2)
            .encode(
                y=alt.Y("category:N", sort="-x", title=None),
                x=alt.X("articles:Q", title="Articles"),
                tooltip=[
                    alt.Tooltip("category:N", title="Category"),
                    alt.Tooltip("articles:Q", title="Articles"),
                    alt.Tooltip("avg_score:Q", title="Avg score", format=".1f"),
                ],
            )
            .properties(title="Top categories by volume", height=220)
        )
        st.altair_chart(style_altair_chart(bars, theme_name), theme=None, width="stretch")


def render_signals_page(on_open_event=None) -> None:
    render_page_header(
        "Signals",
        "Cross-date search across enriched articles with justifications, scrape provenance, and event links.",
    )

    c_win, c_search = st.columns([1.6, 2.4])
    with c_win:
        window_label = st.segmented_control(
            "Time window",
            list(WINDOW_OPTIONS.keys()),
            default="7 days",
            required=True,
            key="signals_window",
            label_visibility="collapsed",
            width="stretch",
        )
    active_window = window_label or "7 days"
    days = WINDOW_OPTIONS[active_window]

    with c_search:
        query = st.text_input(
            "Search",
            placeholder="Search headline, summary, justification, tag, event",
            key="signals_search",
            label_visibility="collapsed",
        )

    with st.spinner("Loading signals..."):
        articles = services.get_signals(days=days, limit=500)

    if not articles:
        render_empty_state(
            "No articles found in this window",
            "Try expanding the time window or check database connectivity.",
        )
        return

    categories = sorted({str(a.get("category")) for a in articles if a.get("category")})
    models = sorted({str(a.get("ai_model")) for a in articles if a.get("ai_model")})
    sort_options = ["Score", "Newest"] + list(METRIC_LABELS.values())

    if "signals_cats" in st.session_state:
        st.session_state["signals_cats"] = [
            c for c in st.session_state["signals_cats"] if c in categories
        ]
    if "signals_model" in st.session_state and st.session_state["signals_model"] not in (["All"] + models):
        st.session_state["signals_model"] = "All"

    active_count = (
        int(bool(st.session_state.get("signals_cats")))
        + int(safe_int(st.session_state.get("signals_min_score")) > 0)
        + int(st.session_state.get("signals_cluster", "All") != "All")
        + int(st.session_state.get("signals_scrape", "All") != "All")
        + int(st.session_state.get("signals_model", "All") != "All")
        + int(st.session_state.get("signals_sort", "Score") != "Score")
    )
    suffix = f" ({active_count} active)" if active_count else ""

    with st.expander(f"Filters & display{suffix}", expanded=False):
        c1, c2, c3 = st.columns([1.6, 1.1, 1.1])
        with c1:
            selected_cats = st.multiselect(
                "Category",
                categories,
                format_func=format_slug,
                placeholder="All categories",
                key="signals_cats",
            )
        with c2:
            min_score = st.slider(
                "Min score",
                min_value=0,
                max_value=100,
                value=0,
                step=5,
                key="signals_min_score",
            )
        with c3:
            sort_label = st.selectbox("Sort by", sort_options, key="signals_sort")

        r2_cols = st.columns([1.2, 1.2] + ([1.2] if len(models) > 1 else []))
        with r2_cols[0]:
            cluster_filter = st.selectbox(
                "Clustering",
                ["All", "Clustered", "Unclustered singletons"],
                key="signals_cluster",
            )
        with r2_cols[1]:
            scrape_filter = st.selectbox(
                "Extraction",
                ["All", "Full text scraped", "RSS fallback"],
                key="signals_scrape",
            )
        selected_model = "All"
        if len(models) > 1:
            with r2_cols[2]:
                selected_model = st.selectbox(
                    "AI model",
                    ["All"] + models,
                    key="signals_model",
                )
        detailed = st.toggle("Show 5-dimension score breakdown", value=False, key="signals_detailed")

    has_any_filter = bool(
        active_window != "7 days"
        or query.strip()
        or selected_cats
        or min_score > 0
        or cluster_filter != "All"
        or scrape_filter != "All"
        or selected_model != "All"
        or sort_label != "Score"
    )
    if has_any_filter:
        render_reset_filters_button(key="signals_reset_btn", on_reset=_reset_signal_filters)

    filtered = [a for a in articles if article_matches_query(a, query)]
    if selected_cats:
        filtered = [a for a in filtered if a.get("category") in selected_cats]
    if min_score > 0:
        filtered = [a for a in filtered if safe_int(a.get("score")) >= min_score]
    if cluster_filter == "Clustered":
        filtered = [a for a in filtered if a.get("event_id") is not None]
    elif cluster_filter == "Unclustered singletons":
        filtered = [a for a in filtered if a.get("event_id") is None]
    if scrape_filter == "Full text scraped":
        filtered = [a for a in filtered if a.get("article_read")]
    elif scrape_filter == "RSS fallback":
        filtered = [a for a in filtered if not a.get("article_read")]
    if selected_model != "All":
        filtered = [a for a in filtered if a.get("ai_model") == selected_model]

    if sort_label == "Newest":
        filtered.sort(key=lambda a: a.get("collected_at") or a.get("published") or "", reverse=True)
    elif sort_label == "Score":
        filtered.sort(key=lambda a: (a.get("score") is not None, safe_int(a.get("score"))), reverse=True)
    else:
        metric_key = ARTICLE_SORT_KEYS.get(sort_label)
        filtered.sort(
            key=lambda a: safe_int(safe_dict(a.get("metrics")).get(metric_key)),
            reverse=True,
        )

    high_impact = sum(1 for a in filtered if safe_int(a.get("score")) >= 80)
    full_text_pct = (
        sum(1 for a in filtered if a.get("article_read")) / len(filtered) * 100
        if filtered
        else 0.0
    )
    clustered_pct = (
        sum(1 for a in filtered if a.get("event_id") is not None) / len(filtered) * 100
        if filtered
        else 0.0
    )

    render_metric_ledger(
        [
            ("Matching", format_number(len(filtered)), "accent", f"{active_window} window"),
            ("High impact (80+)", format_number(high_impact), "", "priority items"),
            ("Full text", f"{full_text_pct:.0f}%" if filtered else "—", "", "vs RSS excerpt"),
            ("Clustered", f"{clustered_pct:.0f}%" if filtered else "—", "", "linked to an event"),
        ]
    )

    if not filtered:
        render_empty_state(
            "No signals match the current filters",
            "Reset filters above to see more enriched articles.",
        )
        return

    with st.expander("Signal analytics", expanded=False):
        _render_analytics(filtered, st.session_state.get("theme", "ink"))

    page_key = "signals_page_num"
    filter_sig = (
        active_window,
        query,
        tuple(selected_cats),
        min_score,
        cluster_filter,
        scrape_filter,
        selected_model,
        sort_label,
    )
    sync_pagination_filter(page_key, filter_sig)
    current_page = st.session_state.get(page_key, 1)
    page_items, clamped, total_pages, start = paginate(filtered, current_page, SIGNALS_PER_PAGE)
    st.session_state[page_key] = clamped

    st.caption(f"Showing {start + 1}–{start + len(page_items)} of {len(filtered)} signals")
    for article in page_items:
        render_article_card(
            article,
            detailed=detailed,
            on_open_event=on_open_event,
            key_prefix="sig",
        )

    render_pagination(page_key, clamped, total_pages)
