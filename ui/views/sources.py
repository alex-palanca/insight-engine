from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import services
from ui.components import (
    render_empty_state,
    render_metric_ledger,
    render_page_header,
    render_reset_filters_button,
    render_source_card,
)
from ui.formatting import (
    format_date,
    format_number,
    format_slug,
    safe_int,
    safe_list,
)


def _source_matches(source: dict, query: str) -> bool:
    words = (query or "").lower().split()
    if not words:
        return True
    tags = [str(t) for t in safe_list(source.get("source_tags")) if t]
    haystack = " ".join(
        [
            str(source.get("name") or ""),
            str(source.get("category") or ""),
            format_slug(source.get("category") or ""),
            str(source.get("region") or ""),
            format_slug(source.get("region") or ""),
            str(source.get("tier") or ""),
            " ".join(tags),
            " ".join(format_slug(t) for t in tags),
        ]
    ).lower()
    return all(w in haystack for w in words)


def _sort_sources(sources: list[dict], sort_label: str) -> list[dict]:
    if sort_label == "Avg score":
        return sorted(
            sources,
            key=lambda s: (
                s.get("avg_score") is not None,
                s.get("avg_score") or 0.0,
                safe_int(s.get("article_count")),
            ),
            reverse=True,
        )
    if sort_label == "Total articles":
        return sorted(sources, key=lambda s: safe_int(s.get("article_count")), reverse=True)
    if sort_label == "7d volume":
        return sorted(sources, key=lambda s: safe_int(s.get("recent_7d_count")), reverse=True)
    if sort_label == "Most recent":
        return sorted(sources, key=lambda s: s.get("last_collected_at") or "", reverse=True)
    return sorted(sources, key=lambda s: str(s.get("name") or "").lower())


def _reset_source_filters() -> None:
    st.session_state["sources_search"] = ""
    st.session_state["sources_tier"] = "All"
    st.session_state["sources_cats"] = []
    st.session_state["sources_regions"] = []
    st.session_state["sources_activity"] = "All"
    st.session_state["sources_sort"] = "Avg score"


