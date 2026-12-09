"""LA 311 Public Service Analytics - dashboard Streamlit (Apple Light Glossy B&W + Large Icons).

Struktur mengikuti Bagian 5 proposal:
    [RENCANA 1] KPI header          [RENCANA 2] Filter (di bawah KPI)
    [RENCANA 3] Tab 1 Tren          [RENCANA 4] Tab 2 Distribusi & Anomali
    [RENCANA 5] Tab 3 Peta          [RENCANA 6] Tab 4 Tabel detail

Semua data diambil dari src/queries.py (DuckDB -> Polars).
Jalankan: streamlit run app.py
"""

from __future__ import annotations

import math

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
# Tema: Putih Bersih (#FFFFFF) + Primer Hitam (#000000) Apple Glossy
# ---------------------------------------------------------------------------
PRIMARY_BLACK = "#000000"
OBSIDIAN = "#1D1D1F"
CHARCOAL = "#48484A"
SLATE_GRAY = "#8E8E93"
SILVER_GRAY = "#C7C7CC"
LIGHT_GRAY = "#E5E5EA"

MONOCHROME = ["#1D1D1F", "#48484A", "#8E8E93", "#AEAEB2", "#D1D1D6"]

STATUS_COLORS = {
    "Closed": "#1D1D1F",
    "Open": "#8E8E93",
    "Referred Out": "#AEAEB2",
    "Cancelled": "#D1D1D6",
    "Lainnya": "#E5E5EA",
}

# Warna titik peta per status (Apple Light Mode semantic palette)
STATUS_MAP_COLORS = {
    "Closed": "#16A34A",        # Hijau
    "Open": "#D97706",          # Kuning / Amber
    "Cancelled": "#DC2626",     # Merah
    "Referred Out": "#EA580C",  # Oranye
    "Lainnya": "#64748B",       # Abu-abu
}

# ---------------------------------------------------------------------------
# Koleksi Ikon Vektor Profesional (SF Symbols / Lucide 2px Stroke)
# ---------------------------------------------------------------------------
ICONS = {
    "landmark": '<svg viewBox="0 0 24 24"><line x1="3" y1="22" x2="21" y2="22"/><line x1="6" y1="18" x2="6" y2="11"/><line x1="10" y1="18" x2="10" y2="11"/><line x1="14" y1="18" x2="14" y2="11"/><line x1="18" y1="18" x2="18" y2="11"/><polygon points="12 2 20 7 4 7"/></svg>',
    "building": '<svg viewBox="0 0 24 24"><path d="M3 21h18"/><path d="M5 21V7l8-4v18"/><path d="M19 21V11l-6-4"/><path d="M9 9v.01"/><path d="M9 12v.01"/><path d="M9 15v.01"/><path d="M9 18v.01"/></svg>',
    "layers": '<svg viewBox="0 0 24 24"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
    "check_circle": '<svg viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "x_circle": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
    "arrow_up_right": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 16 16 12 12 8"/><line x1="8" y1="12" x2="16" y2="12"/></svg>',
    "gauge": '<svg viewBox="0 0 24 24"><path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/></svg>',
    "sliders": '<svg viewBox="0 0 24 24"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>',
    "trending_up": '<svg viewBox="0 0 24 24"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>',
    "bar_chart": '<svg viewBox="0 0 24 24"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    "activity": '<svg viewBox="0 0 24 24"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "calendar": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    "map_pin": '<svg viewBox="0 0 24 24"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>',
    "map": '<svg viewBox="0 0 24 24"><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/><line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/></svg>',
    "pie_chart": '<svg viewBox="0 0 24 24"><path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/></svg>',
    "stacked_bar": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="4" rx="1"/><rect x="3" y="10" width="13" height="4" rx="1"/><rect x="3" y="17" width="16" height="4" rx="1"/></svg>',
    "grid": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>',
    "timer": '<svg viewBox="0 0 24 24"><line x1="10" y1="2" x2="14" y2="2"/><line x1="12" y1="14" x2="15" y2="11"/><circle cx="12" cy="14" r="8"/></svg>',
    "compass": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    "target": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
    "table": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="9" x2="9" y2="21"/></svg>',
    "database": '<svg viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>',
    "tag": '<svg viewBox="0 0 24 24"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>',
    "check_square": '<svg viewBox="0 0 24 24"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
    "info": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
    "filter": '<svg viewBox="0 0 24 24"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>',
    "list": '<svg viewBox="0 0 24 24"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>',
    "file_text": '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
}


