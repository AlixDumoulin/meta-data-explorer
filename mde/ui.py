"""Look and chart helpers: dark theme, one palette, consistent Plotly styling."""
from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import rules

# surfaces and text
PAGE, SURFACE, SURFACE_2 = "#0d0d0d", "#1a1a19", "#222220"
GRID, BORDER = "#2c2c2a", "rgba(255,255,255,0.08)"
INK, INK_2, MUTED = "#f0efec", "#c3c2b7", "#898781"
ACCENT = "#3987e5"

# categorical slots, fixed order (colour follows the entity, never its rank)
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#3987e5", "#e07a45", "#2bb58a", "#e0b040", "#e07fae", "#62b862", "#9181f0", "#e8615a")
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
NEUTRAL = "#6b6a65"

STAGE_COLOR = {
    rules.PROVIDED: VIOLET, rules.ON_PLATFORM: BLUE, rules.OFF_PLATFORM: ORANGE, rules.ADVERTISER: AQUA,
    rules.TECHNICAL: YELLOW, rules.INFERRED: MAGENTA, rules.AD_DELIVERY: RED, rules.OTHER: NEUTRAL,
}
TIER_COLOR = {"explicit": ORANGE, "proxy": BLUE}
TIER_LABEL = {"explicit": "Names the topic", "proxy": "Proxy interest"}

CSS = f"""
<style>
  .block-container {{padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1240px;}}
  h1 {{font-size: 1.7rem !important; letter-spacing: -0.01em; margin-bottom: 0.1rem !important;}}
  h2, h3 {{letter-spacing: -0.005em;}}
  .mde-sub {{color: {INK_2}; font-size: 1.0rem; margin: 0 0 1.3rem 0; max-width: 58rem; line-height: 1.55;}}
  .mde-note {{color: {INK_2}; font-size: 0.86rem; border-left: 3px solid {GRID}; padding: 0.15rem 0 0.15rem 0.8rem;
             margin: 0.4rem 0 1rem 0; max-width: 60rem;}}
  .mde-shows {{color: {INK}; font-size: 0.92rem; margin: -0.2rem 0 0.8rem 0; max-width: 60rem;}}
  .mde-shows b.lbl {{display: inline-block; margin-right: 8px; padding: 1px 8px; border-radius: 999px; font-size: 0.72rem;
                    background: rgba(57,135,229,0.16); color: #8fbcf2; letter-spacing: .02em; vertical-align: 1px;}}
  .mde-chip {{display: inline-block; padding: 0.16rem 0.6rem; margin: 0 0.3rem 0.35rem 0; border-radius: 999px;
             background: {SURFACE_2}; border: 1px solid {BORDER}; font-size: 0.84rem; color: {INK};}}
  .mde-chip.explicit {{background: rgba(224,122,69,0.16); border-color: rgba(224,122,69,0.5);}}
  .mde-chip.proxy {{background: rgba(57,135,229,0.14); border-color: rgba(57,135,229,0.45);}}
  div[data-testid="stMetric"] {{background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 0.8rem 1rem;}}
  div[data-testid="stMetricLabel"] p {{color: {INK_2}; font-size: 0.82rem;}}
  div[data-testid="stMetricValue"] {{font-size: 1.6rem;}}
  section[data-testid="stSidebar"] {{border-right: 1px solid {BORDER};}}
</style>
"""


def header(title: str, subtitle: str = "") -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.markdown(f"<p class='mde-sub'>{subtitle}</p>", unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f"<div class='mde-note'>{text}</div>", unsafe_allow_html=True)


def shows(text: str) -> None:
    """One-line takeaway under a chart."""
    st.markdown(f"<p class='mde-shows'><b class='lbl'>WHAT IT SHOWS</b>{text}</p>", unsafe_allow_html=True)


def chips(items: list[tuple[str, str]]) -> None:
    """items: (label, css class in {'', 'explicit', 'proxy'})"""
    st.markdown("".join(f"<span class='mde-chip {c}'>{html.escape(l)}</span>" for l, c in items),
                unsafe_allow_html=True)


def style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="-apple-system, BlinkMacSystemFont, Inter, 'Segoe UI', sans-serif", size=13, color=INK_2),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text="", font=dict(color=INK_2)),
        hoverlabel=dict(bgcolor=SURFACE_2, bordercolor=GRID, font_size=13, font_color=INK),
        barcornerradius=4, bargap=0.38,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=INK_2),
                     title_font=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=INK),
                     title_font=dict(color=INK_2))
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def hbar(labels, values, color: str = BLUE, height: int | None = None, unit: str = "",
         colors: list[str] | None = None) -> go.Figure:
    """Horizontal bars, largest on top, value written at the bar end."""
    labels, values = list(labels)[::-1], list(values)[::-1]
    colors = colors[::-1] if colors else color
    fig = go.Figure(go.Bar(
        x=values, y=[str(l)[:48] for l in labels], orientation="h", marker_color=colors,
        text=[f"{v:,}" for v in values], textposition="outside", textfont=dict(color=INK_2, size=12),
        cliponaxis=False, hovertemplate="%{y}<br><b>%{x:,}</b> " + unit + "<extra></extra>"))
    style(fig, height or max(180, 28 * len(labels) + 50), legend=False)
    fig.update_xaxes(showticklabels=False, showgrid=False)
    fig.update_layout(margin=dict(l=8, r=60, t=10, b=8))
    return fig


def table(df: pd.DataFrame, height: int | None = None, **kw) -> None:
    st.dataframe(df, width="stretch", hide_index=True, height=height or min(38 + 35 * max(len(df), 1), 520), **kw)


def fmt_date(ts) -> str:
    return "" if pd.isna(ts) else pd.Timestamp(ts).strftime("%d %b %Y")


def fmt_dt(ts) -> str:
    return "" if pd.isna(ts) else pd.Timestamp(ts).strftime("%d %b %Y %H:%M")
