from __future__ import annotations

import textwrap

import altair as alt
import streamlit as st

THEMES: dict[str, dict[str, str]] = {
    "ink": {
        "name": "Ink",
        "color_scheme": "dark",
        "bg": "#141413",
        "sidebar": "#10100F",
        "surface": "#1B1B19",
        "elevated": "#22221F",
        "table_stripe": "#181816",
        "border": "#2C2B27",
        "border_soft": "#23221F",
        "border_strong": "#4A4842",
        "text": "#ECEAE4",
        "text_2": "#B5B1A8",
        "muted": "#8A857C",
        "accent": "#D96B43",
        "on_accent": "#FFFFFF",
        "accent_soft": "rgba(217, 107, 67, 0.16)",
        "brass": "#C99A49",
        "brass_soft": "rgba(201, 154, 73, 0.15)",
        "sage": "#6B9E78",
        "sage_soft": "rgba(107, 158, 120, 0.15)",
        "slate": "#7A99B8",
        "slate_soft": "rgba(122, 153, 184, 0.15)",
        "crimson": "#C95B5B",
        "crimson_soft": "rgba(201, 91, 91, 0.15)",
        "shadow": "0 4px 14px rgba(0, 0, 0, 0.35)",
    },
    "paper": {
        "name": "Paper",
        "color_scheme": "light",
        "bg": "#F6F3EC",
        "sidebar": "#EFECE4",
        "surface": "#FCFBF8",
        "elevated": "#F2EFE7",
        "table_stripe": "#F4F1E9",
        "border": "#DED9CE",
        "border_soft": "#E8E4DA",
        "border_strong": "#B7B0A2",
        "text": "#1A1917",
        "text_2": "#4A4741",
        "muted": "#6E6960",
        "accent": "#B84A27",
        "on_accent": "#FFFFFF",
        "accent_soft": "rgba(184, 74, 39, 0.11)",
        "brass": "#9E6E1D",
        "brass_soft": "rgba(158, 110, 29, 0.11)",
        "sage": "#3E7550",
        "sage_soft": "rgba(62, 117, 80, 0.11)",
        "slate": "#3F6282",
        "slate_soft": "rgba(63, 98, 130, 0.11)",
        "crimson": "#A83838",
        "crimson_soft": "rgba(168, 56, 56, 0.11)",
        "shadow": "0 4px 14px rgba(26, 25, 23, 0.10)",
    },
}


def resolve_theme_name() -> str:
    """Resolve active palette from session override (tests) or native Streamlit context."""
    override = st.session_state.get("_theme_override")
    if override in THEMES:
        return override
    ctx_theme = getattr(getattr(st.context, "theme", None), "type", None)
    if ctx_theme == "light":
        return "paper"
    return "ink"


def get_theme_tokens(theme_name: str = "ink") -> dict[str, str]:
    return THEMES.get(theme_name, THEMES["ink"])


def _escape_css_content(value: str) -> str:
    """Normalize whitespace and escape characters for safe CSS content strings."""
    normalized = " ".join(str(value or "").split())
    return normalized.replace("\\", "\\\\").replace('"', '\\"')


