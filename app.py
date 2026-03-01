# ─────────────────────────────────────────────────────────────────────────────
# app.py — Health Dashboard main application
#
# Run: python app.py
# Then open: http://localhost:8050
# ─────────────────────────────────────────────────────────────────────────────

import math
from datetime import datetime

import dash
import dash_bootstrap_components as dbc
import numpy as np
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html

from config import COLORS, TARGETS
from database import (
    get_body_metrics, get_recovery_data, get_sleep_data, get_strain_data,
    init_db, is_sample_data, populate_sample_data,
)

# ── App init ──────────────────────────────────────────────────────────────────

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    title="Health Dashboard",
    suppress_callback_exceptions=True,
)

# ─────────────────────────────────────────────────────────────────────────────
# Chart helpers
# ─────────────────────────────────────────────────────────────────────────────

_ACCENT = COLORS["accent"]
_GREEN  = COLORS["green"]
_YELLOW = COLORS["yellow"]
_RED    = COLORS["red"]
_SURF   = COLORS["surface"]
_BORDER = COLORS["border"]
_MUTED  = COLORS["secondary_text"]

_PLOTLY_LAYOUT = dict(
    paper_bgcolor=_SURF,
    plot_bgcolor=_SURF,
    font=dict(family="Inter, -apple-system, sans-serif", color="#ffffff", size=12),
    xaxis=dict(gridcolor=_BORDER, gridwidth=1, showline=False,
               tickfont=dict(color=_MUTED, size=11), zeroline=False),
    yaxis=dict(gridcolor=_BORDER, gridwidth=1, showline=False,
               tickfont=dict(color=_MUTED, size=11), zeroline=False),
    margin=dict(l=12, r=12, t=10, b=10),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=_MUTED, size=11)),
    hovermode="x unified",
    hoverlabel=dict(bgcolor="#2a2a2a", bordercolor="#444",
                    font=dict(color="#fff", size=12)),
)


def _base_fig():
    fig = go.Figure()
    fig.update_layout(**_PLOTLY_LAYOUT)
    return fig


def _area_trace(x, y, name, color=_ACCENT, dash="solid", fill_alpha=0.10, show_legend=False):
    """Orange area trace with subtle fill — matches the screenshot style."""
    # Build fill between a flat baseline and the data line
    y_min = float(min(y)) * 0.98 if len(y) > 0 else 0
    base_color = f"rgba({int(color[1:3],16)},{int(color[3:5],16)},{int(color[5:7],16)},0)"

    fill_color = (
        f"rgba({int(color[1:3],16)},"
        f"{int(color[3:5],16)},"
        f"{int(color[5:7],16)},{fill_alpha})"
    )
    return go.Scatter(
        x=x, y=y,
        name=name,
        mode="lines+markers",
        line=dict(color=color, width=2.5, dash=dash),
        fill="tozeroy",
        fillcolor=fill_color,
        marker=dict(size=5, color=color, line=dict(width=0)),
        showlegend=show_legend,
        hovertemplate=f"<b>%{{y}}</b><extra>{name}</extra>",
    )


def _rolling_avg(series, window=7):
    return series.rolling(window, min_periods=1).mean().round(1)


# ─────────────────────────────────────────────────────────────────────────────
# Individual chart builders
# ─────────────────────────────────────────────────────────────────────────────

def build_weight_chart(body_df):
    fig = _base_fig()
    if body_df.empty:
        return fig

    x   = body_df["date"]
    y   = body_df["weight_lbs"]
    avg = _rolling_avg(y)

    fig.add_trace(_area_trace(x, avg, "7-day avg", fill_alpha=0.08))

    # Daily scatter (dimmer)
    fig.add_trace(go.Scatter(
        x=x, y=y, name="Daily",
        mode="markers",
        marker=dict(size=4, color=f"rgba(255,107,53,0.35)"),
        hovertemplate="<b>%{y:.1f} lbs</b><extra>Daily</extra>",
    ))

    # Goal line
    goal = TARGETS["weight_lbs"]
    fig.add_hline(y=goal, line_dash="dot",
                  line_color="rgba(255,107,53,0.45)", line_width=1.5,
                  annotation_text=f"Goal {goal} lbs",
                  annotation_font_color=_ACCENT, annotation_font_size=11,
                  annotation_position="right")

    y_pad = (y.max() - y.min()) * 0.15 or 2
    fig.update_yaxes(range=[min(y.min(), goal) - y_pad, y.max() + y_pad],
                     ticksuffix=" lbs")
    return fig


