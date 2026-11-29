"""Shared look and feel for the B4L apps: palette, page header, section titles, card styling, Plotly template.

Identical copy in apps/staff_ops_app and apps/sponsor_portal_app (each app deploys on its own).
"""

from __future__ import annotations

from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

NAVY = "#1B3139"
BLUE = "#2272B4"
ORANGE = "#FF3621"
GREEN = "#00A972"
AMBER = "#FFAB00"
GREY = "#9AA5B1"
LIGHT = "#C9D6E3"
MID_BLUE = "#7FB2DE"
# Orange comes last: it is kept for warnings and highlights.
COLORWAY = [BLUE, "#14B8C4", GREEN, AMBER, "#8E5BD9", NAVY, GREY, ORANGE]
# Occupancy and fill heatmaps: pale (empty) to deep blue (full).
SEQUENTIAL = [[0.0, "#F3F6F8"], [0.35, "#BBD7EE"], [0.7, "#4F95D0"], [1.0, "#0E3A5C"]]

_CSS = """
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1440px;}
[data-testid="stHeader"] {background: transparent;}
h1, h2, h3 {letter-spacing: -0.01em;}
.b4l-header {background: linear-gradient(120deg, #1B3139 0%, #22495A 60%, #2272B4 130%); color: #fff;
  border-radius: 14px; padding: 18px 24px; margin-bottom: 0.6rem; display: flex; align-items: center;
  justify-content: space-between; gap: 16px; flex-wrap: wrap;}
.b4l-header .t {font-size: 1.55rem; font-weight: 700; line-height: 1.2;}
.b4l-header .s {font-size: 0.92rem; opacity: 0.82; margin-top: 2px;}
.b4l-chips {display: flex; gap: 8px; flex-wrap: wrap;}
.b4l-chip {font-size: 0.78rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; white-space: nowrap;
  background: rgba(255,255,255,0.14); color: #fff; border: 1px solid rgba(255,255,255,0.22);}
.b4l-chip.ok {background: rgba(0,169,114,0.22); border-color: rgba(0,169,114,0.55);}
.b4l-chip.warn {background: rgba(255,171,0,0.22); border-color: rgba(255,171,0,0.6);}
.b4l-section {margin: 1.4rem 0 0.2rem 0;}
.b4l-section .t {font-size: 1.15rem; font-weight: 700; color: #1B3139;}
.b4l-section .s {font-size: 0.86rem; color: #5A6F77; margin-top: 2px;}
.stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid #DCE3E8;}
.stTabs [data-baseweb="tab"] {padding: 8px 14px; font-weight: 600;}
.stTabs [data-baseweb="tab"] p {font-size: 0.95rem;}
[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #DCE3E8; border-radius: 10px;
  padding: 12px 14px; box-shadow: 0 1px 2px rgba(27,49,57,0.05);}
[data-testid="stMetricLabel"] p {font-size: 0.82rem; color: #5A6F77; font-weight: 600;}
[data-testid="stMetricValue"] {font-size: 1.6rem; font-weight: 700; color: #1B3139;}
.b4l-brand {display: flex; align-items: center; gap: 12px; padding: 14px; border-radius: 12px;
  background: linear-gradient(120deg, #1B3139 0%, #22495A 70%, #2272B4 140%); color: #fff;
  margin-bottom: 12px;}
.b4l-brand .logo {flex: 0 0 44px; height: 44px; border-radius: 50%; background: #fff; display: flex;
  align-items: center; justify-content: center; font-size: 1.5rem; box-shadow: 0 1px 3px rgba(0,0,0,0.25);}
.b4l-brand .name {font-size: 1.15rem; font-weight: 700; line-height: 1.2; color: #fff;}
.b4l-brand .sub {font-size: 0.78rem; color: rgba(255,255,255,0.8); margin-top: 2px;}
.b4l-date {background: #fff; border: 1px solid #DCE3E8; border-left: 4px solid #2272B4; border-radius: 10px;
  padding: 10px 14px; margin-bottom: 10px; box-shadow: 0 1px 2px rgba(27,49,57,0.05);}
.b4l-date .label {font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
  color: #5A6F77;}
.b4l-date .value {font-size: 1.45rem; font-weight: 700; color: #1B3139; line-height: 1.25; margin: 2px 0;}
.b4l-date .sub {font-size: 0.78rem; color: #5A6F77;}
.b4l-status {font-size: 0.8rem; padding: 8px 10px; border-radius: 8px; margin: 6px 0; color: #1B3139;
  background: #fff; border: 1px solid #DCE3E8; border-left: 4px solid #00A972;}
.b4l-status.warn {border-left-color: #FFAB00;}
</style>
"""


def setup(page_title: str) -> None:
    """Page config, CSS and the default Plotly template; call once at the top of the app."""
    st.set_page_config(page_title=page_title, page_icon="🏸", layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    pio.templates["b4l"] = go.layout.Template(layout=go.Layout(
        colorway=COLORWAY, font={"family": "Source Sans Pro, sans-serif", "color": NAVY, "size": 13},
        title={"font": {"size": 15, "color": NAVY}, "x": 0, "xanchor": "left"},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"gridcolor": "#EDF1F4", "linecolor": "#DCE3E8", "zerolinecolor": "#DCE3E8"},
        yaxis={"gridcolor": "#EDF1F4", "linecolor": "#DCE3E8", "zerolinecolor": "#DCE3E8"},
        legend={"bgcolor": "rgba(0,0,0,0)"}, hoverlabel={"font": {"family": "Source Sans Pro, sans-serif"}},
    ))
    pio.templates.default = "plotly_white+b4l"


def header(title: str, subtitle: str, chips: list[tuple[str, str]] = ()) -> None:
    """Banner at the top of the page; chips are (text, kind) with kind '', 'ok' or 'warn'."""
    chip_html = "".join(f'<span class="b4l-chip {k}">{escape(t)}</span>' for t, k in chips)
    st.markdown(f'<div class="b4l-header"><div><div class="t">{escape(title)}</div>'
                f'<div class="s">{escape(subtitle)}</div></div>'
                f'<div class="b4l-chips">{chip_html}</div></div>', unsafe_allow_html=True)


def section(title: str, subtitle: str | None = None) -> None:
    sub = f'<div class="s">{escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="b4l-section"><div class="t">{escape(title)}</div>{sub}</div>',
                unsafe_allow_html=True)


def sidebar_brand(name: str, sub: str) -> None:
    st.markdown(f'<div class="b4l-brand"><div class="logo">🏸</div>'
                f'<div><div class="name">{escape(name)}</div><div class="sub">{escape(sub)}</div></div></div>',
                unsafe_allow_html=True)


def sidebar_date(label: str, value: str, sub: str = "") -> None:
    sub_html = f'<div class="sub">{escape(sub)}</div>' if sub else ""
    st.markdown(f'<div class="b4l-date"><div class="label">{escape(label)}</div>'
                f'<div class="value">{escape(value)}</div>{sub_html}</div>', unsafe_allow_html=True)


def sidebar_status(text: str, ok: bool = True) -> None:
    """Small status line in the sidebar; text may contain **bold** markers only."""
    html = escape(text).replace("**", "\x00")
    parts = html.split("\x00")
    html = "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))
    st.markdown(f'<div class="b4l-status{"" if ok else " warn"}">{html}</div>', unsafe_allow_html=True)
