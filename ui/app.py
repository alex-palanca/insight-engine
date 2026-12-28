import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from ui import services, styles
from ui.formatting import esc, format_relative_time, safe_int
from ui.views import briefings, events, pipeline, signals, sources

st.set_page_config(
    page_title="ISOLATE — Daily Intelligence",
    page_icon="I",
    layout="wide",
    initial_sidebar_state="auto",
)

DESK_NAV = [
    ("Briefings", ":material/article: Briefings"),
    ("Events", ":material/hub: Events"),
    ("Signals", ":material/bolt: Signals"),
]
OPS_NAV = [
    ("Sources", ":material/rss_feed: Sources"),
    ("Pipeline", ":material/monitoring: Pipeline"),
]
PAGE_KEYS = [k for k, _ in DESK_NAV + OPS_NAV]
PAGE_BY_SLUG = {k.lower(): k for k in PAGE_KEYS}


def _bootstrap_from_query_params() -> None:
    """Hydrate initial navigation state from URL query params on first run."""
    if st.session_state.get("_qp_bootstrapped"):
        return
    st.session_state["_qp_bootstrapped"] = True

    qp_page = str(st.query_params.get("page", "")).lower()
    if qp_page in PAGE_BY_SLUG:
        st.session_state["page"] = PAGE_BY_SLUG[qp_page]
    elif "page" not in st.session_state or st.session_state["page"] not in PAGE_KEYS:
        st.session_state["page"] = "Briefings"

    qp_edition = st.query_params.get("edition")
    if qp_edition and "briefing_edition" not in st.session_state:
        st.session_state["pending_edition_date"] = str(qp_edition)

    qp_event = st.query_params.get("event")
    if qp_event:
        ev_id = safe_int(qp_event, default=-1)
        if ev_id >= 0:
            st.session_state["focused_event_id"] = ev_id


def _sync_page_query_param(page_key: str) -> None:
    st.query_params["page"] = page_key.lower()
    if page_key != "Events" and "event" in st.query_params:
        del st.query_params["event"]
    if page_key != "Briefings" and "edition" in st.query_params:
        del st.query_params["edition"]


def _set_page(page_key: str) -> None:
    st.session_state["page"] = page_key
    st.session_state["mobile_nav_control"] = page_key
    if page_key != "Events":
        st.session_state.pop("focused_event_id", None)
    _sync_page_query_param(page_key)


def _on_mobile_nav_change() -> None:
    selected = st.session_state.get("mobile_nav_control")
    if selected in PAGE_KEYS:
        _set_page(selected)


def _navigate_to_event(event_id: int) -> None:
    """Cross-link callback: jump straight to Events focused on a specific event."""
    st.session_state["focused_event_id"] = int(event_id)
    st.session_state["page"] = "Events"
    st.session_state["mobile_nav_control"] = "Events"
    st.query_params["page"] = "events"
    st.query_params["event"] = str(int(event_id))


def _navigate_to_silent_sources() -> None:
    """Cross-link callback: jump from Pipeline straight to silent feeds in Sources."""
    st.session_state["sources_activity"] = "Silent (0 articles)"
    st.session_state["page"] = "Sources"
    st.session_state["mobile_nav_control"] = "Sources"
    _sync_page_query_param("Sources")


def _refresh_data() -> None:
    services.clear_all_caches()


# Bootstrap URL params & active native theme
_bootstrap_from_query_params()
if "page" not in st.session_state or st.session_state["page"] not in PAGE_KEYS:
    st.session_state["page"] = "Briefings"

active_theme = styles.resolve_theme_name()
st.session_state["theme"] = active_theme
active_page = st.session_state["page"]
ops_keys = {k for k, _ in OPS_NAV}
active_group = "Operations" if active_page in ops_keys else "Desk"
styles.inject_styles(
    active_theme,
    active_page=active_page,
    active_group=active_group,
)

# Sync mobile segmented control before instantiation
if st.session_state.get("mobile_nav_control") != st.session_state["page"]:
    st.session_state["mobile_nav_control"] = st.session_state["page"]