def build_bodyfat_chart(body_df):
    fig = _base_fig()
    if body_df.empty:
        return fig

    x   = body_df["date"]
    y   = body_df["body_fat_pct"]
    avg = _rolling_avg(y)

    fig.add_trace(_area_trace(x, avg, "7-day avg", fill_alpha=0.08))
    fig.add_trace(go.Scatter(
        x=x, y=y, name="Daily",
        mode="markers",
        marker=dict(size=4, color="rgba(255,107,53,0.35)"),
        hovertemplate="<b>%{y:.1f}%</b><extra>Daily</extra>",
    ))

    goal = TARGETS["body_fat_pct"]
    fig.add_hline(y=goal, line_dash="dot",
                  line_color="rgba(255,107,53,0.45)", line_width=1.5,
                  annotation_text=f"Goal {goal}%",
                  annotation_font_color=_ACCENT, annotation_font_size=11,
                  annotation_position="right")

    y_pad = (y.max() - y.min()) * 0.2 or 1
    fig.update_yaxes(range=[min(y.min(), goal) - y_pad, y.max() + y_pad],
                     ticksuffix="%")
    return fig


def build_hrv_chart(recovery_df):
    fig = _base_fig()
    if recovery_df.empty:
        return fig

    x   = recovery_df["date"]
    y   = recovery_df["hrv_rmssd"]
    avg = _rolling_avg(y)

    fig.add_trace(_area_trace(x, avg, "7-day avg", fill_alpha=0.10))
    fig.add_trace(go.Scatter(
        x=x, y=y, name="Daily",
        mode="markers",
        marker=dict(size=4, color="rgba(255,107,53,0.30)"),
        hovertemplate="<b>%{y:.0f} ms</b><extra>Daily</extra>",
    ))

    goal = TARGETS["hrv_ms"]
    fig.add_hline(y=goal, line_dash="dot",
                  line_color="rgba(255,107,53,0.45)", line_width=1.5,
                  annotation_text=f"Target {goal} ms",
                  annotation_font_color=_ACCENT, annotation_font_size=11,
                  annotation_position="right")

    y_pad = max((y.max() - y.min()) * 0.2, 5)
    fig.update_yaxes(range=[max(0, y.min() - y_pad), y.max() + y_pad],
                     ticksuffix=" ms")
    return fig


def build_rhr_chart(recovery_df):
    fig = _base_fig()
    if recovery_df.empty:
        return fig

    x   = recovery_df["date"]
    y   = recovery_df["resting_hr"]
    avg = _rolling_avg(y)

    # For RHR, lower is better — use a cooler teal-ish tint
    fig.add_trace(_area_trace(x, avg, "7-day avg", color="#38BDF8", fill_alpha=0.08))
    fig.add_trace(go.Scatter(
        x=x, y=y, name="Daily",
        mode="markers",
        marker=dict(size=4, color="rgba(56,189,248,0.30)"),
        hovertemplate="<b>%{y:.0f} bpm</b><extra>Daily</extra>",
    ))

    goal = TARGETS["resting_hr_bpm"]
    fig.add_hline(y=goal, line_dash="dot",
                  line_color="rgba(56,189,248,0.45)", line_width=1.5,
                  annotation_text=f"Target {goal} bpm",
                  annotation_font_color="#38BDF8", annotation_font_size=11,
                  annotation_position="right")

    y_pad = max((y.max() - y.min()) * 0.2, 3)
    fig.update_yaxes(range=[min(y.min(), goal) - y_pad, y.max() + y_pad],
                     ticksuffix=" bpm")
    return fig


