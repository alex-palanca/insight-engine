from __future__ import annotations

import json
from datetime import UTC, datetime

import altair as alt
import pandas as pd
import streamlit as st

from ui import services
from ui.components import (
    render_code_block,
    render_empty_state,
    render_metric_ledger,
    render_notice,
    render_page_header,
    render_pipeline_stages_table,
    render_stage_stepper,
)
from ui.formatting import (
    format_duration_ms,
    format_number,
    format_relative_time,
    format_timestamp,
    parse_datetime,
    safe_dict,
    safe_int,
)
from ui.styles import get_theme_tokens, style_altair_chart


def _run_sort_timestamp(run: dict) -> datetime:
    dt = parse_datetime(run.get("started_at"))
    if dt is None:
        return datetime.min.replace(tzinfo=UTC)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _ordered_recent_runs(runs: list[dict], max_runs: int = 20) -> list[dict]:
    """Return the latest max_runs sorted chronologically (oldest -> newest)."""
    ordered = sorted(
        runs,
        key=lambda r: (_run_sort_timestamp(r), safe_int(r.get("run_id"))),
    )
    return ordered[-max_runs:] if max_runs > 0 else ordered


def _build_trend_charts(runs: list[dict], theme_name: str) -> dict[str, alt.Chart | None]:
    """Build Altair trend charts with explicit chronological x-axis run order."""
    chronological = _ordered_recent_runs(runs, max_runs=20)
    if len(chronological) < 2:
        return {}

    tokens = get_theme_tokens(theme_name)
    run_order = list(dict.fromkeys(f"#{r['run_id']}" for r in chronological))

    tok_rows = []
    dur_rows = []
    yield_rows = []
    for seq, r in enumerate(chronological):
        label = f"#{r['run_id']}"
        prompt_tok = int(r.get("prompt_tokens") or 0)
        comp_tok = int(r.get("completion_tokens") or 0)
        if prompt_tok or comp_tok:
            tok_rows.append({"run": label, "seq": seq, "type": "Prompt", "tokens": prompt_tok})
            tok_rows.append({"run": label, "seq": seq, "type": "Completion", "tokens": comp_tok})

        for s in r.get("stages") or []:
            if s.get("duration_ms") is not None:
                dur_rows.append(
                    {
                        "run": label,
                        "seq": seq,
                        "stage": s["stage_name"],
                        "seconds": round(s["duration_ms"] / 1000.0, 2),
                    }
                )

        for key, display in [
            ("articles_collected", "Collected"),
            ("articles_kept", "Kept"),
            ("articles_dropped", "Dropped"),
            ("articles_scored", "Scored"),
        ]:
            val = r.get(key)
            if val is not None:
                yield_rows.append({"run": label, "seq": seq, "metric": display, "count": int(val)})

    model_counts: dict[str, int] = {}
    for r in runs:
        usage = safe_dict(r.get("models_usage"))
        for model_name, count in usage.items():
            model_counts[str(model_name)] = model_counts.get(str(model_name), 0) + int(count or 0)
        synth_model = r.get("synthesis_model")
        if synth_model:
            key = f"{synth_model} (synth)"
            model_counts[key] = model_counts.get(key, 0) + 1

    tok_chart: alt.Chart | None = None
    if tok_rows:
        tok_present = {row["run"] for row in tok_rows}
        tok_order = [lbl for lbl in run_order if lbl in tok_present]
        tok_df = pd.DataFrame(tok_rows)
        tok_chart = style_altair_chart(
            alt.Chart(tok_df)
            .mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2)
            .encode(
                x=alt.X("run:N", sort=tok_order, title="Run"),
                y=alt.Y("tokens:Q", title="Tokens"),
                color=alt.Color(
                    "type:N",
                    scale=alt.Scale(domain=["Prompt", "Completion"], range=[tokens["slate"], tokens["accent"]]),
                ),
                tooltip=["run:N", "type:N", alt.Tooltip("tokens:Q", format=",")],
            )
            .properties(title="Token usage per run", height=240),
            theme_name,
        )

    dur_chart: alt.Chart | None = None
    if dur_rows:
        dur_present = {row["run"] for row in dur_rows}
        dur_order = [lbl for lbl in run_order if lbl in dur_present]
        dur_df = pd.DataFrame(dur_rows)
        stage_palette = [
            tokens["slate"],
            tokens["accent"],
            tokens["brass"],
            tokens["sage"],
            tokens["muted"],
            tokens["crimson"],
        ]
        dur_chart = style_altair_chart(
            alt.Chart(dur_df)
            .mark_bar()
            .encode(
                x=alt.X("run:N", sort=dur_order, title="Run"),
                y=alt.Y("seconds:Q", title="Seconds"),
                color=alt.Color(
                    "stage:N",
                    scale=alt.Scale(domain=services.PIPELINE_STAGE_ORDER, range=stage_palette),
                ),
                tooltip=["run:N", "stage:N", alt.Tooltip("seconds:Q", title="Duration (s)", format=".1f")],
            )
            .properties(title="Stage duration breakdown", height=240),
            theme_name,
        )

    yield_chart: alt.Chart | None = None
    if yield_rows:
        yield_present = {row["run"] for row in yield_rows}
        yield_order = [lbl for lbl in run_order if lbl in yield_present]
        y_df = pd.DataFrame(yield_rows)
        yield_chart = style_altair_chart(
            alt.Chart(y_df)
            .mark_line(point=True, strokeWidth=2)
            .encode(
                x=alt.X("run:N", sort=yield_order, title="Run"),
                y=alt.Y("count:Q", title="Articles"),
                color=alt.Color(
                    "metric:N",
                    scale=alt.Scale(
                        domain=["Collected", "Kept", "Dropped", "Scored"],
                        range=[tokens["slate"], tokens["sage"], tokens["crimson"], tokens["accent"]],
                    ),
                ),
                order=alt.Order("seq:Q"),
                tooltip=["run:N", "metric:N", alt.Tooltip("count:Q", format=",")],
            )
            .properties(title="Ingestion yield", height=240),
            theme_name,
        )

    model_chart: alt.Chart | None = None
    if model_counts:
        m_df = pd.DataFrame(
            [{"model": k, "calls": v} for k, v in model_counts.items()]
        ).sort_values("calls", ascending=False)
        model_chart = style_altair_chart(
            alt.Chart(m_df)
            .mark_bar(color=tokens["brass"], cornerRadiusEnd=2)
            .encode(
                y=alt.Y("model:N", sort="-x", title=None),
                x=alt.X("calls:Q", title="Batches / runs"),
                tooltip=["model:N", alt.Tooltip("calls:Q", format=",")],
            )
            .properties(title="Model usage across runs", height=240),
            theme_name,
        )

    return {
        "tokens": tok_chart,
        "duration": dur_chart,
        "yield": yield_chart,
        "models": model_chart,
    }