def section_header(icon_name: str, title: str):
    """Render subheader profesional dengan badge ikon vektor berukuran besar."""
    svg = ICONS.get(icon_name, "")
    st.markdown(
        f"""
        <div class="apple-section-title">
            <span class="apple-icon-badge">{svg}</span>
            <span>{title}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def field_label(icon_name: str, text: str):
    """Render label kontrol/input dengan ikon vektor hitam tegas."""
    svg = ICONS.get(icon_name, "")
    st.markdown(
        f"""
        <div class="apple-field-label">
            <span class="apple-field-icon">{svg}</span>
            <span>{text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def icon_caption(icon_name: str, text: str):
    """Render caption keterangan dengan ikon vektor profesional."""
    svg = ICONS.get(icon_name, "")
    st.markdown(
        f"""
        <div class="apple-icon-caption">
            <span class="apple-caption-icon">{svg}</span>
            <span>{text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    icon_name: str, label: str, value: str, value_color: str = "#000000"
):
    """Render kartu KPI glossy putih dengan badge ikon primer hitam berukuran besar."""
    svg = ICONS.get(icon_name, "")
    st.markdown(
        f"""
        <div class="apple-kpi-card">
            <div class="apple-kpi-top">
                <span class="apple-kpi-icon">{svg}</span>
                <span class="apple-kpi-label">{label}</span>
            </div>
            <div class="apple-kpi-value" style="color: {value_color};">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


st.markdown(
    """
    <style>
    /* ===================================================================
       APPLE WHITE & PRIMARY BLACK GLOSSY THEME + LARGE PROFESSIONAL ICONS
       =================================================================== */
    :root {
        color-scheme: light;
        --bg-white: #FFFFFF;
        --primary-black: #000000;
        --text-obsidian: #1D1D1F;
        --text-muted: #6E6E73;
    }

    html, body, .stApp {
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", sans-serif;
        background-color: #FFFFFF !important;
        color: var(--text-obsidian);
        -webkit-font-smoothing: antialiased;
    }

    /* Sticky Frosted White Header */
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

    /* Hero Header dengan Ikon Utama Besar */
    .apple-hero {
        display: flex;
        align-items: center;
        gap: 18px;
        margin-top: 0.25rem;
        margin-bottom: 1.25rem;
    }

    .apple-hero-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 58px;
        height: 58px;
        border-radius: 16px;
        background: linear-gradient(180deg, #2C2C2E 0%, #000000 100%);
        box-shadow:
            0 10px 24px rgba(0, 0, 0, 0.18),
            inset 0 1px 0 rgba(255, 255, 255, 0.28);
        flex-shrink: 0;
    }

    .apple-hero-icon svg {
        width: 30px;
        height: 30px;
        stroke: #FFFFFF;
        stroke-width: 1.9;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
    }

    .apple-hero-title {
        font-weight: 700;
        letter-spacing: -0.035em;
        font-size: 2.35rem;
        line-height: 1.1;
        background: linear-gradient(180deg, #000000 0%, #3A3A3C 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0 0 0.25rem 0;
    }

    .apple-hero-subtitle {
        display: flex;
        align-items: center;
        gap: 7px;
        color: #6E6E73;
        font-size: 0.94rem;
        margin: 0;
    }

    .apple-hero-subtitle svg {
        width: 17px;
        height: 17px;
        stroke: #000000;
        stroke-width: 1.9;
        fill: none;
        flex-shrink: 0;
    }

    /* Eyebrow Pill Badge */
    .apple-eyebrow {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 6px 14px;
        margin-bottom: 10px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        letter-spacing: 0.07em;
        text-transform: uppercase;
        color: #000000;
        background: linear-gradient(180deg, #FFFFFF 0%, #F2F2F7 100%);
        border: 1px solid rgba(0, 0, 0, 0.1);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04), inset 0 1px 0 #FFFFFF;
    }

    .apple-eyebrow svg {
        width: 17px;
        height: 17px;
        stroke: #000000;
        stroke-width: 2;
        fill: none;
    }

    /* Section Title + Large Glossy Black Icon Badge */
    .apple-section-title {
        display: flex;
        align-items: center;
        gap: 13px;
        font-size: 1.14rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: #1D1D1F;
        margin-top: 0.75rem;
        margin-bottom: 0.8rem;
    }

    .apple-icon-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 42px;
        height: 42px;
        border-radius: 12px;
        background: linear-gradient(180deg, #2C2C2E 0%, #000000 100%);
        box-shadow:
            0 5px 12px rgba(0, 0, 0, 0.16),
            inset 0 1px 0 rgba(255, 255, 255, 0.28);
        flex-shrink: 0;
    }

    .apple-icon-badge svg {
        width: 22px;
        height: 22px;
        stroke: #FFFFFF;
        stroke-width: 1.9;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
    }

    /* Field & Control Label dengan Ikon */
    .apple-field-label {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.86rem;
        font-weight: 600;
        color: #1D1D1F;
        margin-bottom: 0.35rem;
    }

    .apple-field-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        border-radius: 7px;
        background: #F2F2F7;
        border: 1px solid rgba(0, 0, 0, 0.08);
        flex-shrink: 0;
    }

    .apple-field-icon svg {
        width: 15px;
        height: 15px;
        stroke: #000000;
        stroke-width: 2;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
    }

    /* Caption dengan Ikon */
    .apple-icon-caption {
        display: flex;
        align-items: center;
        gap: 8px;
        color: #6E6E73;
        font-size: 0.84rem;
        margin-top: 0.35rem;
        margin-bottom: 0.85rem;
    }

    .apple-caption-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }

    .apple-caption-icon svg {
        width: 18px;
        height: 18px;
        stroke: #1D1D1F;
        stroke-width: 1.9;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
    }

    /* ===================================================================
       [RENCANA 1] KPI CARDS - Glossy White + Large Black Primary Icon
       =================================================================== */
    .apple-kpi-card {
        position: relative;
        overflow: hidden;
        background: linear-gradient(165deg, #FFFFFF 0%, #F7F7FA 100%);
        border: 1px solid rgba(0, 0, 0, 0.08);
        border-top: 1px solid #FFFFFF;
        border-radius: 20px;
        padding: 1.15rem 1.15rem;
        box-shadow:
            0 10px 26px rgba(0, 0, 0, 0.045),
            0 2px 6px rgba(0, 0, 0, 0.03),
            inset 0 1px 0 #FFFFFF;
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
        border-color: rgba(0, 0, 0, 0.2);
        box-shadow:
            0 14px 32px rgba(0, 0, 0, 0.08),
            0 3px 8px rgba(0, 0, 0, 0.04);
    }

    .apple-kpi-top {
        display: flex;
        align-items: center;
        gap: 11px;
        margin-bottom: 0.7rem;
    }

    .apple-kpi-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border-radius: 12px;
        background: linear-gradient(180deg, #2C2C2E 0%, #000000 100%);
        box-shadow:
            0 5px 12px rgba(0, 0, 0, 0.16),
            inset 0 1px 0 rgba(255, 255, 255, 0.26);
        flex-shrink: 0;
    }

    .apple-kpi-icon svg {
        width: 22px;
        height: 22px;
        stroke: #FFFFFF;
        stroke-width: 1.95;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
    }

    .apple-kpi-label {
        font-size: 0.76rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #6E6E73;
        line-height: 1.25;
    }

    .apple-kpi-value {
        font-size: 1.68rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        font-variant-numeric: tabular-nums;
        line-height: 1.15;
    }

    /* ===================================================================
       [RENCANA 2] FILTER PANEL & INPUTS - Crisp White + Black Focus
       =================================================================== */
    .st-key-filter_panel {
        background: linear-gradient(180deg, #FFFFFF 0%, #F9F9FB 100%);
        border: 1px solid rgba(0, 0, 0, 0.08);
        border-radius: 22px;
        padding: 1.15rem 1.4rem 1.35rem 1.4rem;
        margin-top: 0.65rem;
        margin-bottom: 1.35rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.035);
    }

    [data-baseweb="select"] > div,
    [data-baseweb="input"] > div,
    input {
        background: #FFFFFF !important;
        color: #1D1D1F !important;
        border: 1px solid #D2D2D7 !important;
        border-radius: 12px !important;
        transition: all 0.2s ease;
    }

    [data-baseweb="select"]:focus-within > div,
    [data-baseweb="input"]:focus-within {
        border-color: #000000 !important;
        box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.08) !important;
    }

    [data-testid="stDateInput"] input,
    [data-testid="stNumberInput"] input,
    [data-baseweb="select"] input,
    [data-baseweb="select"] [class*="singleValue"],
    [data-baseweb="select"] div[value] {
        color: #1D1D1F !important;
        -webkit-text-fill-color: #1D1D1F !important;
        background: #FFFFFF !important;
    }

    [data-baseweb="select"] * {
        color: #1D1D1F;
    }

    [data-testid="stDateInput"] input::placeholder {
        color: #8E8E93 !important;
        -webkit-text-fill-color: #8E8E93 !important;
    }

    /* Popup Kalender & Dropdown Menu */
    [data-baseweb="popover"],
    [data-baseweb="popover"] > div {
        background: #FFFFFF !important;
        border: 1px solid rgba(0, 0, 0, 0.1) !important;
        border-radius: 14px !important;
        box-shadow: 0 16px 36px rgba(0, 0, 0, 0.12) !important;
    }

    [data-baseweb="popover"] [data-baseweb="calendar"],
    [data-baseweb="popover"] [data-baseweb="calendar"] *,
    [data-baseweb="popover"] ul,
    [data-baseweb="popover"] li,
    [data-baseweb="popover"] [role="option"] {
        background-color: #FFFFFF !important;
        color: #1D1D1F !important;
    }

    [data-baseweb="calendar"] [aria-selected="true"],
    [data-baseweb="calendar"] [aria-selected="true"] * {
        background-color: #000000 !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        border-radius: 8px;
    }

    [data-baseweb="popover"] [role="option"]:hover,
    [data-baseweb="popover"] li:hover {
        background-color: #F2F2F7 !important;
        border-radius: 8px;
    }

    /* Checkbox & Radio: Primer Hitam */
    label[data-baseweb="checkbox"]:has(input:checked) > span:first-child,
    label[data-baseweb="radio"]:has(input:checked) > div:first-child {
        background-color: #000000 !important;
        border-color: #000000 !important;
    }

    /* ===================================================================
       TABS - Apple Floating Pill + Large Vector Icons (via CSS Mask)
       =================================================================== */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: #F5F5F7;
        padding: 6px;
        border-radius: 999px;
        border: 1px solid rgba(0, 0, 0, 0.07);
        width: fit-content;
        margin-bottom: 1.2rem;
    }

    .stTabs [data-baseweb="tab-highlight"],
    .stTabs [data-baseweb="tab-border"] {
        display: none !important;
    }

    .stTabs [data-baseweb="tab"] {
        display: inline-flex !important;
        align-items: center !important;
        gap: 9px !important;
        border-radius: 999px !important;
        padding: 0.55rem 1.35rem !important;
        background: transparent !important;
        border: none !important;
        color: #6E6E73 !important;
        transition: all 0.22s cubic-bezier(0.25, 1, 0.5, 1);
    }

    .stTabs [data-baseweb="tab"]::before {
        content: "";
        display: inline-block;
        width: 20px;
        height: 20px;
        background-color: currentColor;
        -webkit-mask-size: contain;
        mask-size: contain;
        -webkit-mask-repeat: no-repeat;
        mask-repeat: no-repeat;
        -webkit-mask-position: center;
        mask-position: center;
        flex-shrink: 0;
    }

    /* Tab 1: Tren Temporal */
    .stTabs [data-baseweb="tab"]:nth-child(1)::before {
        -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='22 7 13.5 15.5 8.5 10.5 2 17'/%3E%3Cpolyline points='16 7 22 7 22 13'/%3E%3C/svg%3E");
        mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='22 7 13.5 15.5 8.5 10.5 2 17'/%3E%3Cpolyline points='16 7 22 7 22 13'/%3E%3C/svg%3E");
    }

    /* Tab 2: Distribusi & Anomali */
    .stTabs [data-baseweb="tab"]:nth-child(2)::before {
        -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21.21 15.89A10 10 0 1 1 8 2.83'/%3E%3Cpath d='M22 12A10 10 0 0 0 12 2v10z'/%3E%3C/svg%3E");
        mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21.21 15.89A10 10 0 1 1 8 2.83'/%3E%3Cpath d='M22 12A10 10 0 0 0 12 2v10z'/%3E%3C/svg%3E");
    }

    /* Tab 3: Peta Wilayah */
    .stTabs [data-baseweb="tab"]:nth-child(3)::before {
        -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/%3E%3Ccircle cx='12' cy='10' r='3'/%3E%3C/svg%3E");
        mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/%3E%3Ccircle cx='12' cy='10' r='3'/%3E%3C/svg%3E");
    }

    /* Tab 4: Tabel Data */
    .stTabs [data-baseweb="tab"]:nth-child(4)::before {
        -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='3' width='18' height='18' rx='2'/%3E%3Cline x1='3' y1='9' x2='21' y2='9'/%3E%3Cline x1='3' y1='15' x2='21' y2='15'/%3E%3Cline x1='9' y1='9' x2='9' y2='21'/%3E%3C/svg%3E");
        mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='3' width='18' height='18' rx='2'/%3E%3Cline x1='3' y1='9' x2='21' y2='9'/%3E%3Cline x1='3' y1='15' x2='21' y2='15'/%3E%3Cline x1='9' y1='9' x2='9' y2='21'/%3E%3C/svg%3E");
    }

    .stTabs [data-baseweb="tab"] p {
        color: #6E6E73 !important;
        font-weight: 500;
        font-size: 0.92rem;
    }

    .stTabs [data-baseweb="tab"]:hover {
        color: #000000 !important;
    }

    .stTabs [data-baseweb="tab"]:hover p {
        color: #000000 !important;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(180deg, #2C2C2E 0%, #000000 100%) !important;
        color: #FFFFFF !important;
        box-shadow:
            0 4px 12px rgba(0, 0, 0, 0.2),
            inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
    }

    .stTabs [aria-selected="true"] p {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }

    /* ===================================================================
       CHART CARDS, DATAFRAMES & EXPANDERS - Glossy White Enclosures
       =================================================================== */
    [data-testid="stPlotlyChart"] {
        background: linear-gradient(180deg, #FFFFFF 0%, #FAFAFC 100%);
        border: 1px solid rgba(0, 0, 0, 0.08);
        border-radius: 20px;
        padding: 14px 16px 8px 16px;
        box-shadow: 0 10px 28px rgba(0, 0, 0, 0.04), 0 1px 3px rgba(0, 0, 0, 0.03);
        margin-bottom: 0.45rem;
    }

    [data-testid="stDataFrame"] {
        background: #FFFFFF;
        border: 1px solid rgba(0, 0, 0, 0.09);
        border-radius: 16px;
        overflow: hidden;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.035);
    }

    [data-testid="stExpander"] {
        background: linear-gradient(180deg, #FFFFFF 0%, #FAFAFC 100%) !important;
        border: 1px solid rgba(0, 0, 0, 0.09) !important;
        border-radius: 18px !important;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.03);
        margin-top: 0.6rem;
    }

    [data-testid="stExpander"] summary {
        display: flex !important;
        align-items: center !important;
        gap: 10px !important;
        font-weight: 600 !important;
        color: #1D1D1F !important;
    }

    [data-testid="stExpander"] summary::before {
        content: "";
        display: inline-block;
        width: 22px;
        height: 22px;
        background-color: #000000;
        -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/%3E%3Cline x1='12' y1='9' x2='12' y2='13'/%3E%3Cline x1='12' y1='17' x2='12.01' y2='17'/%3E%3C/svg%3E");
        mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/%3E%3Cline x1='12' y1='9' x2='12' y2='13'/%3E%3Cline x1='12' y1='17' x2='12.01' y2='17'/%3E%3C/svg%3E");
        -webkit-mask-size: contain;
        mask-size: contain;
        -webkit-mask-repeat: no-repeat;
        mask-repeat: no-repeat;
        flex-shrink: 0;
    }

    hr {
        border-color: rgba(0, 0, 0, 0.08) !important;
    }

    .apple-footer {
        display: flex;
        align-items: center;
        gap: 10px;
        color: #6E6E73;
        font-size: 0.85rem;
    }

    .apple-footer svg {
        width: 20px;
        height: 20px;
        stroke: #000000;
        stroke-width: 1.9;
        fill: none;
        flex-shrink: 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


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
    """Gaya grafik seragam Apple Light Monochrome. x / y = judul sumbu, legend = judul legend."""
    hitam = "#1D1D1F"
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
            bgcolor="#1D1D1F",
            bordercolor="#000000",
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
        gridcolor="#F2F2F7",
        zerolinecolor="#E5E5EA",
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
    f'<div class="apple-eyebrow">{ICONS["building"]}<span>Los Angeles Civic Intelligence • 2024</span></div>',
    unsafe_allow_html=True,
)
st.markdown(
    f"""
    <div class="apple-hero">
        <div class="apple-hero-icon">{ICONS["landmark"]}</div>
        <div>
            <div class="apple-hero-title">LA 311 Public Service Analytics</div>
            <p class="apple-hero-subtitle">
                {ICONS["compass"]}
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

with st.container(key="filter_panel"):
    section_header("sliders", "Filter Data")
    fc1, fc2, fc3, fc4 = st.columns([1.3, 1, 1, 1])
    with fc1:
        field_label("calendar", "Periode Tanggal")
        slot_tgl = st.container()
        semua_tanggal = st.checkbox("Semua tanggal", value=True)
        with slot_tgl:
            tgl = st.date_input(
                "Rentang tanggal",
                value=(tmin, tmax),
                min_value=tmin,
                max_value=tmax,
                disabled=semua_tanggal,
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
        field_label("map_pin", "Wilayah (Neighborhood Council)")
        wilayah = st.selectbox(
            "Wilayah (Neighborhood Council)",
            ["Semua"] + opsi("query_opsi_wilayah")["wilayah"].to_list(),
            label_visibility="collapsed",
        )
    with fc4:
        field_label("check_square", "Status Laporan")
        status = st.selectbox(
            "Status",
            ["Semua"] + opsi("query_opsi_status")["status_group"].to_list(),
            label_visibility="collapsed",
        )

if semua_tanggal:
    mulai, akhir = None, None  # tanpa filter tanggal
elif isinstance(tgl, (tuple, list)) and len(tgl) == 2:
    mulai, akhir = tgl
else:
    st.info("Pilih tanggal akhir pada filter rentang tanggal.")
    st.stop()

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
        render_kpi_card("layers", "Total Laporan", f"{k['total_laporan']:,}", "#000000")
    with c2:
        render_kpi_card(
            "check_circle", "Laporan Selesai", f"{k['laporan_selesai']:,}", "#16A34A"
        )
    with c3:
        render_kpi_card(
            "clock", "Laporan Terbuka", f"{k['laporan_terbuka']:,}", "#D97706"
        )
    with c4:
        render_kpi_card(
            "x_circle", "Dibatalkan", f"{k['laporan_dibatalkan']:,}", "#DC2626"
        )
    with c5:
        render_kpi_card(
            "arrow_up_right", "Dialihkan", f"{k['laporan_dialihkan']:,}", "#EA580C"
        )
    with c6:
        render_kpi_card(
            "gauge",
            "Completion Rate",
            f"{rate:.1f}%" if rate is not None else "-",
            "#16A34A",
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
    section_header("trending_up", "Laporan per bulan")

    def fig_bulanan(d):
        fig = px.line(
            d,
            x="bulan",
            y="total_laporan",
            markers=True,
            color_discrete_sequence=[PRIMARY_BLACK],
        )
        fig.update_traces(
            line=dict(width=2.6, color="#000000"),
            marker=dict(
                size=7, color="#000000", line=dict(width=1.8, color="#FFFFFF")
            ),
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

    section_header("bar_chart", "Laporan masuk vs selesai")

    def fig_masuk_selesai(d):
        fig = go.Figure()
        fig.add_bar(
            x=d["bulan"], y=d["masuk"], name="Masuk", marker_color="#1D1D1F"
        )
        fig.add_bar(
            x=d["bulan"], y=d["selesai"], name="Selesai", marker_color="#AEAEB2"
        )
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
            line=dict(color="#D1D1D6", width=1),
        )
        fig.add_scatter(
            x=d["tanggal"],
            y=d["ma_7"],
            mode="lines",
            name="MA 7 hari",
            line=dict(color="#636366", width=2.2),
        )
        fig.add_scatter(
            x=d["tanggal"],
            y=d["ma_30"],
            mode="lines",
            name="MA 30 hari",
            line=dict(color="#000000", width=2.8),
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
        lambda d: px.bar(
            d, x="hari", y="total_laporan", color_discrete_sequence=[OBSIDIAN]
        ),
        tinggi=360,
        x="Hari",
        y="Jumlah laporan",
    )

# ---------------------------------------------------------------------------
# [RENCANA 4] Tab 2 - Distribusi & anomali (1 kolom tersusun ke bawah)
# ---------------------------------------------------------------------------
with tab2:
    section_header("map_pin", "10 jalan dengan laporan terbanyak")
    tampil(
        run("query_top_10_jalan", f),
        lambda d: px.bar(
            d.sort_values("total_laporan"),
            x="total_laporan",
            y="nama_jalan",
            orientation="h",
            color_discrete_sequence=[OBSIDIAN],
        ),
        tinggi=380,
        x="Jumlah laporan",
        y="Nama jalan",
    )

    section_header("pie_chart", "Distribusi kategori")

    def fig_donut(d):
        fig = px.pie(
            d,
            names="kategori",
            values="total_laporan",
            hole=0.58,
            color_discrete_sequence=MONOCHROME,
            color_discrete_map={"Others": "#E5E5EA"},
        )
        fig.update_traces(
            marker=dict(line=dict(color="#FFFFFF", width=2)),
        )
        return fig

    tampil(
        run("query_kategori_donut", f),
        fig_donut,
        tinggi=380,
        legend="Kategori",
    )

    section_header("stacked_bar", "Kategori berdasarkan status")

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
            color_continuous_scale=["#E5E5EA", "#636366", "#000000"],
        )
        fig.update_traces(marker=dict(line=dict(width=1.5, color="#FFFFFF")))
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
            color_discrete_sequence=[OBSIDIAN],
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
# [RENCANA 5] Tab 3 - Peta (Apple Maps Light Mode Style, 1 kolom ke bawah)
# ---------------------------------------------------------------------------
PETA = dict(
    center=dict(lat=34.05, lon=-118.25), zoom=8.8, map_style="carto-positron"
)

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
                    marker=dict(size=9, color="#000000"),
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
            map=dict(
                style=PETA["map_style"], center=PETA["center"], zoom=PETA["zoom"]
            )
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
            color_discrete_sequence=[OBSIDIAN],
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
        field_label("file_text", "Halaman")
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
st.markdown(
    f'<div class="apple-footer">{ICONS["database"]}<span>Sumber data: LA 311 Service Requests 2024 (Hugging Face, GPL-3.0).</span></div>',
    unsafe_allow_html=True,
)