def build_sleep_chart(sleep_df):
    fig = _base_fig()
    if sleep_df.empty:
        return fig

    x     = sleep_df["date"]
    y     = sleep_df["total_sleep_hours"]
    goal  = TARGETS["sleep_hours"]
    colors = [_GREEN if v >= goal else _RED for v in y]

    fig.add_trace(go.Bar(
        x=x, y=y, name="Sleep",
        marker_color=colors,
        hovertemplate="<b>%{y:.1f} hrs</b><extra></extra>",
    ))

    avg = _rolling_avg(y)
    fig.add_trace(go.Scatter(
        x=x, y=avg, name="7-day avg",
        mode="lines",
        line=dict(color=_ACCENT, width=2, dash="solid"),
        hovertemplate="<b>Avg %{y:.1f} hrs</b><extra>7-day avg</extra>",
    ))

    fig.add_hline(y=goal, line_dash="dot",
                  line_color="rgba(255,107,53,0.45)", line_width=1.5,
                  annotation_text=f"Goal {goal} hrs",
                  annotation_font_color=_ACCENT, annotation_font_size=11,
                  annotation_position="right")

    fig.update_layout(barmode="overlay", bargap=0.2)
    fig.update_yaxes(range=[0, max(y.max(), goal) * 1.15], ticksuffix=" hrs")
    return fig


def build_recovery_chart(recovery_df, strain_df):
    fig = _base_fig()
    if recovery_df.empty:
        return fig

    x = recovery_df["date"]
    y = recovery_df["recovery_score"]

    colors = [
        _GREEN if v >= 67 else _YELLOW if v >= 33 else _RED
        for v in y
    ]

    fig.add_trace(go.Bar(
        x=x, y=y, name="Recovery",
        marker_color=colors,
        hovertemplate="<b>%{y}%</b><extra>Recovery</extra>",
    ))

    if not strain_df.empty:
        # Merge on date so axes align
        merged = recovery_df[["date"]].merge(strain_df[["date", "strain_score"]], on="date", how="left")
        fig.add_trace(go.Scatter(
            x=merged["date"], y=merged["strain_score"],
            name="Strain", yaxis="y2",
            mode="lines+markers",
            line=dict(color="rgba(255,107,53,0.6)", width=1.5),
            marker=dict(size=4),
            hovertemplate="<b>Strain %{y:.1f}</b><extra></extra>",
        ))
        fig.update_layout(
            yaxis2=dict(
                overlaying="y", side="right",
                range=[0, 21], tickfont=dict(color=_MUTED, size=10),
                showgrid=False, zeroline=False,
                title=dict(text="Strain", font=dict(color=_MUTED, size=10)),
            )
        )

    fig.update_layout(barmode="relative", bargap=0.15)
    fig.update_yaxes(range=[0, 105], ticksuffix="%")
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# Summary card builder
# ─────────────────────────────────────────────────────────────────────────────

def _dot(color):
    return html.Span(className="status-dot", style={"backgroundColor": color})


def make_metric_card(label, value_str, unit, subtext, value_color="#ffffff", dot_color=None):
    return html.Div(className="metric-card", children=[
        html.P(label, className="metric-label"),
        html.Div(className="metric-value-row", children=[
            html.Span(value_str, className="metric-value",
                      style={"color": value_color}),
            html.Span(unit, className="metric-unit"),
        ]),
        html.P(className="metric-subtext", children=[
            _dot(dot_color) if dot_color else None,
            subtext,
        ]),
    ])