def build_css(
    theme_name: str = "ink",
    active_page: str = "",
    active_group: str = "",
) -> str:
    """Build lightweight editorial CSS that complements Streamlit 1.58 native theming."""
    t = get_theme_tokens(theme_name)
    page_css = _escape_css_content(active_page)
    group_css = _escape_css_content(active_group)
    closed_meta = f"Intelligence Desk  ·  {page_css}" if page_css else "Intelligence Desk"
    closed_meta_compact = page_css if page_css else "Intelligence Desk"
    open_crumb = (
        f"{group_css}  /  {page_css}"
        if (group_css and page_css)
        else (page_css or "Intelligence Desk")
    )

    return textwrap.dedent(
        f"""
        <style>
        :root {{
            --bg: {t["bg"]};
            --sidebar: {t["sidebar"]};
            --surface: {t["surface"]};
            --elevated: {t["elevated"]};
            --table-stripe: {t["table_stripe"]};
            --border: {t["border"]};
            --border-soft: {t["border_soft"]};
            --border-strong: {t["border_strong"]};
            --text: {t["text"]};
            --text-2: {t["text_2"]};
            --muted: {t["muted"]};
            --accent: {t["accent"]};
            --on-accent: {t["on_accent"]};
            --accent-soft: {t["accent_soft"]};
            --brass: {t["brass"]};
            --brass-soft: {t["brass_soft"]};
            --sage: {t["sage"]};
            --sage-soft: {t["sage_soft"]};
            --slate: {t["slate"]};
            --slate-soft: {t["slate_soft"]};
            --crimson: {t["crimson"]};
            --crimson-soft: {t["crimson_soft"]};
            --shadow: {t["shadow"]};
            --font-serif: "Newsreader", Georgia, "Times New Roman", serif;
            --font-sans: "IBM Plex Sans", system-ui, -apple-system, sans-serif;
            --font-mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
        }}

        html,
        body,
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            overflow-x: clip;
        }}

        [data-testid="stMainBlockContainer"],
        .block-container {{
            width: 100% !important;
            max-width: 100% !important;
            margin: 0 auto !important;
            padding: 4.5rem 2.2rem 3.25rem !important;
        }}

        /* Keep footer hidden while preserving top-right Settings menu (native Light/Dark switch) */
        footer {{
            visibility: hidden;
        }}

        /* ------------------------------------------------------------------ */
        /* Always-Visible High-Contrast Lateral Menu (Sidebar) Arrow Buttons   */
        /* ------------------------------------------------------------------ */

        [data-testid="stSidebarCollapseButton"] {{
            display: inline-flex !important;
            visibility: visible !important;
            opacity: 1 !important;
        }}

        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="stExpandSidebarButton"] {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            visibility: visible !important;
            opacity: 1 !important;
            min-width: 2.35rem !important;
            min-height: 2.35rem !important;
            border-radius: 6px !important;
            border: 1px solid var(--border-strong) !important;
            background: var(--surface) !important;
            color: var(--text) !important;
            box-shadow: var(--shadow) !important;
            transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
        }}

        [data-testid="stSidebarCollapseButton"] button:hover,
        [data-testid="stExpandSidebarButton"]:hover {{
            background: var(--elevated) !important;
            border-color: var(--accent) !important;
            color: var(--accent) !important;
        }}

        [data-testid="stSidebarCollapseButton"] button *,
        [data-testid="stExpandSidebarButton"] *,
        [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
        [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {{
            color: inherit !important;
            fill: currentColor !important;
            opacity: 1 !important;
        }}

        /* ------------------------------------------------------------------ */
        /* Persistent Top Bar Masthead (Adaptive Brand & Context Breadcrumb)   */
        /* ------------------------------------------------------------------ */

        [data-testid="stHeader"] {{
            background: var(--bg) !important;
            border-bottom: 1px solid var(--border-soft) !important;
        }}

        [data-testid="stToolbar"] > div {{
            justify-content: flex-start !important;
            align-items: center !important;
        }}

        [data-testid="stToolbar"] > div > div:first-child {{
            display: flex !important;
            align-items: center !important;
            min-width: 0;
        }}

        [data-testid="stToolbar"] > div > div:last-child {{
            order: 2 !important;
            margin-left: auto !important;
            flex-shrink: 0 !important;
        }}

        @media (min-width: 769px) {{
            [data-testid="stToolbar"] > div > div:first-child > div {{
                order: 0;
            }}

            [data-testid="stToolbar"] > div > div:first-child::after {{
                content: "ISOLATE";
                order: 1;
                display: inline-flex;
                align-items: center;
                flex-shrink: 0;
                margin-left: 0.85rem;
                padding-left: 0.85rem;
                border-left: 1px solid var(--border);
                height: 20px;
                font-family: var(--font-sans);
                font-size: 0.92rem;
                font-weight: 700;
                letter-spacing: 0.2em;
                line-height: 1;
                color: var(--text);
                white-space: nowrap;
            }}

            [data-testid="stToolbar"] > div::after {{
                content: "{closed_meta}";
                order: 1;
                display: inline-flex;
                align-items: center;
                margin-left: 0.85rem;
                padding-left: 0.85rem;
                border-left: 1px solid var(--border-soft);
                height: 16px;
                min-width: 0;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
                font-family: var(--font-sans);
                font-size: 0.75rem;
                font-weight: 500;
                letter-spacing: 0.03em;
                color: var(--muted);
            }}

            [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="true"]) [data-testid="stToolbar"] > div > div:first-child::after {{
                content: none !important;
                display: none !important;
            }}

            [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="true"]) [data-testid="stToolbar"] > div::after {{
                content: "{open_crumb}";
                margin-left: 2.2rem;
                padding-left: 0;
                border-left: none;
                height: 15px;
                font-family: var(--font-mono);
                font-size: 0.7rem;
                font-weight: 500;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                color: var(--muted);
            }}
        }}

        @media (min-width: 769px) and (max-width: 980px) {{
            [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stToolbar"] > div::after {{
                content: "{closed_meta_compact}";
            }}
        }}

        /* ------------------------------------------------------------------ */
        /* Sidebar Brand (Centered) & Grouped Navigation                       */
        /* ------------------------------------------------------------------ */

        [data-testid="stSidebarHeader"] {{
            padding-bottom: 0.25rem !important;
        }}

        [data-testid="stSidebarUserContent"] {{
            padding: 0.55rem 1rem 1.25rem !important;
        }}

        [data-testid="stSidebar"] hr {{
            border-color: var(--border-soft) !important;
            margin: 0.95rem 0 !important;
        }}

        .sidebar-brand {{
            text-align: center;
            padding: 0.35rem 0.25rem 0.5rem;
        }}

        .sidebar-wordmark {{
            font-family: var(--font-sans);
            font-size: 1.28rem;
            font-weight: 700;
            letter-spacing: 0.22em;
            padding-left: 0.22em;
            line-height: 1.1;
            color: var(--text);
            text-align: center;
        }}

        .sidebar-tagline {{
            margin-top: 0.28rem;
            font-family: var(--font-sans);
            font-size: 0.74rem;
            letter-spacing: 0.06em;
            color: var(--muted);
            text-align: center;
        }}

        .sidebar-section-label {{
            font-family: var(--font-sans);
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--muted);
            padding: 0 0.25rem;
            margin: 0.25rem 0 0.4rem;
        }}

        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {{
            width: 100%;
            min-height: 2.3rem;
            justify-content: flex-start !important;
            border: 1px solid transparent !important;
            border-radius: 6px !important;
            background: transparent !important;
            color: var(--text-2) !important;
            font-size: 0.87rem !important;
            font-weight: 500 !important;
            padding: 0.4rem 0.65rem !important;
        }}

        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {{
            background: var(--elevated) !important;
            color: var(--text) !important;
            border-color: var(--border-soft) !important;
        }}

        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {{
            width: 100%;
            min-height: 2.3rem;
            justify-content: flex-start !important;
            background: var(--accent-soft) !important;
            color: var(--accent) !important;
            border: 1px solid transparent !important;
            border-radius: 6px !important;
            font-size: 0.87rem !important;
            font-weight: 600 !important;
            padding: 0.4rem 0.65rem !important;
        }}

        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] * {{
            color: var(--accent) !important;
        }}

        .sidebar-theme-note {{
            margin-top: 0.45rem;
            font-family: var(--font-sans);
            font-size: 0.72rem;
            color: var(--muted);
            text-align: center;
        }}

        .health-footer {{
            margin-top: 0.85rem;
            padding: 0.65rem 0.75rem;
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            background: var(--surface);
        }}

        .health-row {{
            display: flex;
            align-items: center;
            gap: 0.45rem;
            font-family: var(--font-sans);
            font-size: 0.78rem;
            font-weight: 500;
            color: var(--text);
        }}

        .health-dot {{
            width: 7px;
            height: 7px;
            border-radius: 50%;
            flex-shrink: 0;
            display: inline-block;
        }}

        .health-dot.sage {{ background: var(--sage); }}
        .health-dot.brass {{ background: var(--brass); }}
        .health-dot.crimson {{ background: var(--crimson); }}

        .health-detail {{
            margin-top: 0.3rem;
            font-family: var(--font-mono);
            font-size: 0.66rem;
            color: var(--muted);
            line-height: 1.4;
            font-variant-numeric: tabular-nums;
        }}

        /* ------------------------------------------------------------------ */
        /* Mobile Top Navigation Bar (hidden on desktop)                       */
        /* ------------------------------------------------------------------ */

        .mobile-brand {{
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }}

        .mobile-wordmark {{
            font-family: var(--font-sans);
            font-size: 1.02rem;
            font-weight: 700;
            letter-spacing: 0.18em;
            line-height: 1;
            color: var(--text);
        }}

        .mobile-env {{
            font-family: var(--font-mono);
            font-size: 0.62rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--muted);
        }}

        @media (min-width: 769px) {{
            .st-key-mobile_nav {{
                display: none !important;
            }}
        }}

        /* Clean Vega-Lite tooltips matching active native theme */
        #vg-tooltip-element {{
            background: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            box-shadow: var(--shadow) !important;
            font-family: var(--font-sans) !important;
            font-size: 0.78rem !important;
            border-radius: 5px !important;
        }}

        #vg-tooltip-element td.key {{
            color: var(--muted) !important;
        }}

        #vg-tooltip-element td.value {{
            color: var(--text) !important;
        }}

        /* Subtle editorial widget label refinement */
        [data-testid="stWidgetLabel"] p,
        [data-testid="stWidgetLabel"] span {{
            font-family: var(--font-sans) !important;
            font-size: 0.76rem !important;
            font-weight: 500 !important;
            color: var(--muted) !important;
        }}

        /* ------------------------------------------------------------------ */
        /* Page Header & Compact Briefing Masthead                             */
        /* ------------------------------------------------------------------ */

        .page-header {{
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 1.25rem;
            padding-bottom: 0.85rem;
            margin-bottom: 1rem;
            border-bottom: 1px solid var(--border);
        }}

        .page-title {{
            margin: 0 !important;
            padding: 0 !important;
            border: none !important;
            font-family: var(--font-serif) !important;
            font-size: clamp(1.75rem, 3vw, 2.3rem) !important;
            font-weight: 500 !important;
            letter-spacing: -0.02em;
            line-height: 1.08 !important;
            color: var(--text) !important;
        }}

        .page-subtitle {{
            margin-top: 0.35rem;
            max-width: 100%;
            font-family: var(--font-sans);
            font-size: 0.88rem;
            line-height: 1.48;
            color: var(--muted);
        }}

        .page-right-meta {{
            font-family: var(--font-mono);
            font-size: 0.72rem;
            color: var(--muted);
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }}

        .dateline {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.35rem 0.65rem;
            padding: 0.45rem 0 0.75rem;
            margin-bottom: 0.45rem;
            border-bottom: 1px solid var(--border-soft);
            font-family: var(--font-mono);
            font-size: 0.72rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}

        .dateline strong {{
            color: var(--text);
            font-weight: 500;
        }}

        .focused-banner {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.5rem 0.8rem;
            border-left: 3px solid var(--accent);
            background: var(--accent-soft);
            border-radius: 0 5px 5px 0;
            font-family: var(--font-sans);
            font-size: 0.84rem;
            color: var(--text);
            margin-bottom: 0.5rem;
        }}

        /* ------------------------------------------------------------------ */
        /* Hairline Metric Ledger                                              */
        /* ------------------------------------------------------------------ */

        .ledger {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            border-top: 1px solid var(--border);
            border-bottom: 1px solid var(--border);
            margin: 0.55rem 0 1.15rem;
        }}

        .ledger-cell {{
            padding: 0.75rem 0.95rem;
            border-right: 1px solid var(--border-soft);
            min-width: 0;
        }}

        .ledger-cell:first-child {{
            padding-left: 0.1rem;
        }}

        .ledger-cell:last-child {{
            border-right: none;
        }}

        .ledger-label {{
            font-family: var(--font-sans);
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: var(--muted);
        }}

        .ledger-value {{
            margin-top: 0.25rem;
            font-family: var(--font-serif);
            font-size: 1.48rem;
            font-weight: 500;
            line-height: 1.12;
            color: var(--text);
            font-variant-numeric: tabular-nums;
            overflow-wrap: anywhere;
        }}

        .ledger-value.accent {{ color: var(--accent); }}
        .ledger-value.brass {{ color: var(--brass); }}
        .ledger-value.sage {{ color: var(--sage); }}
        .ledger-value.slate {{ color: var(--slate); }}
        .ledger-value.crimson {{ color: var(--crimson); }}

        .ledger-caption {{
            margin-top: 0.2rem;
            font-family: var(--font-sans);
            font-size: 0.73rem;
            color: var(--muted);
        }}

        /* ------------------------------------------------------------------ */
        /* Briefing Reader & Edition Desk                                      */
        /* ------------------------------------------------------------------ */

        .briefing-prose,
        .st-key-briefing_prose {{
            width: 100%;
            max-width: 100%;
            padding: 1.75rem 2.25rem 2rem;
            background: var(--surface);
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            overflow-wrap: anywhere;
            word-break: break-word;
        }}

        .briefing-prose h1,
        .st-key-briefing_prose h1 {{
            scroll-margin-top: 4.5rem;
            font-family: var(--font-serif) !important;
            font-size: 1.9rem !important;
            font-weight: 600 !important;
            line-height: 1.18 !important;
            letter-spacing: -0.015em;
            color: var(--text) !important;
            margin: 0 0 1.15rem !important;
            padding-bottom: 0.7rem !important;
            border-bottom: 1px solid var(--border) !important;
        }}

        .briefing-prose h2,
        .st-key-briefing_prose h2 {{
            scroll-margin-top: 4.5rem;
            font-family: var(--font-serif) !important;
            font-size: 1.34rem !important;
            font-weight: 600 !important;
            line-height: 1.25 !important;
            color: var(--text) !important;
            margin: 1.75rem 0 0.65rem !important;
            padding-bottom: 0.28rem !important;
            border-bottom: 1px solid var(--border-soft) !important;
        }}

        .briefing-prose h3,
        .st-key-briefing_prose h3 {{
            scroll-margin-top: 4.5rem;
            font-family: var(--font-serif) !important;
            font-size: 1.1rem !important;
            font-weight: 600 !important;
            line-height: 1.3 !important;
            color: var(--text) !important;
            margin: 1.2rem 0 0.35rem !important;
        }}

        .briefing-prose p,
        .briefing-prose li,
        .st-key-briefing_prose p,
        .st-key-briefing_prose li {{
            font-family: var(--font-sans) !important;
            font-size: clamp(0.94rem, 0.91rem + 0.12vw, 1.03rem) !important;
            line-height: 1.72 !important;
            color: var(--text-2) !important;
        }}

        .briefing-prose strong,
        .st-key-briefing_prose strong {{
            color: var(--text) !important;
            font-weight: 600;
        }}

        .briefing-prose a,
        .st-key-briefing_prose a {{
            color: var(--accent) !important;
            text-decoration: none;
            border-bottom: 1px solid transparent;
        }}

        .briefing-prose a:hover,
        .st-key-briefing_prose a:hover {{
            border-bottom-color: var(--accent);
        }}

        .desk-panel {{
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            background: var(--surface);
            padding: 0.95rem 1.05rem;
            margin-bottom: 0.85rem;
        }}

        .desk-title {{
            font-family: var(--font-sans);
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--muted);
            margin-bottom: 0.55rem;
            padding-bottom: 0.38rem;
            border-bottom: 1px solid var(--border-soft);
        }}

        .desk-anchor {{
            display: block;
            padding: 0.4rem 0;
            border-bottom: 1px solid var(--border-soft);
            font-family: var(--font-sans);
            font-size: 0.84rem;
            font-weight: 500;
            color: var(--text-2);
            text-decoration: none;
        }}

        .desk-anchor:last-child {{
            border-bottom: none;
            padding-bottom: 0.05rem;
        }}

        .desk-anchor:hover {{
            color: var(--accent);
        }}

        /* ------------------------------------------------------------------ */
        /* Editorial Cards (Restrained Terracotta + Stone Hierarchy)           */
        /* ------------------------------------------------------------------ */

        .editorial-card {{
            position: relative;
            background: var(--surface);
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            padding: 0.98rem 1.15rem 0.88rem;
            margin-bottom: 0.68rem;
            min-width: 0;
            transition: border-color 120ms ease, background 120ms ease;
        }}

        .editorial-card:hover {{
            border-color: var(--border);
            background: var(--elevated);
        }}

        .editorial-card.edge-new {{ border-left: 3px solid var(--accent); }}
        .editorial-card.edge-developing {{ border-left: 3px solid var(--border-strong); }}
        .editorial-card.edge-closed {{ border-left: 3px solid var(--border); opacity: 0.84; }}
        .editorial-card.edge-signal {{ border-left: 3px solid var(--border-strong); }}
        .editorial-card.edge-wip {{ border-left: 3px solid var(--brass); }}

        .card-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.35rem 0.8rem;
            margin-bottom: 0.42rem;
        }}

        .card-meta-line {{
            font-family: var(--font-sans);
            font-size: 0.74rem;
            color: var(--muted);
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.25rem 0.45rem;
            font-variant-numeric: tabular-nums;
            min-width: 0;
            overflow-wrap: anywhere;
        }}

        .card-badges {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.35rem;
        }}

        .badge {{
            display: inline-flex;
            align-items: center;
            padding: 0.14rem 0.44rem;
            border-radius: 3px;
            font-family: var(--font-mono);
            font-size: 0.62rem;
            font-weight: 500;
            letter-spacing: 0.03em;
            text-transform: uppercase;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }}

        .badge-new,
        .badge-high,
        .badge-accent {{
            background: var(--accent-soft);
            color: var(--accent);
        }}

        .badge-sage {{
            background: var(--sage-soft);
            color: var(--sage);
        }}

        .badge-crimson {{
            background: var(--crimson-soft);
            color: var(--crimson);
        }}

        .badge-brass,
        .badge-wip {{
            background: var(--brass-soft);
            color: var(--brass);
        }}

        .badge-neutral,
        .badge-developing,
        .badge-closed,
        .badge-signal,
        .badge-mid,
        .badge-low {{
            background: var(--elevated);
            color: var(--text-2);
            border: 1px solid var(--border-soft);
        }}

        .card-headline {{
            font-family: var(--font-serif);
            font-size: 1.2rem;
            font-weight: 600;
            line-height: 1.26;
            color: var(--text);
            margin-bottom: 0.38rem;
            overflow-wrap: anywhere;
            word-break: break-word;
        }}

        .card-headline.compact {{
            font-size: 1.07rem;
        }}

        .card-headline a {{
            color: var(--text);
            text-decoration: none;
        }}

        .card-headline a:hover {{
            color: var(--accent);
        }}

        .card-body {{
            font-family: var(--font-sans);
            font-size: 0.89rem;
            line-height: 1.58;
            color: var(--text-2);
            margin-bottom: 0.48rem;
            overflow-wrap: anywhere;
            word-break: break-word;
        }}

        .card-callout {{
            margin: 0.5rem 0 0.55rem;
            padding: 0.48rem 0.75rem;
            border-left: 2px solid var(--accent);
            background: var(--elevated);
            border-radius: 0 4px 4px 0;
            font-size: 0.84rem;
            line-height: 1.48;
            color: var(--text-2);
            overflow-wrap: anywhere;
        }}

        .card-callout strong {{
            color: var(--text);
            font-weight: 600;
            margin-right: 0.35rem;
        }}

        .card-justification {{
            margin: 0.3rem 0 0.45rem;
            padding-left: 0.68rem;
            border-left: 2px solid var(--border);
            font-family: var(--font-sans);
            font-size: 0.82rem;
            font-style: italic;
            line-height: 1.48;
            color: var(--muted);
            overflow-wrap: anywhere;
        }}

        /* Read-only metadata rendered as clean text (never box-like fake buttons) */
        .inline-meta-list {{
            margin: 0.38rem 0 0.15rem;
            font-family: var(--font-sans);
            font-size: 0.77rem;
            line-height: 1.5;
            color: var(--muted);
            overflow-wrap: anywhere;
        }}

        .inline-meta-key {{
            font-weight: 600;
            color: var(--text-2);
            margin-right: 0.38rem;
        }}

        .card-foot {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.4rem 0.85rem;
            margin-top: 0.55rem;
            padding-top: 0.48rem;
            border-top: 1px solid var(--border-soft);
            font-family: var(--font-mono);
            font-size: 0.68rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}

        .editorial-link {{
            color: var(--accent);
            text-decoration: none;
            font-family: var(--font-sans);
            font-size: 0.78rem;
            font-weight: 500;
            white-space: nowrap;
        }}

        .editorial-link:hover {{
            text-decoration: underline;
        }}

        /* ------------------------------------------------------------------ */
        /* Theme-Native Editorial Tables & Code Blocks                         */
        /* ------------------------------------------------------------------ */

        .editorial-table-wrap {{
            width: 100%;
            overflow-x: auto;
            -webkit-overflow-scrolling: touch;
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            background: var(--surface);
            margin-bottom: 1rem;
        }}

        .editorial-table {{
            width: 100%;
            border-collapse: collapse;
            font-family: var(--font-sans);
            font-size: 0.83rem;
            color: var(--text-2);
            min-width: 620px;
        }}

        .editorial-table thead th {{
            text-align: left;
            padding: 0.58rem 0.78rem;
            background: var(--elevated);
            color: var(--muted);
            border-bottom: 1px solid var(--border);
            font-family: var(--font-sans);
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            white-space: nowrap;
        }}

        .editorial-table thead th.num,
        .editorial-table tbody td.num {{
            text-align: right;
            font-family: var(--font-mono);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}

        .editorial-table tbody td {{
            padding: 0.6rem 0.78rem;
            border-bottom: 1px solid var(--border-soft);
            vertical-align: middle;
        }}

        .editorial-table tbody tr:last-child td {{
            border-bottom: none;
        }}

        .editorial-table tbody tr:nth-child(even) td {{
            background: var(--table-stripe);
        }}

        .tbl-name {{
            color: var(--text);
            font-weight: 500;
            white-space: nowrap;
        }}

        .editorial-code {{
            margin: 0.2rem 0 0;
            padding: 0.85rem 1rem;
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            background: var(--bg);
            color: var(--text-2);
            font-family: var(--font-mono);
            font-size: 0.73rem;
            line-height: 1.5;
            overflow-x: auto;
            -webkit-overflow-scrolling: touch;
            white-space: pre;
        }}

        .pager-label {{
            font-family: var(--font-mono);
            font-size: 0.74rem;
            color: var(--muted);
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
            padding: 0 0.25rem;
        }}

        /* ------------------------------------------------------------------ */
        /* Compact 5-Dimension Horizontal Score Strip (Detailed Mode)          */
        /* ------------------------------------------------------------------ */

        .score-strip {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.7rem;
            margin: 0.55rem 0 0.35rem;
            padding: 0.52rem 0.68rem;
            background: var(--bg);
            border: 1px solid var(--border-soft);
            border-radius: 4px;
        }}

        .score-cell-head {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 0.25rem;
            font-family: var(--font-sans);
            font-size: 0.68rem;
            color: var(--muted);
        }}

        .score-cell-val {{
            font-family: var(--font-mono);
            color: var(--text);
            font-weight: 500;
            font-variant-numeric: tabular-nums;
        }}

        .score-bar-track {{
            height: 3px;
            background: var(--border);
            border-radius: 2px;
            overflow: hidden;
        }}

        .score-bar-fill {{
            height: 100%;
            border-radius: 2px;
            background: var(--muted);
        }}

        .score-bar-fill.high {{ background: var(--accent); }}
        .score-bar-fill.mid {{ background: var(--border-strong); }}
        .score-bar-fill.low {{ background: var(--muted); }}

        /* ------------------------------------------------------------------ */
        /* Event Timeline Rail & Coverage List                                 */
        /* ------------------------------------------------------------------ */

        .tl-list {{
            border-left: 1px solid var(--border);
            margin: 0.4rem 0 0.25rem 0.45rem;
            padding-left: 1rem;
        }}

        .tl-entry {{
            position: relative;
            padding-bottom: 0.8rem;
        }}

        .tl-entry:last-child {{
            padding-bottom: 0.1rem;
        }}

        .tl-dot {{
            position: absolute;
            left: -1.32rem;
            top: 0.3rem;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--muted);
            border: 2px solid var(--surface);
        }}

        .tl-dot.material {{ background: var(--accent); }}
        .tl-dot.created {{ background: var(--sage); }}

        .tl-head {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.45rem;
            font-family: var(--font-mono);
            font-size: 0.69rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}

        .tl-summary {{
            margin-top: 0.2rem;
            font-family: var(--font-sans);
            font-size: 0.83rem;
            color: var(--text);
            font-weight: 500;
        }}

        .tl-delta {{
            margin-top: 0.22rem;
            font-family: var(--font-sans);
            font-size: 0.83rem;
            line-height: 1.5;
            color: var(--text-2);
            overflow-wrap: anywhere;
        }}

        .cov-row {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.48rem 0;
            border-bottom: 1px solid var(--border-soft);
        }}

        .cov-row:last-child {{
            border-bottom: none;
        }}

        .cov-main {{
            min-width: 0;
            flex: 1;
        }}

        .cov-title {{
            font-family: var(--font-sans);
            font-size: 0.86rem;
            font-weight: 500;
            color: var(--text);
            text-decoration: none;
            overflow-wrap: anywhere;
            word-break: break-word;
        }}

        .cov-title:hover {{
            color: var(--accent);
            text-decoration: underline;
        }}

        .cov-meta {{
            margin-top: 0.14rem;
            font-family: var(--font-mono);
            font-size: 0.66rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}

        /* ------------------------------------------------------------------ */
        /* Discarded Article Row (Filter Audit)                                */
        /* ------------------------------------------------------------------ */

        .discard-card {{
            background: var(--surface);
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            padding: 0.74rem 1rem;
            margin-bottom: 0.48rem;
        }}

        .discard-top {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.35rem 0.75rem;
        }}

        .discard-title {{
            font-family: var(--font-sans);
            font-size: 0.9rem;
            font-weight: 500;
            color: var(--text-2);
            text-decoration: none;
            overflow-wrap: anywhere;
            word-break: break-word;
            min-width: 0;
        }}

        .discard-title:hover {{
            color: var(--accent);
            text-decoration: underline;
        }}

        .discard-prob {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            flex-shrink: 0;
            font-family: var(--font-mono);
            font-size: 0.68rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}

        .prob-track {{
            width: 56px;
            height: 4px;
            border-radius: 2px;
            background: var(--border);
            overflow: hidden;
        }}

        .prob-fill {{
            height: 100%;
            background: var(--crimson);
        }}

        .prob-fill.mid {{
            background: var(--brass);
        }}

        .discard-meta {{
            margin-top: 0.22rem;
            font-family: var(--font-sans);
            font-size: 0.72rem;
            color: var(--muted);
        }}

        .discard-reason {{
            margin-top: 0.26rem;
            font-family: var(--font-sans);
            font-size: 0.8rem;
            color: var(--text-2);
            overflow-wrap: anywhere;
        }}

        /* ------------------------------------------------------------------ */
        /* Source Registry Cards                                               */
        /* ------------------------------------------------------------------ */

        .source-card {{
            background: var(--surface);
            border: 1px solid var(--border-soft);
            border-radius: 6px;
            padding: 0.92rem 1.05rem;
            margin-bottom: 0.68rem;
            min-width: 0;
        }}

        .source-card:hover {{
            border-color: var(--border);
            background: var(--elevated);
        }}

        .source-name {{
            font-family: var(--font-serif);
            font-size: 1.12rem;
            font-weight: 600;
            color: var(--text);
            margin: 0.22rem 0 0.42rem;
            overflow-wrap: anywhere;
        }}

        .source-stats {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.5rem;
            padding: 0.48rem 0;
            margin: 0.42rem 0;
            border-top: 1px solid var(--border-soft);
            border-bottom: 1px solid var(--border-soft);
        }}

        .source-stat-label {{
            font-family: var(--font-sans);
            font-size: 0.64rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--muted);
        }}

        .source-stat-val {{
            margin-top: 0.12rem;
            font-family: var(--font-mono);
            font-size: 0.8rem;
            font-weight: 500;
            color: var(--text);
            font-variant-numeric: tabular-nums;
        }}

        /* ------------------------------------------------------------------ */
        /* Pipeline Stage Stepper                                              */
        /* ------------------------------------------------------------------ */

        .stage-stepper {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 0.5rem;
            margin: 0.6rem 0 0.95rem;
        }}

        .stage-step {{
            border: 1px solid var(--border-soft);
            border-top: 2px solid var(--border);
            border-radius: 5px;
            background: var(--surface);
            padding: 0.68rem 0.72rem;
            min-width: 0;
        }}

        .stage-step.success {{ border-top-color: var(--sage); }}
        .stage-step.failed {{ border-top-color: var(--crimson); }}
        .stage-step.running {{ border-top-color: var(--brass); }}
        .stage-step.skipped {{ opacity: 0.58; }}

        .stage-name {{
            font-family: var(--font-sans);
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text);
        }}

        .stage-status {{
            margin-top: 0.22rem;
            font-family: var(--font-sans);
            font-size: 0.75rem;
            color: var(--muted);
        }}

        .stage-status.success {{ color: var(--sage); }}
        .stage-status.failed {{ color: var(--crimson); }}
        .stage-status.running {{ color: var(--brass); }}

        .stage-duration {{
            margin-top: 0.32rem;
            font-family: var(--font-mono);
            font-size: 0.78rem;
            font-weight: 500;
            color: var(--text);
            font-variant-numeric: tabular-nums;
        }}

        .stage-metric {{
            margin-top: 0.18rem;
            font-family: var(--font-sans);
            font-size: 0.72rem;
            color: var(--muted);
            line-height: 1.35;
            overflow-wrap: anywhere;
        }}

        /* ------------------------------------------------------------------ */
        /* Notices, Subheads & Empty States                                    */
        /* ------------------------------------------------------------------ */

        .empty-state {{
            padding: 1.85rem 1.25rem;
            border: 1px dashed var(--border);
            border-radius: 6px;
            background: var(--surface);
            text-align: center;
            margin-bottom: 0.75rem;
        }}

        .empty-title {{
            font-family: var(--font-serif);
            font-size: 1.15rem;
            font-weight: 500;
            color: var(--text);
            margin-bottom: 0.3rem;
        }}

        .empty-detail {{
            font-family: var(--font-sans);
            font-size: 0.85rem;
            color: var(--muted);
            max-width: 480px;
            margin: 0 auto;
            line-height: 1.5;
        }}

        .notice {{
            padding: 0.62rem 0.9rem;
            border-radius: 5px;
            border-left: 3px solid var(--brass);
            background: var(--brass-soft);
            color: var(--text-2);
            font-family: var(--font-sans);
            font-size: 0.83rem;
            line-height: 1.45;
            margin: 0.45rem 0 0.85rem;
        }}

        .notice.error {{
            border-left-color: var(--crimson);
            background: var(--crimson-soft);
        }}

        .notice.info {{
            border-left-color: var(--slate);
            background: var(--slate-soft);
        }}

        .section-subhead {{
            font-family: var(--font-sans);
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--muted);
            margin: 1rem 0 0.5rem;
            padding-bottom: 0.28rem;
            border-bottom: 1px solid var(--border-soft);
        }}

        /* ------------------------------------------------------------------ */
        /* Responsive Breakpoints (Tablet & Smartphone)                        */
        /* ------------------------------------------------------------------ */

        @media (max-width: 980px) {{
            .stage-stepper {{
                grid-template-columns: repeat(3, minmax(0, 1fr));
            }}
        }}

        @media (max-width: 768px) {{
            [data-testid="stToolbar"] > div > div:first-child::after,
            [data-testid="stToolbar"] > div::after {{
                content: none !important;
                display: none !important;
            }}

            [data-testid="stMainBlockContainer"],
            .block-container {{
                padding: 4.25rem 0.85rem 2.5rem !important;
            }}

            .st-key-mobile_nav {{
                margin-bottom: 0.75rem;
                padding-bottom: 0.55rem;
                border-bottom: 1px solid var(--border);
            }}

            /* Right-edge scroll-fade mask cues horizontal scrolling on narrow phones */
            .st-key-mobile_nav [data-testid="stButtonGroup"] {{
                display: flex !important;
                flex-wrap: nowrap !important;
                overflow-x: auto !important;
                -webkit-overflow-scrolling: touch;
                scrollbar-width: none;
                padding-right: 1.25rem;
                -webkit-mask-image: linear-gradient(to right, black 88%, transparent 100%);
                mask-image: linear-gradient(to right, black 88%, transparent 100%);
            }}

            .st-key-mobile_nav [data-testid="stButtonGroup"]::-webkit-scrollbar {{
                display: none;
            }}

            .st-key-mobile_nav [data-testid="stButtonGroup"] button {{
                flex-shrink: 0 !important;
                white-space: nowrap !important;
                min-height: 2.35rem !important;
                padding: 0.32rem 0.68rem !important;
            }}

            .editorial-table-wrap {{
                -webkit-mask-image: linear-gradient(to right, black 92%, transparent 100%);
                mask-image: linear-gradient(to right, black 92%, transparent 100%);
            }}

            /* Prevent iOS Safari auto-zoom on focused form controls */
            [data-testid="stTextInput"] input,
            [data-testid="stSelectbox"] input,
            [data-testid="stMultiSelect"] input {{
                font-size: 16px !important;
            }}

            [data-testid="stMain"] .stButton button,
            [data-testid="stMain"] .stDownloadButton button,
            [data-testid="stButtonGroup"] button {{
                min-height: 2.5rem;
            }}

            .page-header {{
                flex-direction: column;
                align-items: flex-start;
                gap: 0.35rem;
                padding-bottom: 0.72rem;
                margin-bottom: 0.85rem;
            }}

            .page-right-meta {{
                white-space: normal;
            }}

            .ledger {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}

            .ledger-cell:nth-child(2n) {{
                border-right: none;
            }}

            .ledger-cell:nth-child(1),
            .ledger-cell:nth-child(2) {{
                border-bottom: 1px solid var(--border-soft);
            }}

            .ledger-cell:nth-child(3) {{
                padding-left: 0.1rem;
            }}

            .briefing-prose,
            .st-key-briefing_prose {{
                padding: 1.1rem 1rem 1.3rem;
                max-width: 100%;
            }}

            .briefing-prose h1,
            .st-key-briefing_prose h1 {{
                font-size: 1.5rem !important;
            }}

            .briefing-prose h2,
            .st-key-briefing_prose h2 {{
                font-size: 1.16rem !important;
            }}

            .briefing-prose h3,
            .st-key-briefing_prose h3 {{
                font-size: 1.02rem !important;
            }}

            .editorial-card {{
                padding: 0.84rem 0.92rem 0.78rem;
            }}
        }}

        @media (max-width: 520px) {{
            .ledger-cell {{
                padding: 0.58rem 0.62rem;
            }}

            .ledger-value {{
                font-size: 1.24rem;
            }}

            .source-stats {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}

            .score-strip {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 0.5rem;
            }}

            .stage-stepper {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        </style>
        """
    )


