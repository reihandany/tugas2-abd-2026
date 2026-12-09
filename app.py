"""LA 311 Public Service Analytics - dashboard Streamlit (Apple Light, Black & White, Glossy).

Struktur mengikuti Bagian 5 proposal:
    [RENCANA 1] KPI header          [RENCANA 2] Filter (di bawah KPI)
    [RENCANA 3] Tab 1 Tren          [RENCANA 4] Tab 2 Distribusi & Anomali
    [RENCANA 5] Tab 3 Peta          [RENCANA 6] Tab 4 Tabel detail

Semua data diambil dari src/queries.py (DuckDB -> Polars).
Jalankan: streamlit run app.py

Saran: simpan tema ini juga di .streamlit/config.toml agar tabel (st.dataframe) ikut serasi:
    [theme]
    base = "light"
    primaryColor = "#000000"
    backgroundColor = "#FFFFFF"
    secondaryBackgroundColor = "#F5F5F7"
    textColor = "#1D1D1F"
"""

from __future__ import annotations

import math
from datetime import date
from urllib.parse import quote

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import queries as q

st.set_page_config(
    page_title="LA 311 Public Service Analytics",
    page_icon="🏛️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Tema: skala hitam-putih tunggal (satu sumber kebenaran untuk seluruh UI)
# ---------------------------------------------------------------------------
INK = "#000000"          # aksen utama: garis, titik, badge, tombol aktif
OBSIDIAN = "#1D1D1F"     # teks utama
GRAPHITE = "#3A3A3C"
CHARCOAL = "#48484A"
STEEL = "#636366"
SLATE_GRAY = "#8E8E93"
SILVER_GRAY = "#C7C7CC"
LIGHT_GRAY = "#E5E5EA"
MIST = "#F2F2F7"
PRIMARY_BLACK = INK

# Donut: skala abu bertahap dengan jarak terang yang jelas
MONOCHROME = [INK, GRAPHITE, STEEL, SLATE_GRAY, SILVER_GRAY]

# Status laporan: tiap level berbeda jelas, tetap monokrom
STATUS_COLORS = {
    "Closed": INK,
    "Open": CHARCOAL,
    "Referred Out": SLATE_GRAY,
    "Cancelled": SILVER_GRAY,
    "Lainnya": LIGHT_GRAY,
}

# Warna titik peta per status (semantik, hanya dipakai di peta)
STATUS_MAP_COLORS = {
    "Closed": "#16A34A",
    "Open": "#D97706",
    "Cancelled": "#DC2626",
    "Referred Out": "#EA580C",
    "Lainnya": "#64748B",
}

# Warna angka KPI (semantik): total netral hitam, selesai hijau, terbuka kuning,
# dibatalkan merah, dialihkan oranye, completion rate hijau.
KPI_VALUE_COLORS = {
    "total": INK,
    "selesai": "#16A34A",
    "terbuka": "#D97706",
    "batal": "#DC2626",
    "alih": "#EA580C",
    "rate": "#16A34A",
}

# ---------------------------------------------------------------------------
# Pustaka ikon vektor (gaya outline 24px, tebal 2) - dirender lewat CSS mask
# sehingga selalu mengikuti warna teks dan tidak diblokir sanitizer Streamlit.
# ---------------------------------------------------------------------------
ICONS: dict[str, str] = {
    "landmark": "<line x1='3' y1='22' x2='21' y2='22'/><line x1='6' y1='18' x2='6' y2='11'/><line x1='10' y1='18' x2='10' y2='11'/><line x1='14' y1='18' x2='14' y2='11'/><line x1='18' y1='18' x2='18' y2='11'/><polygon points='12 2 20 7 4 7'/>",
    "building": "<path d='M3 21h18'/><path d='M5 21V7l8-4v18'/><path d='M19 21V11l-6-4'/><path d='M9 9v.01'/><path d='M9 12v.01'/><path d='M9 15v.01'/><path d='M9 18v.01'/>",
    "layers": "<polygon points='12 2 2 7 12 12 22 7 12 2'/><polyline points='2 17 12 22 22 17'/><polyline points='2 12 12 17 22 12'/>",
    "check-circle": "<path d='M22 11.08V12a10 10 0 1 1-5.93-9.14'/><polyline points='22 4 12 14.01 9 11.01'/>",
    "clock": "<circle cx='12' cy='12' r='10'/><polyline points='12 6 12 12 16 14'/>",
    "x-circle": "<circle cx='12' cy='12' r='10'/><line x1='15' y1='9' x2='9' y2='15'/><line x1='9' y1='9' x2='15' y2='15'/>",
    "arrow-up-right": "<path d='M7 17 17 7'/><path d='M7 7h10v10'/>",
    "gauge": "<path d='m12 14 4-4'/><path d='M3.34 19a10 10 0 1 1 17.32 0'/>",
    "sliders": "<line x1='4' y1='21' x2='4' y2='14'/><line x1='4' y1='10' x2='4' y2='3'/><line x1='12' y1='21' x2='12' y2='12'/><line x1='12' y1='8' x2='12' y2='3'/><line x1='20' y1='21' x2='20' y2='16'/><line x1='20' y1='12' x2='20' y2='3'/><line x1='1' y1='14' x2='7' y2='14'/><line x1='9' y1='8' x2='15' y2='8'/><line x1='17' y1='16' x2='23' y2='16'/>",
    "calendar": "<rect x='3' y='4' width='18' height='18' rx='2' ry='2'/><line x1='16' y1='2' x2='16' y2='6'/><line x1='8' y1='2' x2='8' y2='6'/><line x1='3' y1='10' x2='21' y2='10'/>",
    "tag": "<path d='M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z'/><line x1='7' y1='7' x2='7.01' y2='7'/>",
    "map-pin": "<path d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/><circle cx='12' cy='10' r='3'/>",
    "check-square": "<polyline points='9 11 12 14 22 4'/><path d='M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11'/>",
    "trending-up": "<polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/>",
    "bar-chart": "<line x1='18' y1='20' x2='18' y2='10'/><line x1='12' y1='20' x2='12' y2='4'/><line x1='6' y1='20' x2='6' y2='14'/>",
    "activity": "<polyline points='22 12 18 12 15 21 9 3 6 12 2 12'/>",
    "pie-chart": "<path d='M21.21 15.89A10 10 0 1 1 8 2.83'/><path d='M22 12A10 10 0 0 0 12 2v10z'/>",
    "stacked-bar": "<rect x='3' y='3' width='18' height='4' rx='1'/><rect x='3' y='10' width='13' height='4' rx='1'/><rect x='3' y='17' width='16' height='4' rx='1'/>",
    "grid": "<rect x='3' y='3' width='7' height='7' rx='1'/><rect x='14' y='3' width='7' height='7' rx='1'/><rect x='14' y='14' width='7' height='7' rx='1'/><rect x='3' y='14' width='7' height='7' rx='1'/>",
    "timer": "<line x1='10' y1='2' x2='14' y2='2'/><line x1='12' y1='14' x2='15' y2='11'/><circle cx='12' cy='14' r='8'/>",
    "map": "<polygon points='1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6'/><line x1='8' y1='2' x2='8' y2='18'/><line x1='16' y1='6' x2='16' y2='22'/>",
    "compass": "<circle cx='12' cy='12' r='10'/><polygon points='16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76'/>",
    "target": "<circle cx='12' cy='12' r='10'/><circle cx='12' cy='12' r='6'/><circle cx='12' cy='12' r='2'/>",
    "table": "<rect x='3' y='3' width='18' height='18' rx='2'/><line x1='3' y1='9' x2='21' y2='9'/><line x1='3' y1='15' x2='21' y2='15'/><line x1='9' y1='9' x2='9' y2='21'/>",
    "database": "<ellipse cx='12' cy='5' rx='9' ry='3'/><path d='M21 12c0 1.66-4 3-9 3s-9-1.34-9-3'/><path d='M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5'/>",
    "info": "<circle cx='12' cy='12' r='10'/><line x1='12' y1='16' x2='12' y2='12'/><line x1='12' y1='8' x2='12.01' y2='8'/>",
    "filter": "<polygon points='22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3'/>",
    "list": "<line x1='8' y1='6' x2='21' y2='6'/><line x1='8' y1='12' x2='21' y2='12'/><line x1='8' y1='18' x2='21' y2='18'/><line x1='3' y1='6' x2='3.01' y2='6'/><line x1='3' y1='12' x2='3.01' y2='12'/><line x1='3' y1='18' x2='3.01' y2='18'/>",
    "file-text": "<path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/><polyline points='14 2 14 8 20 8'/><line x1='16' y1='13' x2='8' y2='13'/><line x1='16' y1='17' x2='8' y2='17'/>",
    "alert": "<path d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/><line x1='12' y1='9' x2='12' y2='13'/><line x1='12' y1='17' x2='12.01' y2='17'/>",
}

# Urutan ikon pada keempat tab
TAB_ICONS = ["trending-up", "pie-chart", "map-pin", "table"]


def _mask(inner: str) -> str:
    """Bangun nilai CSS url(data:svg) dari markup SVG bagian dalam."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
        "stroke='black' stroke-width='2' stroke-linecap='round' "
        f"stroke-linejoin='round'>{inner}</svg>"
    )
    return 'url("data:image/svg+xml,' + quote(svg, safe="") + '")'


def _mask_rule(selector: str, icon: str) -> str:
    m = _mask(ICONS[icon])
    return f"{selector}{{-webkit-mask-image:{m};mask-image:{m};}}\n"


def build_icon_css() -> str:
    css = "".join(_mask_rule(f".icon-{n}", n) for n in ICONS)
    for i, n in enumerate(TAB_ICONS, start=1):
        css += _mask_rule(
            f'.stTabs [data-baseweb="tab"]:nth-child({i})::before', n
        )
    css += _mask_rule('[data-testid="stExpander"] summary::before', "alert")
    return css


# ---------------------------------------------------------------------------
# Helper UI
# ---------------------------------------------------------------------------
def section_header(icon_name: str, title: str):
    """Subheader dengan badge hitam glossy + ikon putih."""
    st.markdown(
        f"""
        <div class="apple-section-title">
            <span class="apple-icon-badge">
                <span class="apple-svg-icon icon-{icon_name}"></span>
            </span>
            <span>{title}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def field_label(icon_name: str, text: str):
    """Label kontrol/filter dengan badge ikon hitam."""
    st.markdown(
        f"""
        <div class="apple-field-label">
            <span class="apple-field-icon">
                <span class="apple-svg-icon icon-{icon_name}"></span>
            </span>
            <span>{text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def icon_caption(icon_name: str, text: str):
    """Caption keterangan dengan ikon vektor."""
    st.markdown(
        f"""
        <div class="apple-icon-caption">
            <span class="apple-caption-icon">
                <span class="apple-svg-icon icon-{icon_name}"></span>
            </span>
            <span>{text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(icon_name: str, label: str, value: str, value_color: str = INK):
    """Kartu KPI putih glossy dengan badge ikon hitam."""
    st.markdown(
        f"""
        <div class="apple-kpi-card">
            <div class="apple-kpi-top">
                <span class="apple-kpi-icon">
                    <span class="apple-svg-icon icon-{icon_name}"></span>
                </span>
                <span class="apple-kpi-label">{label}</span>
            </div>
            <div class="apple-kpi-value" style="color: {value_color};">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


BASE_CSS = """
<style>
:root {
    color-scheme: light;
    --ink: #000000;
    --obsidian: #1D1D1F;
    --muted: #6E6E73;
    --line: rgba(0, 0, 0, 0.09);
    --line-strong: rgba(0, 0, 0, 0.16);
    --badge: linear-gradient(180deg, #2C2C2E 0%, #000000 100%);
    --card: linear-gradient(180deg, #FFFFFF 0%, #FAFAFC 100%);
    --shadow-sm: 0 4px 14px rgba(0, 0, 0, 0.04);
    --shadow-md: 0 10px 28px rgba(0, 0, 0, 0.05);
}

html, body, .stApp {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", sans-serif;
    background-color: #FFFFFF !important;
    color: var(--obsidian);
    -webkit-font-smoothing: antialiased;
}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
.stRadio label p,
label {
    color: var(--obsidian);
}

[data-testid="stHeader"] {
    background: rgba(255, 255, 255, 0.86) !important;
    backdrop-filter: blur(20px) saturate(180%);
    -webkit-backdrop-filter: blur(20px) saturate(180%);
    border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}

.block-container {
    padding-top: 2.3rem;
    padding-bottom: 3rem;
    max-width: 1300px;
}

hr { border-color: var(--line) !important; }

/* ---------- Sistem ikon (CSS mask, mengikuti warna teks) ---------- */
.apple-svg-icon {
    display: inline-block;
    background-color: currentColor;
    -webkit-mask-size: contain;
    mask-size: contain;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    flex-shrink: 0;
}

/* ---------- Hero ---------- */
.apple-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    padding: 6px 15px;
    margin-bottom: 12px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--ink);
    background: linear-gradient(180deg, #FFFFFF 0%, #F2F2F7 100%);
    border: 1px solid var(--line-strong);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04), inset 0 1px 0 #FFFFFF;
}
.apple-eyebrow .apple-svg-icon { width: 18px; height: 18px; color: var(--ink); }

.apple-hero {
    display: flex;
    align-items: center;
    gap: 18px;
    margin: 0.2rem 0 1.3rem 0;
}
.apple-hero-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 62px;
    height: 62px;
    border-radius: 18px;
    background: var(--badge);
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.28);
    flex-shrink: 0;
}
.apple-hero-icon .apple-svg-icon { width: 32px; height: 32px; color: #FFFFFF; }
.apple-hero-title {
    font-weight: 700;
    letter-spacing: -0.035em;
    font-size: 2.38rem;
    line-height: 1.1;
    color: var(--ink);
    margin: 0 0 0.28rem 0;
}
.apple-hero-subtitle {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--muted);
    font-size: 0.95rem;
    margin: 0;
}
.apple-hero-subtitle .apple-svg-icon { width: 18px; height: 18px; color: var(--ink); }

/* ---------- Judul seksi, label, caption ---------- */
.apple-section-title {
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 1.15rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--obsidian);
    margin: 0.7rem 0 0.85rem 0;
}
.apple-icon-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 44px;
    height: 44px;
    border-radius: 13px;
    background: var(--badge);
    box-shadow: 0 5px 12px rgba(0, 0, 0, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.28);
    flex-shrink: 0;
}
.apple-icon-badge .apple-svg-icon { width: 24px; height: 24px; color: #FFFFFF; }

.apple-field-label {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--obsidian);
    margin-bottom: 0.45rem;
}
.apple-field-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    border-radius: 9px;
    background: var(--badge);
    box-shadow: 0 3px 8px rgba(0, 0, 0, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.22);
    flex-shrink: 0;
}
.apple-field-icon .apple-svg-icon { width: 17px; height: 17px; color: #FFFFFF; }

.apple-icon-caption {
    display: flex;
    align-items: center;
    gap: 9px;
    color: var(--muted);
    font-size: 0.85rem;
    margin: 0.4rem 0 0.9rem 0;
}
.apple-caption-icon { display: inline-flex; align-items: center; flex-shrink: 0; }
.apple-caption-icon .apple-svg-icon { width: 20px; height: 20px; color: var(--ink); }

/* ---------- [RENCANA 1] KPI ---------- */
.apple-kpi-card {
    position: relative;
    overflow: hidden;
    background: linear-gradient(165deg, #FFFFFF 0%, #F7F7FA 100%);
    border: 1px solid var(--line);
    border-top: 1px solid #FFFFFF;
    border-radius: 20px;
    padding: 1.15rem;
    box-shadow: var(--shadow-md), 0 2px 6px rgba(0, 0, 0, 0.03), inset 0 1px 0 #FFFFFF;
    transition: transform 0.22s cubic-bezier(0.25, 1, 0.5, 1), box-shadow 0.22s ease, border-color 0.22s ease;
}
.apple-kpi-card::before {
    content: "";
    position: absolute;
    top: -45%;
    left: -25%;
    width: 150%;
    height: 90%;
    background: radial-gradient(ellipse at top, rgba(255, 255, 255, 0.92) 0%, transparent 72%);
    pointer-events: none;
}
.apple-kpi-card:hover {
    transform: translateY(-2px);
    border-color: var(--line-strong);
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.08), 0 3px 8px rgba(0, 0, 0, 0.04);
}
.apple-kpi-top { display: flex; align-items: center; gap: 11px; margin-bottom: 0.75rem; position: relative; }
.apple-kpi-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 46px;
    height: 46px;
    border-radius: 13px;
    background: var(--badge);
    box-shadow: 0 5px 12px rgba(0, 0, 0, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.26);
    flex-shrink: 0;
}
.apple-kpi-icon .apple-svg-icon { width: 24px; height: 24px; color: #FFFFFF; }
.apple-kpi-label {
    font-size: 0.76rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    line-height: 1.25;
}
.apple-kpi-value {
    position: relative;
    font-size: 1.68rem;
    font-weight: 700;
    letter-spacing: -0.03em;
    font-variant-numeric: tabular-nums;
    line-height: 1.15;
}

/* ---------- [RENCANA 2] Filter ---------- */
.st-key-filter_panel {
    background: linear-gradient(180deg, #FFFFFF 0%, #F9F9FB 100%);
    border: 1px solid var(--line);
    border-radius: 22px;
    padding: 1.2rem 1.45rem 1.4rem 1.45rem;
    margin: 0.65rem 0 1.35rem 0;
    box-shadow: var(--shadow-sm);
}

/* Kotak select & input: putih, border abu tipis, fokus hitam */
[data-baseweb="select"] > div,
[data-baseweb="input"] > div {
    background: #FFFFFF !important;
    color: var(--obsidian) !important;
    border: 1px solid #D2D2D7 !important;
    border-radius: 12px !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
[data-baseweb="select"]:focus-within > div,
[data-baseweb="input"]:focus-within > div {
    border-color: var(--ink) !important;
    box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.08) !important;
}
[data-baseweb="select"] input,
[data-baseweb="input"] input,
[data-testid="stDateInput"] input,
[data-testid="stNumberInput"] input {
    color: var(--obsidian) !important;
    -webkit-text-fill-color: var(--obsidian) !important;
    background: transparent !important;
    border: none !important;
    outline: none !important;
}
[data-baseweb="select"] * { color: var(--obsidian); }
[data-testid="stDateInput"] input::placeholder {
    color: #8E8E93 !important;
    -webkit-text-fill-color: #8E8E93 !important;
}

/* ---------- Popover: kalender & dropdown, murni hitam-putih ---------- */
[data-baseweb="popover"],
[data-baseweb="popover"] > div {
    background: #FFFFFF !important;
    border: 1px solid var(--line-strong) !important;
    border-radius: 18px !important;
    box-shadow: 0 20px 44px rgba(0, 0, 0, 0.14) !important;
    overflow: hidden !important;
}
[data-baseweb="calendar"] { padding: 12px !important; background: #FFFFFF !important; }
[data-baseweb="popover"] [data-baseweb="calendar"],
[data-baseweb="popover"] [data-baseweb="calendar"] * {
    background-color: transparent !important;
    color: var(--obsidian) !important;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif !important;
}
[data-baseweb="calendar"] *::before,
[data-baseweb="calendar"] *::after {
    background-color: transparent !important;
    border-color: transparent !important;
}
[data-baseweb="calendar"] button {
    background: #F5F5F7 !important;
    border: 1px solid var(--line) !important;
    border-radius: 10px !important;
    color: var(--ink) !important;
    font-weight: 600 !important;
    padding: 4px 10px !important;
}
[data-baseweb="calendar"] button:hover { background: var(--mist, #F2F2F7) !important; }
[data-baseweb="calendar"] [role="columnheader"] {
    color: #8E8E93 !important;
    font-weight: 600 !important;
    font-size: 0.78rem !important;
}
[data-baseweb="calendar"] [role="gridcell"] {
    border-radius: 999px !important;
    font-weight: 500 !important;
    transition: background-color 0.15s ease;
}
[data-baseweb="calendar"] [role="gridcell"]:hover,
[data-baseweb="calendar"] [role="gridcell"]:hover > div {
    background-color: #F2F2F7 !important;
    color: var(--ink) !important;
    border-radius: 999px !important;
}
[data-baseweb="calendar"] [aria-selected="true"],
[data-baseweb="calendar"] [aria-selected="true"] > div,
[data-baseweb="calendar"] [aria-selected="true"] * {
    background-color: var(--ink) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    border-radius: 999px !important;
}

[data-baseweb="popover"] ul,
[data-baseweb="popover"] li,
[data-baseweb="popover"] [role="option"] {
    background-color: #FFFFFF !important;
    color: var(--obsidian) !important;
}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] li:hover {
    background-color: #F2F2F7 !important;
    border-radius: 8px;
}
[data-baseweb="popover"] [aria-selected="true"] {
    background-color: var(--ink) !important;
    color: #FFFFFF !important;
    border-radius: 8px;
}

/* Radio & checkbox: aktif = hitam, titik/centang putih */
label[data-baseweb="checkbox"]:has(input:checked) > span:first-child,
label[data-baseweb="radio"]:has(input:checked) > div:first-child {
    background-color: var(--ink) !important;
    border-color: var(--ink) !important;
}
label[data-baseweb="radio"]:has(input:checked) > div:first-child > div {
    background-color: #FFFFFF !important;
}
label[data-baseweb="radio"] > div:first-child { border-color: #8E8E93 !important; }

/* ---------- Tab: pill apung ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: #F5F5F7;
    padding: 6px;
    border-radius: 999px;
    border: 1px solid var(--line);
    width: fit-content;
    margin-bottom: 1.2rem;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] { display: none !important; }

.stTabs [data-baseweb="tab"] {
    display: inline-flex !important;
    align-items: center !important;
    gap: 10px !important;
    border-radius: 999px !important;
    padding: 0.58rem 1.4rem !important;
    background: transparent !important;
    border: none !important;
    color: var(--muted) !important;
    transition: all 0.22s cubic-bezier(0.25, 1, 0.5, 1);
}
.stTabs [data-baseweb="tab"]::before {
    content: "";
    display: inline-block;
    width: 22px;
    height: 22px;
    background-color: currentColor;
    -webkit-mask-size: contain;
    mask-size: contain;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    flex-shrink: 0;
}
.stTabs [data-baseweb="tab"] p { color: inherit !important; font-weight: 500; font-size: 0.93rem; }

/* Hover hanya untuk tab tidak aktif (mencegah hitam-di-atas-hitam) */
.stTabs [data-baseweb="tab"]:not([aria-selected="true"]):hover {
    color: var(--ink) !important;
    background: rgba(0, 0, 0, 0.04) !important;
}
.stTabs [aria-selected="true"],
.stTabs [aria-selected="true"]:hover {
    background: var(--badge) !important;
    color: #FFFFFF !important;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
}
.stTabs [aria-selected="true"] p,
.stTabs [aria-selected="true"]:hover p { color: #FFFFFF !important; font-weight: 600 !important; }

/* ---------- Kartu grafik, tabel, expander ---------- */
[data-testid="stPlotlyChart"] {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 14px 16px 8px 16px;
    box-shadow: var(--shadow-md), 0 1px 3px rgba(0, 0, 0, 0.03);
    margin-bottom: 0.45rem;
}
[data-testid="stDataFrame"] {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: var(--shadow-sm);
}
[data-testid="stExpander"] {
    background: var(--card) !important;
    border: 1px solid var(--line) !important;
    border-radius: 18px !important;
    box-shadow: var(--shadow-sm);
    margin-top: 0.6rem;
}
[data-testid="stExpander"] summary {
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    font-weight: 600 !important;
    color: var(--obsidian) !important;
}
[data-testid="stExpander"] summary::before {
    content: "";
    display: inline-block;
    width: 22px;
    height: 22px;
    background-color: var(--ink);
    -webkit-mask-size: contain;
    mask-size: contain;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    flex-shrink: 0;
}

/* Alert info/warning/error: putih bersih, aksen hitam */
[data-testid="stAlert"] {
    background: #F5F5F7 !important;
    border: 1px solid var(--line) !important;
    border-radius: 14px !important;
    color: var(--obsidian) !important;
}
[data-testid="stAlert"] * { color: var(--obsidian) !important; }

.apple-footer {
    display: flex;
    align-items: center;
    gap: 10px;
    color: var(--muted);
    font-size: 0.86rem;
}
.apple-footer .apple-svg-icon { width: 22px; height: 22px; color: var(--ink); }

/*ICONS*/
</style>
"""

st.markdown(BASE_CSS.replace("/*ICONS*/", build_icon_css()), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Koneksi + cache
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Menyiapkan DuckDB...")
def get_con():
    return q.get_connection()


@st.cache_data(show_spinner=False)
def run(nama: str, filters: q.Filters, **kwargs):
    """Jalankan query_* ber-filter dan simpan hasilnya di cache."""
    return getattr(q, nama)(get_con(), filters, **kwargs)


@st.cache_data(show_spinner=False)
def opsi(nama: str):
    """Query tanpa filter (pilihan filter)."""
    return getattr(q, nama)(get_con())


def rapikan(fig, tinggi: int = 340, x=None, y=None, legend=None):
    """Gaya grafik seragam hitam-putih. x / y = judul sumbu, legend = judul legend."""
    hitam = OBSIDIAN
    abu = "#6E6E73"

    def judul(teks):
        return dict(text=teks, font=dict(color=abu, size=12))

    fig.update_layout(
        template="plotly_white",
        height=tinggi,
        margin=dict(l=4, r=4, t=12, b=4),
        legend=dict(
            orientation="h",
            y=-0.3 if x else -0.22,
            title=judul(legend),
            font=dict(color=hitam, size=12),
            bgcolor="rgba(0,0,0,0)",
        ),
        font=dict(
            family='-apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif',
            color=hitam,
        ),
        hoverlabel=dict(
            font=dict(color="#FFFFFF", size=12),
            bgcolor=OBSIDIAN,
            bordercolor=INK,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(
        showgrid=False,
        title=judul(x),
        automargin=True,
        tickfont=dict(color=abu, size=11),
        linecolor="#D2D2D7",
        tickcolor="#D2D2D7",
    )
    fig.update_yaxes(
        gridcolor=MIST,
        zerolinecolor=LIGHT_GRAY,
        title=judul(y),
        automargin=True,
        tickfont=dict(color=abu, size=11),
        linecolor="#D2D2D7",
        tickcolor="#D2D2D7",
    )
    fig.update_coloraxes(
        colorbar=dict(tickfont=dict(color=hitam), title=dict(font=dict(color=hitam)))
    )
    return fig


def tampil(df, buat_fig, tinggi: int = 340, x=None, y=None, legend=None):
    """Gambar chart dari Polars DataFrame; tampilkan info bila kosong."""
    if df.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
        return
    fig = rapikan(buat_fig(df.to_pandas()), tinggi, x=x, y=y, legend=legend)
    st.plotly_chart(fig, width="stretch", theme=None)


# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="apple-eyebrow"><span class="apple-svg-icon icon-building"></span>'
    "<span>Los Angeles Civic Intelligence • 2024</span></div>",
    unsafe_allow_html=True,
)
st.markdown(
    """
    <div class="apple-hero">
        <div class="apple-hero-icon"><span class="apple-svg-icon icon-landmark"></span></div>
        <div>
            <div class="apple-hero-title">LA 311 Public Service Analytics</div>
            <p class="apple-hero-subtitle">
                <span class="apple-svg-icon icon-compass"></span>
                <span>Persebaran dan penanganan pengaduan masyarakat Los Angeles, 2024</span>
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    get_con()
except (FileNotFoundError, ValueError) as e:
    st.error(str(e))
    st.stop()

# ---------------------------------------------------------------------------
# [RENCANA 1] KPI - tempat disiapkan dulu (di atas), diisi setelah filter dibaca
# ---------------------------------------------------------------------------
kpi_slot = st.container(key="kpi")

# ---------------------------------------------------------------------------
# [RENCANA 2] Filter - di bawah KPI, berlaku untuk KPI dan semua tab
# ---------------------------------------------------------------------------
rng = opsi("query_rentang_tanggal").row(0, named=True)
tmin, tmax = rng["tanggal_min"], rng["tanggal_max"]

PRESET_PERIODE = [
    "Semua Tanggal (2024)",
    "Kuartal 1 (Jan – Mar 2024)",
    "Kuartal 2 (Apr – Jun 2024)",
    "Kuartal 3 (Jul – Sep 2024)",
    "Kuartal 4 (Okt – Des 2024)",
    "Pilih Tanggal Manual",
]

with st.container(key="filter_panel"):
    section_header("sliders", "Filter Data")
    fc1, fc2, fc3, fc4 = st.columns([1.2, 1, 1, 1])
    with fc1:
        field_label("calendar", "Periode Waktu")
        mode_waktu = st.selectbox(
            "Periode Waktu",
            PRESET_PERIODE,
            index=0,
            label_visibility="collapsed",
        )
    with fc2:
        field_label("tag", "Kategori Pengaduan")
        kategori = st.selectbox(
            "Kategori",
            ["Semua"] + opsi("query_opsi_kategori")["kategori"].to_list(),
            label_visibility="collapsed",
        )
    with fc3:
        field_label("map-pin", "Wilayah (Neighborhood Council)")
        wilayah = st.selectbox(
            "Wilayah (Neighborhood Council)",
            ["Semua"] + opsi("query_opsi_wilayah")["wilayah"].to_list(),
            label_visibility="collapsed",
        )
    with fc4:
        field_label("check-square", "Status Laporan")
        status = st.selectbox(
            "Status",
            ["Semua"] + opsi("query_opsi_status")["status_group"].to_list(),
            label_visibility="collapsed",
        )

    if mode_waktu == "Pilih Tanggal Manual":
        dc1, dc2, _ = st.columns([1, 1, 2])
        with dc1:
            field_label("calendar", "Dari Tanggal")
            mulai = st.date_input(
                "Dari Tanggal",
                value=tmin,
                min_value=tmin,
                max_value=tmax,
                format="DD/MM/YYYY",
                label_visibility="collapsed",
            )
        with dc2:
            field_label("calendar", "Sampai Tanggal")
            akhir = st.date_input(
                "Sampai Tanggal",
                value=tmax,
                min_value=mulai,
                max_value=tmax,
                format="DD/MM/YYYY",
                label_visibility="collapsed",
            )
    elif mode_waktu == "Kuartal 1 (Jan – Mar 2024)":
        mulai, akhir = max(tmin, date(2024, 1, 1)), min(tmax, date(2024, 3, 31))
    elif mode_waktu == "Kuartal 2 (Apr – Jun 2024)":
        mulai, akhir = max(tmin, date(2024, 4, 1)), min(tmax, date(2024, 6, 30))
    elif mode_waktu == "Kuartal 3 (Jul – Sep 2024)":
        mulai, akhir = max(tmin, date(2024, 7, 1)), min(tmax, date(2024, 9, 30))
    elif mode_waktu == "Kuartal 4 (Okt – Des 2024)":
        mulai, akhir = max(tmin, date(2024, 10, 1)), min(tmax, date(2024, 12, 31))
    else:
        mulai, akhir = None, None  # Semua Tanggal

f = q.Filters(
    start_date=mulai,
    end_date=akhir,
    request_type=None if kategori == "Semua" else kategori,
    nc_name=None if wilayah == "Semua" else wilayah,
    status_group=None if status == "Semua" else status,
)

# ---------------------------------------------------------------------------
# [RENCANA 1] Isi KPI memakai filter di atas
# ---------------------------------------------------------------------------
k = run("query_kpi", f).row(0, named=True)
rate = k["completion_rate_pct"]
median = k["median_hari"]
with kpi_slot:
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        render_kpi_card(
            "layers", "Total Laporan", f"{k['total_laporan']:,}", KPI_VALUE_COLORS["total"]
        )
    with c2:
        render_kpi_card(
            "check-circle", "Laporan Selesai", f"{k['laporan_selesai']:,}",
            KPI_VALUE_COLORS["selesai"],
        )
    with c3:
        render_kpi_card(
            "clock", "Laporan Terbuka", f"{k['laporan_terbuka']:,}",
            KPI_VALUE_COLORS["terbuka"],
        )
    with c4:
        render_kpi_card(
            "x-circle", "Dibatalkan", f"{k['laporan_dibatalkan']:,}",
            KPI_VALUE_COLORS["batal"],
        )
    with c5:
        render_kpi_card(
            "arrow-up-right", "Dialihkan", f"{k['laporan_dialihkan']:,}",
            KPI_VALUE_COLORS["alih"],
        )
    with c6:
        render_kpi_card(
            "gauge",
            "Completion Rate",
            f"{rate:.1f}%" if rate is not None else "-",
            KPI_VALUE_COLORS["rate"],
        )
    icon_caption(
        "info",
        f"Dibatalkan = Cancelled, Dialihkan = Referred Out. Status lain: "
        f"{k['laporan_lainnya']:,}. "
        f"Completion rate = selesai / (selesai + terbuka). "
        + (f"Median waktu penyelesaian {median:.1f} hari." if median is not None else ""),
    )

if not k["total_laporan"]:
    st.warning("Tidak ada data untuk kombinasi filter ini.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(
    ["Tren Temporal", "Distribusi & Anomali", "Peta Wilayah", "Tabel Data"]
)

# ---------------------------------------------------------------------------
# [RENCANA 3] Tab 1 - Tren temporal (1 kolom tersusun ke bawah)
# ---------------------------------------------------------------------------
with tab1:
    section_header("trending-up", "Laporan per bulan")

    def fig_bulanan(d):
        fig = px.line(
            d,
            x="bulan",
            y="total_laporan",
            markers=True,
            color_discrete_sequence=[INK],
        )
        fig.update_traces(
            line=dict(width=2.6, color=INK),
            marker=dict(size=7, color=INK, line=dict(width=1.8, color="#FFFFFF")),
            fill="tozeroy",
            fillcolor="rgba(0, 0, 0, 0.04)",
        )
        return fig

    tampil(
        run("query_tren_bulanan", f),
        fig_bulanan,
        tinggi=360,
        x="Bulan",
        y="Jumlah laporan",
    )

    section_header("bar-chart", "Laporan masuk vs selesai")

    def fig_masuk_selesai(d):
        fig = go.Figure()
        fig.add_bar(x=d["bulan"], y=d["masuk"], name="Masuk", marker_color=INK)
        fig.add_bar(x=d["bulan"], y=d["selesai"], name="Selesai", marker_color=SLATE_GRAY)
        fig.update_layout(barmode="group", bargap=0.22)
        return fig

    tampil(
        run("query_masuk_vs_selesai", f),
        fig_masuk_selesai,
        tinggi=360,
        x="Bulan",
        y="Jumlah laporan",
    )
    icon_caption(
        "info", "Selesai = laporan Closed dalam filter, menurut bulan ClosedDate."
    )

    section_header("activity", "Tren harian dan moving average")

    def fig_harian(d):
        fig = go.Figure()
        fig.add_scatter(
            x=d["tanggal"],
            y=d["total_laporan"],
            mode="lines",
            name="Harian",
            line=dict(color=SILVER_GRAY, width=1),
        )
        fig.add_scatter(
            x=d["tanggal"],
            y=d["ma_7"],
            mode="lines",
            name="MA 7 hari",
            line=dict(color=STEEL, width=2.2),
        )
        fig.add_scatter(
            x=d["tanggal"],
            y=d["ma_30"],
            mode="lines",
            name="MA 30 hari",
            line=dict(color=INK, width=2.8),
        )
        fig.update_layout(hovermode="x unified")
        return fig

    tampil(
        run("query_tren_harian", f),
        fig_harian,
        tinggi=360,
        x="Tanggal",
        y="Jumlah laporan per hari",
    )

    section_header("calendar", "Pola per hari")
    tampil(
        run("query_pola_hari", f),
        lambda d: px.bar(d, x="hari", y="total_laporan", color_discrete_sequence=[INK]),
        tinggi=360,
        x="Hari",
        y="Jumlah laporan",
    )

# ---------------------------------------------------------------------------
# [RENCANA 4] Tab 2 - Distribusi & anomali (1 kolom tersusun ke bawah)
# ---------------------------------------------------------------------------
with tab2:
    section_header("map-pin", "10 jalan dengan laporan terbanyak")
    tampil(
        run("query_top_10_jalan", f),
        lambda d: px.bar(
            d.sort_values("total_laporan"),
            x="total_laporan",
            y="nama_jalan",
            orientation="h",
            color_discrete_sequence=[INK],
        ),
        tinggi=380,
        x="Jumlah laporan",
        y="Nama jalan",
    )

    section_header("pie-chart", "Distribusi kategori")

    def fig_donut(d):
        fig = px.pie(
            d,
            names="kategori",
            values="total_laporan",
            hole=0.58,
            color_discrete_sequence=MONOCHROME,
            color_discrete_map={"Others": LIGHT_GRAY},
        )
        fig.update_traces(marker=dict(line=dict(color="#FFFFFF", width=2)))
        return fig

    tampil(
        run("query_kategori_donut", f),
        fig_donut,
        tinggi=380,
        legend="Kategori",
    )

    section_header("stacked-bar", "Kategori berdasarkan status")

    def fig_kat_status(d):
        fig = px.bar(
            d,
            x="total_laporan",
            y="kategori",
            color="status_group",
            orientation="h",
            color_discrete_map=STATUS_COLORS,
        )
        fig.update_yaxes(categoryorder="total ascending")
        return fig

    tampil(
        run("query_kategori_status", f),
        fig_kat_status,
        tinggi=400,
        x="Jumlah laporan",
        y="Kategori",
        legend="Status",
    )

    section_header("grid", "Kategori pengaduan pada 10 jalan teratas")

    def fig_treemap(d):
        fig = px.treemap(
            d,
            path=["nama_jalan", "kategori"],
            values="total_laporan",
            color="total_laporan",
            color_continuous_scale=[LIGHT_GRAY, STEEL, INK],
        )
        fig.update_traces(
            marker=dict(line=dict(width=1.5, color="#FFFFFF")),
            textfont=dict(color="#FFFFFF"),
        )
        fig.update_coloraxes(showscale=False)
        return fig

    tampil(run("query_kategori_per_jalan", f), fig_treemap, tinggi=420)

    section_header("timer", "Waktu penyelesaian")
    field_label("filter", "Kelompokkan durasi berdasarkan:")
    dimensi = st.radio(
        "Kelompokkan berdasarkan",
        ["Kategori", "Departemen"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if dimensi == "Kategori":
        df_durasi = run("query_durasi_per_kategori", f).head(15)
        sumbu = "kategori"
    else:
        df_durasi = run("query_durasi_per_owner", f)
        sumbu = "departemen"
    tampil(
        df_durasi,
        lambda d: px.bar(
            d.sort_values("rata_rata_hari"),
            x="rata_rata_hari",
            y=sumbu,
            orientation="h",
            color_discrete_sequence=[INK],
            hover_data=["median_hari", "n_selesai"],
        ),
        tinggi=400,
        x="Rata-rata waktu penyelesaian (hari)",
        y=dimensi,
    )
    icon_caption(
        "info", "Rata-rata hari dari dibuat hingga ditutup, hanya laporan Closed."
    )

    with st.expander("Hari dengan lonjakan atau penurunan tidak wajar"):
        df_anomali = run("query_anomali_harian", f)
        if df_anomali.is_empty():
            st.write("Tidak ada hari anomali (|z-score| > 3).")
        else:
            st.dataframe(df_anomali, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# [RENCANA 5] Tab 3 - Peta (Light, 1 kolom ke bawah)
# ---------------------------------------------------------------------------
PETA = dict(center=dict(lat=34.05, lon=-118.25), zoom=8.8, map_style="carto-positron")

with tab3:
    section_header("map", "Peta Persebaran Pengaduan Geospasial")
    field_label("filter", "Mode tampilan titik peta:")
    mode = st.radio(
        "Tampilan peta",
        ["Titik laporan", "Titik per status"],
        horizontal=True,
        label_visibility="collapsed",
    )
    df_titik = run("query_peta_sampel", f, n=5000)
    if df_titik.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
    else:
        t = df_titik.to_pandas()
        hover = (
            t["SRNumber"].astype(str)
            + "<br>"
            + t["kategori"]
            + "<br>"
            + t["status_group"]
        )
        fig = go.Figure()
        # Cincin putih di bawah titik supaya tampil seperti pin presisi
        fig.add_trace(
            go.Scattermap(
                lat=t["lat"],
                lon=t["lon"],
                mode="markers",
                marker=dict(size=14, color="#FFFFFF"),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        if mode == "Titik laporan":
            fig.add_trace(
                go.Scattermap(
                    lat=t["lat"],
                    lon=t["lon"],
                    mode="markers",
                    marker=dict(size=9, color=INK),
                    text=hover,
                    hoverinfo="text",
                    showlegend=False,
                )
            )
        else:
            for nama, grup in t.groupby("status_group"):
                fig.add_trace(
                    go.Scattermap(
                        lat=grup["lat"],
                        lon=grup["lon"],
                        mode="markers",
                        marker=dict(
                            size=9,
                            color=STATUS_MAP_COLORS.get(nama, "#64748B"),
                        ),
                        text=hover[grup.index],
                        hoverinfo="text",
                        name=nama,
                    )
                )
        fig.update_layout(
            map=dict(style=PETA["map_style"], center=PETA["center"], zoom=PETA["zoom"])
        )
        st.plotly_chart(
            rapikan(fig, 520, legend="Status" if mode == "Titik per status" else None),
            width="stretch",
            theme=None,
        )
        icon_caption(
            "info",
            "Setiap titik = satu laporan (sampel acak 5.000 titik agar peta tetap "
            "ringan). Zoom untuk melihat posisinya, arahkan kursor untuk melihat "
            "nomor laporan, kategori, dan status.",
        )

    section_header("compass", "Wilayah dengan laporan terbanyak")
    tampil(
        run("query_distribusi_wilayah", f, sertakan_unknown=False).head(15),
        lambda d: px.bar(
            d.sort_values("total_laporan"),
            x="total_laporan",
            y="wilayah",
            orientation="h",
            color_discrete_sequence=[INK],
            hover_data=["completion_rate_pct"],
        ),
        tinggi=420,
        x="Jumlah laporan",
        y="Wilayah (Neighborhood Council)",
    )

    section_header("target", "Titik dengan konsentrasi tertinggi")
    df_hot = run("query_hotspot", f)
    if df_hot.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
    else:
        st.dataframe(df_hot, width="stretch", hide_index=True, height=420)

# ---------------------------------------------------------------------------
# [RENCANA 6] Tab 4 - Tabel detail
# ---------------------------------------------------------------------------
with tab4:
    section_header("table", "Rincian Data Pengaduan")
    total = run("query_jumlah_baris", f)
    col_a, col_b, _ = st.columns([1, 1, 3])
    with col_a:
        field_label("list", "Baris per halaman")
        ukuran = st.selectbox(
            "Baris per halaman", [25, 50, 100], index=1, label_visibility="collapsed"
        )
    maks = max(1, math.ceil(total / ukuran))
    with col_b:
        field_label("file-text", "Halaman")
        hal = st.number_input(
            "Halaman",
            min_value=1,
            max_value=maks,
            value=1,
            step=1,
            label_visibility="collapsed",
        )

    df_tabel = run(
        "query_tabel_detail", f, limit=ukuran, offset=(int(hal) - 1) * ukuran
    )
    st.dataframe(df_tabel, width="stretch", hide_index=True)
    icon_caption("info", f"{total:,} baris, halaman {int(hal):,} dari {maks:,}.")

st.divider()