def build_summary_cards(recovery_df, sleep_df, body_df):
    # Recovery
    if not recovery_df.empty:
        rec   = int(round(recovery_df.iloc[-1]["recovery_score"]))
        rec_c = _GREEN if rec >= 67 else _YELLOW if rec >= 33 else _RED
        rec_lbl = "OPTIMAL" if rec >= 67 else "MODERATE" if rec >= 33 else "LOW"
    else:
        rec, rec_c, rec_lbl = "--", _MUTED, "NO DATA"

    rec_card = make_metric_card(
        "Recovery Score", str(rec), "%",
        rec_lbl, value_color=rec_c, dot_color=rec_c,
    )

    # Weight
    if not body_df.empty:
        wt      = body_df.iloc[-1]["weight_lbs"]
        wt_diff = wt - TARGETS["weight_lbs"]
        wt_str  = f"{'↓' if wt_diff <= 0 else '↑'} {abs(wt_diff):.1f} lbs to goal"
    else:
        wt, wt_str = "--", "No data yet"

    wt_card = make_metric_card(
        "Current Weight", f"{wt:.1f}" if body_df is not None and not body_df.empty else "--",
        " lbs", wt_str,
    )

    # Sleep
    if not sleep_df.empty:
        sl      = sleep_df.iloc[-1]["total_sleep_hours"]
        sl_c    = _GREEN if sl >= TARGETS["sleep_hours"] else _RED
        sl_sub  = "Goal hit ✓" if sl >= TARGETS["sleep_hours"] else f"Goal: {TARGETS['sleep_hours']} hrs"
    else:
        sl, sl_c, sl_sub = "--", _MUTED, "No data yet"

    sl_card = make_metric_card(
        "Last Night's Sleep",
        f"{sl:.1f}" if not sleep_df.empty else "--",
        " hrs", sl_sub, value_color=sl_c,
    )

    # HRV
    if not recovery_df.empty:
        hrv30  = recovery_df.tail(30)["hrv_rmssd"].mean()
        hrv_c  = _GREEN if hrv30 >= TARGETS["hrv_ms"] else _YELLOW
        hrv_vs = f"{'↑' if hrv30 >= TARGETS['hrv_ms'] else '↓'} Target: {TARGETS['hrv_ms']} ms"
    else:
        hrv30, hrv_c, hrv_vs = 0, _MUTED, "No data yet"

    hrv_card = make_metric_card(
        "HRV (30-day avg)",
        f"{hrv30:.0f}" if not recovery_df.empty else "--",
        " ms", hrv_vs, value_color=hrv_c,
    )

    return rec_card, wt_card, sl_card, hrv_card


# ─────────────────────────────────────────────────────────────────────────────
# OKR section builder
# ─────────────────────────────────────────────────────────────────────────────

def _progress_bar(pct, color=None):
    color = color or _ACCENT
    return html.Div(className="progress-track", children=[
        html.Div(className="progress-fill",
                 style={"width": f"{min(100, max(0, pct)):.0f}%",
                        "backgroundColor": color})
    ])


def _status(avg_pct):
    if avg_pct >= 70:
        return html.Span("On Track",   className="status-badge badge-on-track")
    elif avg_pct >= 40:
        return html.Span("At Risk",    className="status-badge badge-at-risk")
    else:
        return html.Span("Needs Work", className="status-badge badge-needs-work")


def _kr_row(text, pct, current_val):
    bar_color = _GREEN if pct >= 70 else _YELLOW if pct >= 40 else _RED
    return html.Div(className="okr-kr-row", children=[
        html.Div(className="okr-kr-header", children=[
            html.Span(text, className="okr-kr-text"),
            html.Span(current_val, className="okr-kr-value"),
        ]),
        _progress_bar(pct, bar_color),
    ])