def render_sources_page() -> None:
    with st.spinner("Loading sources..."):
        all_sources = [s for s in services.get_sources() if isinstance(s, dict)]

    render_page_header(
        "Sources",
        "Registered RSS feeds with live PostgreSQL volume, average score, and full-text extraction rate.",
        f"{len(all_sources)} registered feeds",
    )

    if not all_sources:
        render_empty_state(
            "No sources available",
            "The database may be offline or the source registry has not been synced yet.",
        )
        return

    c_search, c_view = st.columns([2.8, 1.0])
    with c_search:
        query = st.text_input(
            "Search",
            placeholder="Search feed name, category, region, or tag",
            key="sources_search",
            label_visibility="collapsed",
        )
    with c_view:
        view_choice = st.segmented_control(
            "View",
            ["Cards", "Table"],
            default="Cards",
            required=True,
            key="sources_view",
            label_visibility="collapsed",
            width="stretch",
        )
    active_view = view_choice or "Cards"

    categories = sorted({str(s.get("category")) for s in all_sources if s.get("category")})
    regions = sorted({str(s.get("region")) for s in all_sources if s.get("region")})

    active_count = (
        int(st.session_state.get("sources_tier", "All") != "All")
        + int(bool(st.session_state.get("sources_cats")))
        + int(bool(st.session_state.get("sources_regions")))
        + int(st.session_state.get("sources_activity", "All") != "All")
        + int(st.session_state.get("sources_sort", "Avg score") != "Avg score")
    )
    suffix = f" ({active_count} active)" if active_count else ""

    with st.expander(f"Filters & sorting{suffix}", expanded=False):
        c_tier, c_sort = st.columns([1.3, 1.3])
        with c_tier:
            tier_choice = st.segmented_control(
                "Tier",
                ["All", "Tier 1", "Tier 2"],
                default="All",
                required=True,
                key="sources_tier",
                width="stretch",
            )
        active_tier = tier_choice or "All"
        with c_sort:
            sort_label = st.selectbox(
                "Sort by",
                ["Avg score", "Total articles", "7d volume", "Most recent", "Name"],
                key="sources_sort",
            )

        c_cat, c_reg, c_act = st.columns([1.5, 1.3, 1.2])
        with c_cat:
            selected_cats = st.multiselect(
                "Category",
                categories,
                format_func=format_slug,
                placeholder="All categories",
                key="sources_cats",
            )
        with c_reg:
            selected_regions = st.multiselect(
                "Region",
                regions,
                format_func=format_slug,
                placeholder="All regions",
                key="sources_regions",
            )
        with c_act:
            activity = st.selectbox(
                "Activity",
                ["All", "Active", "Silent (0 articles)"],
                key="sources_activity",
            )

    has_any_filter = bool(
        query.strip()
        or active_tier != "All"
        or selected_cats
        or selected_regions
        or activity != "All"
        or sort_label != "Avg score"
    )
    if has_any_filter:
        render_reset_filters_button(key="sources_reset_btn", on_reset=_reset_source_filters)

    filtered = [s for s in all_sources if _source_matches(s, query)]
    if active_tier == "Tier 1":
        filtered = [s for s in filtered if str(s.get("tier")) == "1"]
    elif active_tier == "Tier 2":
        filtered = [s for s in filtered if str(s.get("tier")) == "2"]
    if selected_cats:
        filtered = [s for s in filtered if s.get("category") in selected_cats]
    if selected_regions:
        filtered = [s for s in filtered if s.get("region") in selected_regions]
    if activity == "Active":
        filtered = [s for s in filtered if safe_int(s.get("article_count")) > 0]
    elif activity == "Silent (0 articles)":
        filtered = [s for s in filtered if safe_int(s.get("article_count")) == 0]

    filtered = _sort_sources(filtered, sort_label)

    active_feeds = sum(1 for s in filtered if safe_int(s.get("article_count")) > 0)
    vol_7d = sum(safe_int(s.get("recent_7d_count")) for s in filtered)
    scored_sources = [s["avg_score"] for s in filtered if isinstance(s.get("avg_score"), (int, float))]
    mean_score = sum(scored_sources) / len(scored_sources) if scored_sources else None

    render_metric_ledger(
        [
            ("Visible feeds", format_number(len(filtered)), "accent", "after filters"),
            ("Active feeds", format_number(active_feeds), "", "with ≥1 stored article"),
            ("7d articles", format_number(vol_7d), "", "collected past week"),
            ("Mean score", f"{mean_score:.1f}" if mean_score is not None else "—", "", "across scored feeds"),
        ]
    )

    if not filtered:
        render_empty_state(
            "No feeds match the current filters",
            "Reset filters above to inspect the full registry.",
        )
        return

    if active_view == "Table":
        # Native st.dataframe is now 100% themed in both Ink & Paper via config.toml
        # with built-in column sorting, search, and CSV export.
        df = pd.DataFrame(
            [
                {
                    "Source": s.get("name"),
                    "Category": format_slug(s.get("category")),
                    "Tier": f"Tier {s.get('tier')}" if s.get("tier") else "—",
                    "Region": format_slug(s.get("region")) or "—",
                    "Total": safe_int(s.get("article_count")),
                    "7d Vol": safe_int(s.get("recent_7d_count")),
                    "Avg Score": s.get("avg_score"),
                    "Full Text %": s.get("scrape_rate"),
                    "Last Seen": format_date(s.get("last_collected_at")),
                    "Feed URL": s.get("url"),
                }
                for s in filtered
            ]
        )
        st.dataframe(
            df,
            hide_index=True,
            width="stretch",
            column_config={
                "Total": st.column_config.NumberColumn("Total", format="%d"),
                "7d Vol": st.column_config.NumberColumn("7d Vol", format="%d"),
                "Avg Score": st.column_config.ProgressColumn(
                    "Avg Score", min_value=0, max_value=100, format="%.1f"
                ),
                "Full Text %": st.column_config.ProgressColumn(
                    "Full Text %", min_value=0, max_value=100, format="%.0f%%"
                ),
                "Feed URL": st.column_config.LinkColumn("Feed", display_text="Open ↗"),
            },
        )
        return

    cols = st.columns(2, gap="medium")
    for idx, source in enumerate(filtered):
        with cols[idx % 2]:
            render_source_card(source)
