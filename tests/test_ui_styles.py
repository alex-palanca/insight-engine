import ast
from pathlib import Path
import tomllib

import altair as alt
import pandas as pd

from ui.styles import THEMES, build_css, style_altair_chart

ROOT_DIR = Path(__file__).resolve().parents[1]
UI_DIR = ROOT_DIR / "ui"
CONFIG_PATH = ROOT_DIR / ".streamlit" / "config.toml"


def test_config_toml_uses_native_dual_theme_without_forced_base():
    cfg = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    theme = cfg["theme"]
    assert "base" not in theme, "Do not hardcode theme.base when defining native dark & light themes"
    assert "font" in theme
    assert "headingFont" in theme
    assert "codeFont" in theme
    assert theme["dark"]["backgroundColor"] == "#141413"
    assert theme["dark"]["sidebar"]["backgroundColor"] == "#10100F"
    assert theme["light"]["backgroundColor"] == "#F6F3EC"
    assert theme["light"]["sidebar"]["backgroundColor"] == "#EFECE4"
    assert cfg["client"]["toolbarMode"] == "viewer"


def test_both_themes_style_lateral_arrows_centered_brand_and_mobile():
    for theme_name in ("ink", "paper"):
        css = build_css(theme_name)
        assert THEMES[theme_name]["bg"] in css
        assert THEMES[theme_name]["text"] in css
        assert THEMES[theme_name]["accent"] in css

        # Always-visible high-contrast lateral menu arrow/buttons
        assert "stSidebarCollapseButton" in css
        assert "stExpandSidebarButton" in css
        assert "visibility: visible !important;" in css
        assert "opacity: 1 !important;" in css
        assert "border: 1px solid var(--border-strong) !important;" in css

        # Centered ISOLATE + Intelligence Desk brand in sidebar
        assert ".sidebar-brand" in css
        assert "text-align: center;" in css

        # Mobile ergonomics + scroll-fade cue + no iOS auto-zoom
        assert "max-width: 768px" in css
        assert "max-width: 520px" in css
        assert "font-size: 16px" in css
        assert ".st-key-mobile_nav" in css
        assert "mask-image: linear-gradient" in css
        assert "overflow-wrap: anywhere" in css

        # Fluid full-width desktop container & briefing reader (adapts to sidebar toggle)
        assert "max-width: 100% !important;" in css
        assert "max-width: 1340px" not in css
        assert "max-width: 760px" not in css

        # Clear Streamlit 1.58's 3.75rem fixed top bar on desktop, mobile, and anchor jumps
        assert "padding: 4.5rem 2.2rem 3.25rem !important;" in css
        assert "padding: 4.25rem 0.85rem 2.5rem !important;" in css
        assert "scroll-margin-top: 4.5rem;" in css

        # Native Settings menu must remain accessible (do not hide #MainMenu)
        assert "#MainMenu" not in css
        # No AI spotlight gradients
        assert "radial-gradient" not in css


def test_top_bar_masthead_css_states_and_escaping():
    for theme_name in ("ink", "paper"):
        css = build_css(theme_name, active_page="Briefings", active_group="Desk")
        assert '[data-testid="stHeader"]' in css
        assert "border-bottom: 1px solid var(--border-soft) !important;" in css
        # No SVG emblem anywhere in the masthead CSS
        assert "data:image/svg+xml" not in css
        assert "first-child::before" not in css
        # Collapsed desktop top bar shows clean sans-serif bold wordmark + context
        assert 'content: "ISOLATE";' in css
        assert "font-family: var(--font-sans);" in css
        assert "font-weight: 700;" in css
        assert 'content: "Intelligence Desk  ·  Briefings";' in css
        # Expanded desktop state replaces duplicate wordmark with compact breadcrumb
        assert 'aria-expanded="true"' in css
        assert 'content: "Desk  /  Briefings";' in css
        assert "margin-left: 2.2rem;" in css
        assert "border-left: none;" in css
        assert "content: none !important;" in css
        # Compact mid-desktop & mobile suppression rules exist
        assert "@media (min-width: 769px) and (max-width: 980px)" in css
        mobile_block = css.split("@media (max-width: 768px)", 1)[1]
        assert '[data-testid="stToolbar"] > div > div:first-child::after' in mobile_block
        assert "content: none !important;" in mobile_block

    escaped_css = build_css(
        "ink",
        active_page='Brief"ings\\Test',
        active_group='Desk "A"',
    )
    assert 'Intelligence Desk  ·  Brief\\"ings\\\\Test' in escaped_css
    assert 'Desk \\"A\\"  /  Brief\\"ings\\\\Test' in escaped_css


def test_style_altair_chart_for_both_themes_with_bottom_legend():
    df = pd.DataFrame({"x": ["a", "b"], "y": [1, 2], "c": ["t1", "t2"]})
    chart = alt.Chart(df).mark_bar().encode(x="x:N", y="y:Q", color="c:N")
    for theme_name in ("ink", "paper"):
        styled = style_altair_chart(chart, theme_name)
        spec = styled.to_dict()
        assert spec["config"]["background"] == "transparent"
        assert spec["config"]["axis"]["labelColor"] == THEMES[theme_name]["muted"]
        assert spec["config"]["title"]["color"] == THEMES[theme_name]["text"]
        assert spec["config"]["legend"]["orient"] == "bottom"


def test_no_deprecated_use_container_width_or_st_json_or_missing_chart_theme():
    py_files = sorted(UI_DIR.rglob("*.py"))
    assert py_files

    for path in py_files:
        text = path.read_text(encoding="utf-8")
        assert "use_container_width" not in text, f"Deprecated use_container_width found in {path}"
        assert "st.json(" not in text, f"Dark-themed st.json found in {path}"

        tree = ast.parse(text, filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "altair_chart"
            ):
                kw = {k.arg: k.value for k in node.keywords}
                assert "theme" in kw and isinstance(kw["theme"], ast.Constant) and kw["theme"].value is None, (
                    f"st.altair_chart missing theme=None in {path}:{node.lineno}"
                )
                assert (
                    "width" in kw
                    and isinstance(kw["width"], ast.Constant)
                    and kw["width"].value == "stretch"
                ), f"st.altair_chart missing width='stretch' in {path}:{node.lineno}"