def build_okr_section(recovery_df, sleep_df, body_df):
    T = TARGETS
    sections = []

    # ── Objective 1: Sleep ────────────────────────────────────────────────────
    avg_sl  = sleep_df["total_sleep_hours"].mean() if not sleep_df.empty else 0
    avg_rec = recovery_df["recovery_score"].mean() if not recovery_df.empty else 0
    hrv_30  = recovery_df.tail(30)["hrv_rmssd"].mean() if not recovery_df.empty else 0

    deep_rem = 0
    if not sleep_df.empty:
        total_valid = sleep_df["total_sleep_hours"].replace(0, np.nan)
        deep_rem = (
            (sleep_df["deep_hours"] + sleep_df["rem_hours"]) / total_valid * 100
        ).mean()

    s1_krs = [
        (f"Avg sleep ≥ {T['sleep_hours']} hrs",
         min(100, avg_sl / T["sleep_hours"] * 100),
         f"{avg_sl:.1f} hrs"),
        (f"Avg recovery ≥ {T['recovery_pct']:.0f}%",
         min(100, avg_rec / T["recovery_pct"] * 100),
         f"{avg_rec:.0f}%"),
        (f"HRV ≥ {T['hrv_ms']:.0f} ms (30-day avg)",
         min(100, hrv_30 / T["hrv_ms"] * 100),
         f"{hrv_30:.0f} ms"),
        (f"REM + Deep sleep ≥ {T['deep_rem_pct']:.0f}%",
         min(100, deep_rem / T["deep_rem_pct"] * 100),
         f"{deep_rem:.0f}%"),
    ]
    avg1 = sum(p for _, p, _ in s1_krs) / len(s1_krs)

    # ── Objective 2: Body composition ────────────────────────────────────────
    if not body_df.empty:
        start_w  = body_df.iloc[0]["weight_lbs"]
        curr_w   = body_df.iloc[-1]["weight_lbs"]
        start_bf = body_df.iloc[0]["body_fat_pct"]
        curr_bf  = body_df.iloc[-1]["body_fat_pct"]
    else:
        start_w = curr_w = T["weight_lbs"]
        start_bf = curr_bf = T["body_fat_pct"]

    def _gap_progress(start, current, target):
        gap = start - target
        return max(0, min(100, (start - current) / gap * 100)) if gap > 0.01 else 100

    s2_krs = [
        (f"Reach {T['weight_lbs']} lbs",
         _gap_progress(start_w, curr_w, T["weight_lbs"]),
         f"{curr_w:.1f} lbs"),
        (f"Body fat ≤ {T['body_fat_pct']}%",
         _gap_progress(start_bf, curr_bf, T["body_fat_pct"]),
         f"{curr_bf:.1f}%"),
    ]
    avg2 = sum(p for _, p, _ in s2_krs) / len(s2_krs)

    # ── Objective 3: Cardiovascular ──────────────────────────────────────────
    curr_rhr  = recovery_df.tail(14)["resting_hr"].mean() if not recovery_df.empty else 65
    curr_hrv3 = hrv_30
    START_RHR = 65

    s3_krs = [
        (f"Resting HR < {T['resting_hr_bpm']:.0f} bpm",
         _gap_progress(START_RHR, curr_rhr, T["resting_hr_bpm"]),
         f"{curr_rhr:.0f} bpm"),
        (f"HRV ≥ {T['hrv_ms']:.0f} ms",
         min(100, curr_hrv3 / T["hrv_ms"] * 100),
         f"{curr_hrv3:.0f} ms"),
    ]
    avg3 = sum(p for _, p, _ in s3_krs) / len(s3_krs)

    # ── Objective 4: Habits ───────────────────────────────────────────────────
    if not body_df.empty:
        bdf = body_df.copy()
        bdf["week"] = bdf["date"].dt.isocalendar().week
        avg_wd = bdf.groupby("week").size().mean()
    else:
        avg_wd = 0

    if not sleep_df.empty:
        sleep_goal_nights = (sleep_df["total_sleep_hours"] >= T["sleep_hours"]).mean() * 7
    else:
        sleep_goal_nights = 0

    green_days = (
        (recovery_df["recovery_score"] >= 67).mean() * 30
        if not recovery_df.empty else 0
    )

    s4_krs = [
        (f"Weigh in ≥ {T['weigh_days_per_week']:.0f} days/week",
         min(100, avg_wd / T["weigh_days_per_week"] * 100),
         f"{avg_wd:.1f} days/wk"),
        (f"Sleep goal ≥ {T['sleep_goal_nights_per_week']:.0f} nights/week",
         min(100, sleep_goal_nights / T["sleep_goal_nights_per_week"] * 100),
         f"{sleep_goal_nights:.1f} nights/wk"),
        (f"Green recovery ≥ {T['green_days_per_month']:.0f} days/month",
         min(100, green_days / T["green_days_per_month"] * 100),
         f"{green_days:.0f} days/mo"),
    ]
    avg4 = sum(p for _, p, _ in s4_krs) / len(s4_krs)

    objectives = [
        ("Sleep Like an Athlete",      s1_krs, avg1),
        ("Improve Body Composition",   s2_krs, avg2),
        ("Build Cardiovascular Base",  s3_krs, avg3),
        ("Build Consistent Habits",    s4_krs, avg4),
    ]

    for name, krs, avg in objectives:
        sections.append(html.Div(className="okr-objective-block", children=[
            html.Div(className="okr-objective-header", children=[
                html.Span(name, className="okr-objective-name"),
                _status(avg),
            ]),
            *[_kr_row(t, p, v) for t, p, v in krs],
        ]))

    return sections