def _render_run_charts(runs: list[dict], theme_name: str) -> None:
    charts = _build_trend_charts(runs, theme_name)
    if not charts:
        st.caption("Trend charts appear once at least two pipeline runs are recorded.")
        return

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        if charts["tokens"] is not None:
            st.altair_chart(charts["tokens"], theme=None, width="stretch")
        else:
            st.caption("No token telemetry recorded yet.")

    with c2:
        if charts["duration"] is not None:
            st.altair_chart(charts["duration"], theme=None, width="stretch")
        else:
            st.caption("No stage duration data recorded yet.")

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        if charts["yield"] is not None:
            st.altair_chart(charts["yield"], theme=None, width="stretch")
        else:
            st.caption("No article yield telemetry recorded yet.")

    with c4:
        if charts["models"] is not None:
            st.altair_chart(charts["models"], theme=None, width="stretch")
        else:
            st.caption("No model usage telemetry recorded yet.")


def render_pipeline_page(on_inspect_silent=None) -> None:
    with st.spinner("Loading pipeline telemetry..."):
        health = services.get_system_health()
        runs = services.get_pipeline_runs(limit=30)
        sources = services.get_sources()

    render_page_header(
        "Pipeline",
        "Operational health, derived efficiency KPIs, stage execution telemetry, and ingestion yield.",
        f"env: {health.get('environment', 'prod')}",
    )

    finished_runs = [r for r in runs if r.get("status") in {"success", "failed"}]
    success_count = sum(1 for r in finished_runs if r.get("status") == "success")
    success_rate = (success_count / len(finished_runs) * 100) if finished_runs else None

    latest = runs[0] if runs else None
    latest_status = str(latest.get("status")).capitalize() if latest else "None"
    latest_tone = (
        "sage"
        if latest and latest.get("status") == "success"
        else ("crimson" if latest and latest.get("status") == "failed" else "brass")
    )
    latest_caption = (
        f"Run #{latest['run_id']} · {format_relative_time(latest.get('started_at'))}"
        if latest
        else "no runs recorded"
    )

    render_metric_ledger(
        [
            (
                "Database",
                "Connected" if health.get("db_ok") else "Unavailable",
                "sage" if health.get("db_ok") else "crimson",
                "PostgreSQL live check",
            ),
            (
                "Object storage",
                "Connected" if health.get("s3_ok") else "Unavailable",
                "sage" if health.get("s3_ok") else "crimson",
                "S3 bucket check",
            ),
            ("Latest run", latest_status, latest_tone, latest_caption),
            (
                "Success rate",
                f"{success_rate:.0f}%" if success_rate is not None else "—",
                "",
                f"{success_count} of {len(finished_runs)} completed runs" if finished_runs else "awaiting telemetry",
            ),
        ]
    )

    if not runs:
        render_empty_state(
            "No pipeline telemetry recorded yet",
            "Telemetry rows appear here once pipeline stages write to the log_pipeline and log_stage tables in PostgreSQL.",
        )
        return

    # Derived diagnostic KPIs from latest run & registered sources
    kept = latest.get("articles_kept")
    dropped = latest.get("articles_dropped")
    if isinstance(kept, (int, float)) and isinstance(dropped, (int, float)) and (kept + dropped) > 0:
        pass_rate_str = f"{(kept / (kept + dropped)) * 100:.0f}%"
        pass_cap = f"{int(kept)} kept · {int(dropped)} dropped"
    else:
        pass_rate_str, pass_cap = "—", "no filter counts"

    scrape_rate = latest.get("scrape_success_rate")
    if isinstance(scrape_rate, (int, float)):
        scrape_str = f"{scrape_rate * 100:.0f}%"
        scrape_cap = "full-text extraction"
    else:
        scrape_str, scrape_cap = "—", "not recorded"

    scored = latest.get("articles_scored")
    total_tok = latest.get("total_tokens") or 0
    if isinstance(scored, (int, float)) and scored > 0 and total_tok > 0:
        tok_per_art = format_number(round(total_tok / scored))
        tok_cap = f"{format_number(total_tok)} total tokens"
    else:
        tok_per_art, tok_cap = "—", "awaiting token usage"

    silent_7d = sum(1 for s in sources if safe_int(s.get("recent_7d_count")) == 0) if sources else None
    silent_str = str(silent_7d) if silent_7d is not None else "—"
    silent_tone = "brass" if (silent_7d or 0) > 0 else "sage"
    silent_cap = "0 articles in past 7d" if silent_7d is not None else "sources unavailable"

    st.markdown('<div class="section-subhead">Operational diagnostics</div>', unsafe_allow_html=True)
    render_metric_ledger(
        [
            ("Filter pass rate", pass_rate_str, "", pass_cap),
            ("Scrape success", scrape_str, "", scrape_cap),
            ("Tokens / article", tok_per_art, "", tok_cap),
            ("Silent feeds (7d)", silent_str, silent_tone, silent_cap),
        ]
    )

    if on_inspect_silent is not None and (silent_7d or 0) > 0:
        st.button(
            f"Inspect {silent_7d} silent feed{'s' if silent_7d != 1 else ''} in Sources →",
            key="pipeline_inspect_silent",
            type="tertiary",
            on_click=on_inspect_silent,
        )

    st.markdown(
        f'<div class="section-subhead">Latest run · #{latest["run_id"]} · {format_timestamp(latest.get("started_at"))} · {format_duration_ms(latest.get("total_duration_ms"))}</div>',
        unsafe_allow_html=True,
    )
    render_stage_stepper(latest.get("stages") or [])

    # Surface failures and API rate-limit / service errors clearly
    for s in latest.get("stages") or []:
        m = safe_dict(s.get("metrics"))
        if s.get("status") == "failed":
            err = s.get("error_type") or "Unknown error"
            render_notice(
                f"Stage '{s.get('stage_name')}' failed ({err}) after {format_duration_ms(s.get('duration_ms'))}.",
                tone="error",
            )
        rate_errs = safe_int(m.get("rate_limit_errors"))
        svc_errs = safe_int(m.get("service_errors"))
        batch_fails = safe_int(m.get("llm_batches_failed"))
        if rate_errs or svc_errs or batch_fails:
            bits = []
            if rate_errs:
                bits.append(f"{rate_errs} rate-limit")
            if svc_errs:
                bits.append(f"{svc_errs} service")
            if batch_fails:
                bits.append(f"{batch_fails} failed batch(es)")
            render_notice(
                f"Stage '{s.get('stage_name')}' reported retries/errors: {', '.join(bits)}.",
                tone="warn",
            )

    st.markdown('<div class="section-subhead">Trends & throughput</div>', unsafe_allow_html=True)
    _render_run_charts(runs, st.session_state.get("theme", "ink"))

    st.markdown('<div class="section-subhead">Run history inspector</div>', unsafe_allow_html=True)

    run_by_id = {r["run_id"]: r for r in runs}
    if st.session_state.get("pipeline_selected_run") not in run_by_id:
        st.session_state["pipeline_selected_run"] = latest["run_id"]

    selected_run_id = st.selectbox(
        "Inspect run",
        list(run_by_id.keys()),
        format_func=lambda rid: (
            f"Run #{rid}  ·  {str(run_by_id[rid].get('status') or 'unknown').upper()}  ·  "
            f"{format_timestamp(run_by_id[rid].get('started_at'))}  ·  "
            f"{format_duration_ms(run_by_id[rid].get('total_duration_ms'))}"
        ),
        key="pipeline_selected_run",
    )
    inspected = run_by_id[selected_run_id]

    if inspected["run_id"] != latest["run_id"]:
        render_stage_stepper(inspected.get("stages") or [])

    stages = inspected.get("stages") or []
    if stages:
        render_pipeline_stages_table(stages)

        with st.expander("Raw stage JSON metrics", expanded=False):
            payload = {s["stage_name"]: s.get("metrics") or {} for s in stages}
            render_code_block(json.dumps(payload, indent=2, default=str))
    else:
        st.caption("No stage rows recorded for this run.")