# Lateral menu (desktop + expandable on mobile)
with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand">'
        '<div class="sidebar-wordmark">ISOLATE</div>'
        '<div class="sidebar-tagline">Intelligence Desk</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.markdown('<div class="sidebar-section-label">Desk</div>', unsafe_allow_html=True)
    for page_key, label in DESK_NAV:
        st.button(
            label,
            key=f"nav_{page_key.lower()}",
            width="stretch",
            type="primary" if st.session_state["page"] == page_key else "secondary",
            on_click=_set_page,
            args=(page_key,),
        )

    st.markdown('<div class="sidebar-section-label" style="margin-top:0.85rem;">Operations</div>', unsafe_allow_html=True)
    for page_key, label in OPS_NAV:
        st.button(
            label,
            key=f"nav_{page_key.lower()}",
            width="stretch",
            type="primary" if st.session_state["page"] == page_key else "secondary",
            on_click=_set_page,
            args=(page_key,),
        )

    st.markdown("---")
    st.button(
        ":material/refresh: Refresh data",
        key="refresh_data_btn",
        width="stretch",
        on_click=_refresh_data,
    )
    theme_display = "Paper" if active_theme == "paper" else "Ink"
    st.markdown(
        f'<div class="sidebar-theme-note">Theme: {esc(theme_display)} · switch in ⋮ Settings</div>',
        unsafe_allow_html=True,
    )

# Compact smartphone top navigation bar (hidden >= 769px via CSS)
with st.container(key="mobile_nav"):
    with st.container(
        horizontal=True,
        horizontal_alignment="distribute",
        vertical_alignment="center",
        gap="small",
    ):
        st.markdown(
            '<div class="mobile-brand">'
            '<span class="mobile-wordmark">ISOLATE</span>'
            f'<span class="mobile-env">{esc(services.get_active_environment())}</span>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.button(
            "",
            icon=":material/refresh:",
            help="Refresh data",
            key="mobile_refresh_btn",
            on_click=_refresh_data,
        )

    st.segmented_control(
        "Navigate",
        PAGE_KEYS,
        required=True,
        label_visibility="collapsed",
        width="stretch",
        key="mobile_nav_control",
        on_change=_on_mobile_nav_change,
    )

# Dispatch active page FIRST so DB/S3 health check never delays first paint
if active_page == "Briefings":
    briefings.render_briefings_page(on_open_event=_navigate_to_event)
elif active_page == "Events":
    events.render_events_page()
elif active_page == "Signals":
    signals.render_signals_page(on_open_event=_navigate_to_event)
elif active_page == "Sources":
    sources.render_sources_page()
elif active_page == "Pipeline":
    pipeline.render_pipeline_page(on_inspect_silent=lambda: _navigate_to_silent_sources())
else:
    briefings.render_briefings_page(on_open_event=_navigate_to_event)

# Populate truthful live health footer in sidebar after main content renders
health = services.get_system_health()
db_ok = bool(health.get("db_ok"))
s3_ok = bool(health.get("s3_ok"))
env_label = health.get("environment") or "prod"

if db_ok and s3_ok:
    dot_cls = "sage"
    status_text = f"Connected · {env_label}"
elif db_ok or s3_ok:
    dot_cls = "brass"
    missing = "S3 offline" if db_ok else "DB offline"
    status_text = f"Degraded · {missing}"
else:
    dot_cls = "crimson"
    status_text = "Offline"

detail_parts = []
if health.get("last_run_at"):
    run_status = str(health.get("last_run_status") or "run").lower()
    detail_parts.append(f"Last {run_status} {format_relative_time(health['last_run_at'])}")
else:
    detail_parts.append(f"DB: {'ok' if db_ok else 'down'} · S3: {'ok' if s3_ok else 'down'}")

with st.sidebar:
    st.markdown(
        '<div class="health-footer">'
        f'<div class="health-row"><span class="health-dot {dot_cls}"></span><span>{esc(status_text)}</span></div>'
        f'<div class="health-detail">{esc(" · ".join(detail_parts))}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