# ─────────────────────────────────────────────────────────────────────────────
# Insights builder
# ─────────────────────────────────────────────────────────────────────────────

def build_insights(recovery_df, sleep_df, body_df):
    items = []

    def _item(icon, tone, text):
        icon_cls = f"insight-icon-wrap icon-{tone}"
        items.append(html.Div(className="insight-item", children=[
            html.Div(icon, className=icon_cls),
            html.P(text, className="insight-text"),
        ]))

    # Recovery streak
    if len(recovery_df) >= 3:
        last3 = recovery_df.tail(3)["recovery_score"].values
        if all(v >= 67 for v in last3):
            _item("✓", "good", "3 consecutive days of green recovery — you're building great momentum.")
        elif all(v < 33 for v in last3):
            _item("↓", "warning", "Recovery in the red zone for 3 days running. Consider a lighter day or extra sleep.")

    # HRV week-over-week
    if len(recovery_df) >= 14:
        hrv_now  = recovery_df.tail(7)["hrv_rmssd"].mean()
        hrv_prev = recovery_df.iloc[-14:-7]["hrv_rmssd"].mean()
        delta    = (hrv_now / hrv_prev - 1) * 100
        if delta > 5:
            _item("↑", "good",    f"HRV up {delta:.0f}% vs last week — cardiovascular fitness is improving.")
        elif delta < -5:
            _item("↓", "warning", f"HRV down {abs(delta):.0f}% vs last week — prioritise sleep and recovery.")

    # Sleep average
    if len(sleep_df) >= 7:
        avg_7d = sleep_df.tail(7)["total_sleep_hours"].mean()
        if avg_7d >= TARGETS["sleep_hours"]:
            _item("✓", "good", f"Averaging {avg_7d:.1f} hrs sleep this week — hitting your goal.")
        else:
            _item("↓", "warning", f"Averaging {avg_7d:.1f} hrs sleep this week, below your {TARGETS['sleep_hours']} hr target.")

    # Weight trend
    if len(body_df) >= 14:
        w_now  = body_df.tail(7)["weight_lbs"].mean()
        w_prev = body_df.iloc[-14:-7]["weight_lbs"].mean()
        diff   = w_prev - w_now
        if diff > 0:
            _item("↓", "good",    f"Weight down {diff:.1f} lbs vs last week — on track toward {TARGETS['weight_lbs']} lbs.")
        elif diff < -0.5:
            _item("↑", "warning", f"Weight up {abs(diff):.1f} lbs vs last week.")

    # Strain vs recovery warning
    if not recovery_df.empty:
        latest_rec = recovery_df.iloc[-1]["recovery_score"]
        if latest_rec < 33:
            _item("⚠", "warning", "Low recovery today — avoid high-intensity training and focus on restoration.")

    if not items:
        _item("→", "neutral", "Keep logging consistently — patterns will emerge as more data comes in.")

    return items


# ─────────────────────────────────────────────────────────────────────────────
# App layout
# ─────────────────────────────────────────────────────────────────────────────

