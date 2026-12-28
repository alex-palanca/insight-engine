from __future__ import annotations

from collections import Counter

import streamlit as st

from ui import services
from ui.components import (
    render_empty_state,
    render_event_card,
    render_metric_ledger,
    render_page_header,
    render_pagination,
    render_reset_filters_button,
    sync_pagination_filter,
)
from ui.formatting import (
    classify_event,
    esc,
    event_matches_query,
    format_entity_name,
    format_number,
    format_slug,
    is_pending_event,
    paginate,
    safe_int,
    safe_list,
)

EVENTS_PER_PAGE = 15


def _event_sort_key(event: dict, sort_label: str):
    if sort_label == "Source count":
        return (safe_int(event.get("source_count")), event.get("last_updated_at") or "")
    if sort_label == "Article count":
        return (safe_int(event.get("article_count")), event.get("last_updated_at") or "")
    if sort_label == "Update rounds":
        updates = sum(
            1 for e in safe_list(event.get("timeline")) if isinstance(e, dict) and e.get("type") == "update"
        )
        return (updates, event.get("last_updated_at") or "")
    if sort_label == "First seen":
        return event.get("first_seen_at") or ""
    return event.get("last_updated_at") or ""


def _clear_focused_event() -> None:
    st.session_state.pop("focused_event_id", None)
    if "event" in st.query_params:
        del st.query_params["event"]


def _reset_event_filters() -> None:
    st.session_state["events_status_filter"] = "Open"
    st.session_state["events_search"] = ""
    st.session_state["events_domains"] = []
    st.session_state["events_types"] = []
    st.session_state["events_lifecycle"] = "All"
    st.session_state["events_sort"] = "Last updated"
    st.session_state["events_sort_desc"] = True
    st.session_state["events_entity_pill"] = None
    st.session_state["events_page_num"] = 1
    _clear_focused_event()