def inject_styles(
    theme_name: str = "ink",
    active_page: str = "",
    active_group: str = "",
) -> None:
    """Inject lightweight editorial CSS aligned with the active native Streamlit theme."""
    st.markdown(
        build_css(theme_name, active_page=active_page, active_group=active_group),
        unsafe_allow_html=True,
    )


def style_altair_chart(chart: alt.Chart, theme_name: str = "ink") -> alt.Chart:
    """Apply consistent matte editorial styling with bottom legends for mobile readability."""
    t = get_theme_tokens(theme_name)
    return (
        chart.configure(background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=t["muted"],
            titleColor=t["muted"],
            gridColor=t["border_soft"],
            domainColor=t["border"],
            tickColor=t["border"],
            labelFont="IBM Plex Mono, monospace",
            labelFontSize=10,
            titleFont="IBM Plex Sans, sans-serif",
            titleFontSize=10,
            titleFontWeight="normal",
        )
        .configure_legend(
            orient="bottom",
            direction="horizontal",
            columns=2,
            title=None,
            labelColor=t["text_2"],
            labelFont="IBM Plex Sans, sans-serif",
            labelFontSize=11,
        )
        .configure_title(
            color=t["text"],
            font="Newsreader, Georgia, serif",
            fontSize=15,
            fontWeight="normal",
            anchor="start",
        )
    )