app.layout = html.Div(className="main-wrapper", children=[

    # ── Header ────────────────────────────────────────────────────────────────
    dbc.Row(className="header-row mb-1", children=[
        dbc.Col(width=7, children=[
            html.H1(className="header-title", children=[
                "Health Dashboard · ",
                html.Span(id="header-current-weight"),
            ]),
            html.P(id="header-date-range", className="header-date"),
        ]),
        dbc.Col(width=5, className="date-selector-wrap", children=[
            dcc.RadioItems(
                id="date-range",
                options=[
                    {"label": "30D",  "value": 30},
                    {"label": "60D",  "value": 60},
                    {"label": "90D",  "value": 90},
                    {"label": "YTD",  "value": 365},
                ],
                value=60,
                inline=True,
                labelClassName="date-btn",
                inputStyle={"display": "none"},
            ),
        ]),
    ]),

    # ── Sample data banner (hidden when real data present) ────────────────────
    html.Div(id="sample-banner"),

    html.Hr(className="section-divider"),

    # ── Summary cards ─────────────────────────────────────────────────────────
    html.P("TODAY", className="section-title"),
    dbc.Row(id="summary-cards", className="g-3 mb-2"),

    html.Hr(className="section-divider"),

    # ── Trend charts ──────────────────────────────────────────────────────────
    html.P("TRENDS", className="section-title"),

    dbc.Row(className="g-3 mb-1", children=[
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Weight", className="chart-title"),
                dcc.Graph(id="chart-weight",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Body Fat %", className="chart-title"),
                dcc.Graph(id="chart-bodyfat",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
    ]),

    dbc.Row(className="g-3 mb-1", children=[
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Heart Rate Variability (HRV)", className="chart-title"),
                dcc.Graph(id="chart-hrv",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Resting Heart Rate", className="chart-title"),
                dcc.Graph(id="chart-rhr",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
    ]),

    dbc.Row(className="g-3 mb-3", children=[
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Sleep Duration", className="chart-title"),
                dcc.Graph(id="chart-sleep",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
        dbc.Col(md=6, children=[
            html.Div(className="chart-card", children=[
                html.P("Recovery Score  ·  Strain", className="chart-title"),
                dcc.Graph(id="chart-recovery",
                          config={"displayModeBar": False},
                          style={"height": "220px"}),
            ]),
        ]),
    ]),

    html.Hr(className="section-divider"),

    # ── OKR section ───────────────────────────────────────────────────────────
    html.P(f"OKR PROGRESS — {2026}", className="section-title"),
    dbc.Row(children=[
        dbc.Col(md=8, children=[
            html.Div(id="okr-section"),
        ]),
    ]),

    html.Hr(className="section-divider"),

    # ── Insights ──────────────────────────────────────────────────────────────
    html.P("INSIGHTS", className="section-title"),
    html.Div(id="insights-section"),

])


# ─────────────────────────────────────────────────────────────────────────────
# Callbacks
# ─────────────────────────────────────────────────────────────────────────────

@callback(
    Output("header-current-weight",  "children"),
    Output("header-date-range",       "children"),
    Output("sample-banner",           "children"),
    Output("summary-cards",           "children"),
    Output("chart-weight",            "figure"),
    Output("chart-bodyfat",           "figure"),
    Output("chart-hrv",               "figure"),
    Output("chart-rhr",               "figure"),
    Output("chart-sleep",             "figure"),
    Output("chart-recovery",          "figure"),
    Output("okr-section",             "children"),
    Output("insights-section",        "children"),
    Input("date-range",               "value"),
)
def update_dashboard(days):
    recovery_df = get_recovery_data(days)
    sleep_df    = get_sleep_data(days)
    body_df     = get_body_metrics(days)
    strain_df   = get_strain_data(days)

    # Header: current weight
    curr_w = f"{body_df.iloc[-1]['weight_lbs']:.1f} lbs" if not body_df.empty else ""

    # Header: date range label
    from_date = (
        body_df.iloc[0]["date"].strftime("%b %d, %Y")
        if not body_df.empty else "—"
    )
    to_date = datetime.now().strftime("%b %d, %Y")
    date_label = f"{from_date} – {to_date}"

    # Sample banner
    banner = None
    if is_sample_data():
        banner = html.Div(className="sample-banner", children=[
            "⚡  SHOWING SAMPLE DATA  —  "
            "Run setup_whoop.py then whoop_sync.py to connect Whoop, "
            "and ingest_renpho.py to import your scale data."
        ])

    # Summary cards
    rc, wc, sc, hc = build_summary_cards(recovery_df, sleep_df, body_df)
    cards = [
        dbc.Col(md=3, children=[rc]),
        dbc.Col(md=3, children=[wc]),
        dbc.Col(md=3, children=[sc]),
        dbc.Col(md=3, children=[hc]),
    ]

    return (
        curr_w,
        date_label,
        banner,
        cards,
        build_weight_chart(body_df),
        build_bodyfat_chart(body_df),
        build_hrv_chart(recovery_df),
        build_rhr_chart(recovery_df),
        build_sleep_chart(sleep_df),
        build_recovery_chart(recovery_df, strain_df),
        build_okr_section(recovery_df, sleep_df, body_df),
        build_insights(recovery_df, sleep_df, body_df),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    populate_sample_data()
    print("\n  Health Dashboard starting...")
    print("  Open http://localhost:8050 in your browser\n")
    app.run(debug=False, port=8050)