def render_events_page() -> None:
    with st.spinner("Loading events..."):
        all_events = [
            e
            for e in services.get_events()
            if isinstance(e, dict) and not is_pending_event(e)
        ]

    open_total = sum(1 for e in all_events if e.get("status") == "open")
    closed_total = sum(1 for e in all_events if e.get("status") == "closed")

    render_page_header(
        "Events",
        "Longitudinal tracking of clustered stories, material developments, and attached coverage.",
        f"{open_total} open · {closed_total} closed",
    )

    if not all_events:
        render_empty_state(
            "No events available",
            "Check database connectivity or wait for the clustering stage to publish events.",
        )
        return

    # Support deep-linked or cross-linked focused event view
    focused_id = st.session_state.get("focused_event_id")
    if focused_id is not None:
        focused_event = next((e for e in all_events if e.get("id") == focused_id), None)
        if focused_event:
            st.markdown(
                f'<div class="focused-banner">Viewing linked event: <strong>{esc(focused_event.get("name") or f"Event #{focused_id}")}</strong></div>',
                unsafe_allow_html=True,
            )
            st.button(
                "← Show all events",
                key="events_clear_focus",
                on_click=_clear_focused_event,
            )
            render_event_card(focused_event, show_dossier=True)
            return
        else:
            _clear_focused_event()

    c_status, c_search = st.columns([1.3, 2.7])
    with c_status:
        status_choice = st.segmented_control(
            "Status",
            ["Open", "Closed", "All"],
            default="Open",
            required=True,
            key="events_status_filter",
            label_visibility="collapsed",
            width="stretch",
        )
    active_status = status_choice or "Open"

    with c_search:
        query = st.text_input(
            "Search",
            placeholder="Search headline, summary, delta, entity, domain",
            key="events_search",
            label_visibility="collapsed",
        )

    if active_status == "Open":
        pool = [e for e in all_events if e.get("status") == "open"]
    elif active_status == "Closed":
        pool = [e for e in all_events if e.get("status") == "closed"]
    else:
        pool = list(all_events)

    domains = sorted({str(d) for e in pool for d in safe_list(e.get("domains")) if d})
    event_types = sorted({str(e.get("event_type")) for e in pool if e.get("event_type")})

    if "events_domains" in st.session_state:
        st.session_state["events_domains"] = [
            d for d in st.session_state["events_domains"] if d in domains
        ]
    if "events_types" in st.session_state:
        st.session_state["events_types"] = [
            t for t in st.session_state["events_types"] if t in event_types
        ]
    if st.session_state.get("events_lifecycle") == "Pending":
        st.session_state["events_lifecycle"] = "All"

    active_count = (
        int(bool(st.session_state.get("events_domains")))
        + int(bool(st.session_state.get("events_types")))
        + int(st.session_state.get("events_lifecycle", "All") != "All")
        + int(st.session_state.get("events_sort", "Last updated") != "Last updated")
        + int(st.session_state.get("events_sort_desc", True) is False)
    )
    suffix = f" ({active_count} active)" if active_count else ""

    with st.expander(f"Filters & sorting{suffix}", expanded=False):
        c_dom, c_type, c_state = st.columns([1.6, 1.4, 1.1])
        with c_dom:
            selected_domains = st.multiselect(
                "Domains",
                domains,
                placeholder="All domains",
                key="events_domains",
            )
        with c_type:
            selected_types = st.multiselect(
                "Event type",
                event_types,
                format_func=format_slug,
                placeholder="All types",
                key="events_types",
            )
        with c_state:
            lifecycle = st.selectbox(
                "Lifecycle state",
                ["All", "New", "Developing", "Single-source"],
                key="events_lifecycle",
            )
        c_sort, c_dir = st.columns([2, 1])
        with c_sort:
            sort_label = st.selectbox(
                "Sort by",
                ["Last updated", "Source count", "Article count", "Update rounds", "First seen"],
                key="events_sort",
            )
        with c_dir:
            descending = st.toggle("Newest / highest first", value=True, key="events_sort_desc")

    filtered = [e for e in pool if event_matches_query(e, query)]
    if selected_domains:
        filtered = [
            e for e in filtered if any(d in selected_domains for d in safe_list(e.get("domains")))
        ]
    if selected_types:
        filtered = [e for e in filtered if e.get("event_type") in selected_types]
    if lifecycle != "All":
        target_map = {
            "New": "new",
            "Developing": "developing",
            "Single-source": "signal",
        }
        target_key = target_map[lifecycle]
        filtered = [e for e in filtered if classify_event(e)[1] == target_key]

    entity_counts: Counter[str] = Counter()
    for ev in filtered:
        seen_in_event = set()
        for ent in safe_list(ev.get("entities")):
            if isinstance(ent, dict) and ent.get("name"):
                name = str(ent["name"])
                if name not in seen_in_event:
                    seen_in_event.add(name)
                    entity_counts[name] += 1

    top_entities = [name for name, _ in entity_counts.most_common(12)]
    selected_entity = None
    if top_entities:
        if st.session_state.get("events_entity_pill") not in top_entities:
            st.session_state["events_entity_pill"] = None
        selected_entity = st.pills(
            "Active entities",
            top_entities,
            format_func=format_entity_name,
            selection_mode="single",
            key="events_entity_pill",
        )
        if selected_entity:
            filtered = [
                e
                for e in filtered
                if any(
                    isinstance(ent, dict) and str(ent.get("name")) == selected_entity
                    for ent in safe_list(e.get("entities"))
                )
            ]

    has_any_filter = bool(
        active_status != "Open"
        or query.strip()
        or selected_domains
        or selected_types
        or lifecycle != "All"
        or selected_entity
        or sort_label != "Last updated"
        or not descending
    )
    if has_any_filter:
        render_reset_filters_button(key="events_reset_btn", on_reset=_reset_event_filters)

    filtered.sort(key=lambda e: _event_sort_key(e, sort_label), reverse=descending)

    new_count = sum(1 for e in filtered if classify_event(e)[1] == "new")
    dev_count = sum(1 for e in filtered if classify_event(e)[1] == "developing")
    avg_sources = (
        sum(safe_int(e.get("source_count")) for e in filtered) / len(filtered)
        if filtered
        else 0.0
    )

    render_metric_ledger(
        [
            ("Matching", format_number(len(filtered)), "accent", f"{active_status.lower()} view"),
            ("New", format_number(new_count), "", "single-batch origin"),
            ("Developing", format_number(dev_count), "", "multi-round activity"),
            ("Avg sources", f"{avg_sources:.1f}" if filtered else "—", "", "per event"),
        ]
    )

    if not filtered:
        render_empty_state(
            "No events match the current filters",
            "Reset filters above to broaden your view.",
        )
        return

    page_key = "events_page_num"
    filter_sig = (
        active_status,
        query,
        tuple(selected_domains),
        tuple(selected_types),
        lifecycle,
        selected_entity,
        sort_label,
        descending,
    )
    sync_pagination_filter(page_key, filter_sig)
    current_page = st.session_state.get(page_key, 1)
    page_items, clamped, total_pages, start = paginate(filtered, current_page, EVENTS_PER_PAGE)
    st.session_state[page_key] = clamped

    st.caption(f"Showing {start + 1}–{start + len(page_items)} of {len(filtered)} events")
    for event in page_items:
        render_event_card(event)

    render_pagination(page_key, clamped, total_pages)
