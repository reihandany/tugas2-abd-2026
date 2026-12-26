"""LA 311 Public Service Analytics - dashboard Streamlit (Apple Light, Blue & White, Glossy).

Struktur mengikuti Bagian 5 proposal:
    [RENCANA 1] KPI header (Bento: 1 Hero + 5 Compact)   [RENCANA 2] Filter (di bawah KPI)
    [RENCANA 3] Tab 1 Tren                                [RENCANA 4] Tab 2 Distribusi & Anomali
    [RENCANA 5] Tab 3 Peta                                [FITUR BARU] Tab 4 Klasifikasi
    [RENCANA 6] Tab 5 Tabel detail

Semua data diambil dari src/queries.py (DuckDB -> Polars).
Jalankan: streamlit run app.py

Versi ini menambahkan UX loading & insight otomatis:
- Loading screen saat koneksi pertama ke Hugging Face (DuckDB + opsi filter)
- Pre-render skeleton shimmer untuk seluruh grafik, peta, tabel, dan insight agar bisa langsung di-scroll
- Kotak insight dinamis di bawah setiap grafik sesuai filter aktif
"""

from __future__ import annotations

import html
import math
from datetime import date, time
from urllib.parse import quote

import pandas as pd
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
# Tema: palet biru & putih tunggal (satu sumber kebenaran untuk seluruh UI)
# ---------------------------------------------------------------------------
PRIMARY_BLUE = "#0066CC"     # aksen utama: garis, titik, badge, tombol aktif
DEEP_BLUE = "#004999"        # biru tua untuk gradasi & kontras tinggi
ROYAL_BLUE = "#1D4ED8"
SKY_BLUE = "#3B82F6"
SOFT_BLUE = "#60A5FA"
ICE_BLUE = "#93C5FD"
PALE_BLUE = "#DBEAFE"
MIST_BLUE = "#EFF6FF"

OBSIDIAN = "#0F172A"         # teks utama
MUTED_SLATE = "#526071"      # teks sekunder / label
BORDER_GRAY = "#CBD5E1"
PRIMARY_BLACK = PRIMARY_BLUE

# Donut: skala biru bertahap dengan kontras jelas
MONOCHROME = [DEEP_BLUE, PRIMARY_BLUE, SKY_BLUE, SOFT_BLUE, ICE_BLUE]

# Status laporan: tiap level berbeda jelas dalam spektrum biru/semantik
STATUS_COLORS = {
    "Closed": "#16A34A",
    "Open": "#D97706",
    "Referred Out": "#1D4ED8",
    "Cancelled": "#DC2626",
    "Lainnya": "#64748B",
}

# Warna titik peta per status (semantik, hanya dipakai di peta)
STATUS_MAP_COLORS = {
    "Closed": "#16A34A",
    "Open": "#D97706",
    "Cancelled": "#DC2626",
    "Referred Out": "#EA580C",
    "Lainnya": "#64748B",
}

# Warna angka KPI: total biru primer, status memakai warna semantik
KPI_VALUE_COLORS = {
    "total": PRIMARY_BLUE,
    "selesai": "#16A34A",
    "terbuka": "#D97706",
    "batal": "#DC2626",
    "alih": "#EA580C",
    "rate": "#16A34A",
}

# State filter aktif untuk membentuk judul lengkap pada setiap grafik
ACTIVE_FILTERS: q.Filters | None = None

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
    "rotate-ccw": "<polyline points='1 4 1 10 7 10'/><path d='M3.51 15a9 9 0 1 0 2.13-9.36L1 10'/>",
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
    "cpu": "<rect x='4' y='4' width='16' height='16' rx='2'/><rect x='9' y='9' width='6' height='6'/><line x1='9' y1='1' x2='9' y2='4'/><line x1='15' y1='1' x2='15' y2='4'/><line x1='9' y1='20' x2='9' y2='23'/><line x1='15' y1='20' x2='15' y2='23'/><line x1='20' y1='9' x2='23' y2='9'/><line x1='20' y1='14' x2='23' y2='14'/><line x1='1' y1='9' x2='4' y2='9'/><line x1='1' y1='14' x2='4' y2='14'/>",
}

TAB_ICONS = ["trending-up", "pie-chart", "map-pin", "cpu", "table"]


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
    css += _mask_rule('.st-key-btn_reset_filter button::before', "rotate-ccw")
    return css


# ---------------------------------------------------------------------------
# Helper UI
# ---------------------------------------------------------------------------
def section_header(icon_name: str, title: str):
    """Subheader dengan badge biru glossy + ikon putih."""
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
    """Label kontrol/filter dengan badge ikon biru."""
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
    """Caption keterangan dengan ikon vektor biru."""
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


def render_insight(html_text: str):
    """Tampilkan kotak insight dinamis di bawah grafik."""
    st.markdown(
        f"""
        <div class="apple-insight-box">
            <span class="apple-insight-icon">
                <span class="apple-svg-icon icon-info"></span>
            </span>
            <div><strong>Insight:</strong> {html_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero_kpi_card(
    icon_name: str,
    label: str,
    value: str,
    subtitle: str,
):
    """Kartu KPI Hero besar (biru glossy)."""
    st.markdown(
        f"""
        <div class="apple-kpi-hero">
            <div>
                <div class="apple-kpi-hero-header">
                    <div class="apple-kpi-hero-icon">
                        <span class="apple-svg-icon icon-{icon_name}"></span>
                    </div>
                </div>
                <div class="apple-kpi-hero-label">{label}</div>
                <div class="apple-kpi-hero-value">{value}</div>
                <div class="apple-kpi-hero-sub">{subtitle}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_mini_kpi_card(
    icon_name: str,
    label: str,
    value: str,
    value_color: str = PRIMARY_BLUE,
    meta: str = "",
    progress_pct: float | None = None,
):
    """Kartu KPI sekunder ringkas (putih glossy) dengan sub-info atau progress bar."""
    bottom_html = ""
    if progress_pct is not None:
        clamped = max(0.0, min(100.0, progress_pct))
        bottom_html = f"""
        <div class="apple-kpi-mini-progress-wrap">
            <div class="apple-kpi-mini-progress-track">
                <div class="apple-kpi-mini-progress-fill" style="width: {clamped:.1f}%;"></div>
            </div>
            <span class="apple-kpi-mini-meta">{meta}</span>
        </div>
        """
    elif meta:
        bottom_html = f'<div class="apple-kpi-mini-meta">{meta}</div>'

    st.markdown(
        f"""
        <div class="apple-kpi-mini">
            <div class="apple-kpi-mini-top">
                <span class="apple-kpi-mini-icon">
                    <span class="apple-svg-icon icon-{icon_name}"></span>
                </span>
                <span class="apple-kpi-mini-label">{label}</span>
            </div>
            <div class="apple-kpi-mini-value" style="color: {value_color};">{value}</div>
            {bottom_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def build_chart_title(base_title: str, filters: q.Filters | None) -> tuple[str, int]:
    """Gabungkan judul grafik + kalimat konteks filter menjadi title lengkap rata tengah."""
    judul_utama = f"<b style='color:{OBSIDIAN};'>{html.escape(base_title)}</b>"
    if filters is None:
        return f"{judul_utama} sepanjang tahun 2024", 44

    # Susun frasa periode waktu
    if filters.start_date and filters.end_date:
        tgl_str = (
            f"{filters.start_date.strftime('%d/%m/%Y')} – "
            f"{filters.end_date.strftime('%d/%m/%Y')}"
        )
        waktu_html = f"periode <b style='color:{PRIMARY_BLUE};'>{tgl_str}</b>"
        waktu_polos = f"periode {tgl_str}"
    elif filters.start_date:
        tgl_str = filters.start_date.strftime("%d/%m/%Y")
        waktu_html = f"mulai <b style='color:{PRIMARY_BLUE};'>{tgl_str}</b>"
        waktu_polos = f"mulai {tgl_str}"
    elif filters.end_date:
        tgl_str = filters.end_date.strftime("%d/%m/%Y")
        waktu_html = f"hingga <b style='color:{PRIMARY_BLUE};'>{tgl_str}</b>"
        waktu_polos = f"hingga {tgl_str}"
    else:
        waktu_html = "sepanjang tahun 2024"
        waktu_polos = "sepanjang tahun 2024"

    # Cek apakah ada filter kategori, status, atau lokasi
    klausa_detail_html: list[str] = []
    klausa_detail_polos: list[str] = []

    if filters.request_type:
        klausa_detail_html.append(
            f"pengaduan <b style='color:{PRIMARY_BLUE};'>{html.escape(filters.request_type)}</b>"
        )
        klausa_detail_polos.append(f"pengaduan {filters.request_type}")

    if filters.status_group:
        awalan = "berstatus" if filters.request_type else "pengaduan berstatus"
        klausa_detail_html.append(
            f"{awalan} <b style='color:{PRIMARY_BLUE};'>{html.escape(filters.status_group)}</b>"
        )
        klausa_detail_polos.append(f"{awalan} {filters.status_group}")

    if filters.nc_name:
        klausa_detail_html.append(
            f"di <b style='color:{PRIMARY_BLUE};'>{html.escape(filters.nc_name)}, LA</b>"
        )
        klausa_detail_polos.append(f"di {filters.nc_name}, LA")

    if not klausa_detail_html:
        return f"{judul_utama} {waktu_html}", 44

    subjudul_html = f"{' '.join(klausa_detail_html)} {waktu_html}"
    subjudul_polos = f"{' '.join(klausa_detail_polos)} {waktu_polos}"

    if len(base_title) + len(subjudul_polos) <= 72:
        return f"{judul_utama} — {subjudul_html}", 44

    subjudul_baris_2 = subjudul_html[0].upper() + subjudul_html[1:]
    return (
        f"{judul_utama}<br>"
        f"<span style='font-size:11.5px; color:{MUTED_SLATE};'>{subjudul_baris_2}</span>",
        62,
    )


# ---------------------------------------------------------------------------
# Skeleton & loading (HTML satu baris agar aman dari parser markdown)
# ---------------------------------------------------------------------------
_SK_BAR_HEIGHTS = (42, 68, 54, 82, 60, 90, 48, 74, 64, 86, 56, 70)


def skeleton_chart_html(tinggi: int = 360) -> str:
    """Placeholder kartu grafik: judul + deretan batang bergerak (shimmer)."""
    bars = "".join(
        f'<span class="sk sk-bar" style="height:{h}%"></span>'
        for h in _SK_BAR_HEIGHTS
    )
    return (
        f'<div class="sk-card" style="height:{tinggi + 22}px">'
        '<div class="sk sk-title"></div>'
        f'<div class="sk-bars">{bars}</div>'
        "</div>"
    )


def skeleton_map_html(tinggi: int = 520) -> str:
    """Placeholder peta: kartu besar dengan titik-titik samar."""
    return (
        f'<div class="sk-card" style="height:{tinggi + 22}px">'
        '<div class="sk sk-title"></div>'
        '<div class="sk sk-map"><span class="sk-map-pulse"></span></div>'
        "</div>"
    )


def skeleton_table_html(tinggi: int = 420, baris: int = 9) -> str:
    """Placeholder tabel: baris header + baris-baris isi."""
    rows = "".join(
        '<div class="sk-row"><span class="sk sk-cell sk-w1"></span>'
        '<span class="sk sk-cell sk-w2"></span><span class="sk sk-cell sk-w3"></span>'
        '<span class="sk sk-cell sk-w2"></span></div>'
        for _ in range(baris)
    )
    return (
        f'<div class="sk-card sk-table" style="min-height:{tinggi}px">'
        '<div class="sk sk-title"></div>'
        f"{rows}</div>"
    )


def skeleton_insight_html() -> str:
    """Placeholder kotak insight di bawah grafik."""
    return '<div class="sk sk-insight"></div>'


def siapkan_slot_grafik(icon_name: str, title: str, jenis: str = "chart", tinggi: int = 360):
    """Render judul + skeleton grafik + skeleton insight langsung agar bisa di-scroll."""
    section_header(icon_name, title)
    ph_chart = st.empty()
    ph_insight = st.empty()

    if jenis == "map":
        ph_chart.markdown(skeleton_map_html(tinggi), unsafe_allow_html=True)
    elif jenis == "table":
        ph_chart.markdown(skeleton_table_html(tinggi), unsafe_allow_html=True)
    else:
        ph_chart.markdown(skeleton_chart_html(tinggi), unsafe_allow_html=True)

    ph_insight.markdown(skeleton_insight_html(), unsafe_allow_html=True)
    return ph_chart, ph_insight


def skeleton_kpi_html() -> str:
    """Placeholder KPI bento: 1 hero + 5 kartu kecil, ukuran sama dengan aslinya."""
    mini = (
        '<div class="sk-kpi-mini"><div class="sk-kpi-mini-top">'
        '<span class="sk sk-kpi-icon"></span><span class="sk sk-line sk-w2"></span></div>'
        '<span class="sk sk-line sk-kpi-val"></span>'
        '<span class="sk sk-line sk-w3"></span></div>'
    )
    return (
        '<div class="sk-kpi-grid">'
        '<div class="sk-kpi-hero"><div class="sk-kpi-hero-top">'
        '<span class="sk-hero-ico"></span></div>'
        '<div><span class="sk-hero-line sk-hero-l1"></span>'
        '<span class="sk-hero-line sk-hero-l2"></span>'
        '<span class="sk-hero-line sk-hero-l3"></span></div></div>'
        f'<div class="sk-kpi-right">{mini * 5}</div>'
        "</div>"
    )


def loader_html(judul: str, keterangan: str) -> str:
    """Loading screen koneksi pertama ke Hugging Face."""
    return (
        '<div class="boot-loader">'
        '<div class="boot-ring"><span class="apple-svg-icon icon-database"></span></div>'
        '<div class="boot-text">'
        f'<div class="boot-title">{html.escape(judul)}</div>'
        f'<div class="boot-sub">{html.escape(keterangan)}</div>'
        '<div class="boot-track"><span class="boot-fill"></span></div>'
        "</div></div>"
    )


# Jenis & tinggi skeleton per query. None = tanpa skeleton (query cepat/kecil).
SKELETON_PER_QUERY: dict[str, tuple[str, int] | None] = {
    "query_kpi": None,
    "query_jumlah_baris": None,
    "query_peta_sampel": ("map", 520),
    "query_tabel_detail": ("table", 420),
    "query_hotspot": ("table", 420),
    "query_top_10_jalan": ("chart", 380),
    "query_kategori_donut": ("chart", 380),
    "query_kategori_status": ("chart", 400),
    "query_kategori_per_jalan": ("chart", 420),
    "query_durasi_per_kategori": ("chart", 400),
    "query_durasi_per_owner": ("chart", 400),
    "query_distribusi_wilayah": ("chart", 420),
}


def _skeleton_untuk(nama: str) -> str | None:
    jenis, tinggi = SKELETON_PER_QUERY.get(nama, ("chart", 360)) or (None, 0)
    if jenis == "map":
        return skeleton_map_html(tinggi)
    if jenis == "table":
        return skeleton_table_html(tinggi)
    if jenis == "chart":
        return skeleton_chart_html(tinggi)
    return None


BASE_CSS = """
<style>
:root {
    color-scheme: light;
    --primary: #0066CC;
    --primary-deep: #004999;
    --obsidian: #0F172A;
    --muted: #526071;
    --line: rgba(0, 102, 204, 0.14);
    --line-strong: rgba(0, 102, 204, 0.28);
    --badge: linear-gradient(180deg, #1A84FF 0%, #005BB5 100%);
    --card: linear-gradient(180deg, #FFFFFF 0%, #F7FAFF 100%);
    --shadow-sm: 0 4px 14px rgba(0, 82, 204, 0.06);
    --shadow-md: 0 10px 28px rgba(0, 82, 204, 0.08);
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
    background: rgba(255, 255, 255, 0.88) !important;
    backdrop-filter: blur(20px) saturate(180%);
    -webkit-backdrop-filter: blur(20px) saturate(180%);
    border-bottom: 1px solid var(--line);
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
    margin-top: 0.7rem;
    margin-bottom: 12px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--primary);
    background: linear-gradient(180deg, #FFFFFF 0%, #EFF6FF 100%);
    border: 1px solid var(--line-strong);
    box-shadow: 0 2px 8px rgba(0, 102, 204, 0.07), inset 0 1px 0 #FFFFFF;
}
.apple-eyebrow .apple-svg-icon { width: 18px; height: 18px; color: var(--primary); }

.apple-hero {
    display: flex;
    align-items: center;
    gap: 18px;
    margin: 2rem 0 1.3rem 0;
}
.apple-hero-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 62px;
    height: 62px;
    border-radius: 18px;
    background: var(--badge);
    box-shadow: 0 10px 24px rgba(0, 102, 204, 0.26), inset 0 1px 0 rgba(255, 255, 255, 0.35);
    flex-shrink: 0;
}
.apple-hero-icon .apple-svg-icon { width: 32px; height: 32px; color: #FFFFFF; }
.apple-hero-title {
    font-weight: 700;
    letter-spacing: -0.035em;
    font-size: 2.38rem;
    line-height: 1.1;
    background: linear-gradient(180deg, #004999 0%, #0066CC 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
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
.apple-hero-subtitle .apple-svg-icon { width: 18px; height: 18px; color: var(--primary); }

/* ---------- Judul seksi, label, caption ---------- */
.apple-section-title {
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 1.15rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--obsidian);
    margin: 1.25rem 0 0.9rem 0;
}
.st-key-filter_panel .apple-section-title {
    margin-top: 0.2rem;
}
.apple-icon-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 44px;
    height: 44px;
    border-radius: 13px;
    background: var(--badge);
    box-shadow: 0 5px 14px rgba(0, 102, 204, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.32);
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
    box-shadow: 0 3px 8px rgba(0, 102, 204, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.28);
    flex-shrink: 0;
}
.apple-field-icon .apple-svg-icon { width: 17px; height: 17px; color: #FFFFFF; }

.apple-icon-caption {
    display: flex;
    align-items: center;
    gap: 9px;
    color: var(--muted);
    font-size: 0.85rem;
    margin: -0.55rem 0 1.45rem 0;
}
.apple-caption-icon { display: inline-flex; align-items: center; flex-shrink: 0; }
.apple-caption-icon .apple-svg-icon { width: 20px; height: 20px; color: var(--primary); }

/* ---------- Kartu insight otomatis di bawah grafik ---------- */
.apple-insight-box {
    display: flex;
    align-items: flex-start;
    gap: 11px;
    background: linear-gradient(180deg, #F8FBFF 0%, #EFF6FF 100%);
    border: 1px solid var(--line-strong);
    border-left: 4px solid var(--primary);
    border-radius: 14px;
    padding: 0.78rem 1rem;
    margin: -0.65rem 0 1.55rem 0;
    box-shadow: 0 3px 10px rgba(0, 102, 204, 0.05);
    font-size: 0.88rem;
    line-height: 1.48;
    color: var(--obsidian);
}
.apple-insight-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 7px;
    background: var(--badge);
    flex-shrink: 0;
    margin-top: 1px;
}
.apple-insight-icon .apple-svg-icon {
    width: 14px;
    height: 14px;
    color: #FFFFFF;
}
.apple-insight-box b {
    color: var(--primary-deep);
}

/* ---------- [RENCANA 1] KPI BENTO: 1 HERO BESAR + 5 COMPACT KECIL ---------- */
.apple-kpi-hero {
    position: relative;
    overflow: hidden;
    min-height: 248px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: linear-gradient(145deg, #0A74DA 0%, #004999 100%);
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 22px;
    padding: 1.35rem 1.45rem;
    color: #FFFFFF;
    box-shadow:
        0 16px 34px rgba(0, 102, 204, 0.24),
        0 4px 12px rgba(0, 73, 153, 0.14),
        inset 0 1px 0 rgba(255, 255, 255, 0.38);
    transition: transform 0.22s cubic-bezier(0.25, 1, 0.5, 1), box-shadow 0.22s ease;
}
.apple-kpi-hero::before {
    content: "";
    position: absolute;
    top: -40%;
    right: -20%;
    width: 110%;
    height: 110%;
    background: radial-gradient(circle at top right, rgba(255, 255, 255, 0.24) 0%, transparent 65%);
    pointer-events: none;
}
.apple-kpi-hero:hover {
    transform: translateY(-2px);
    box-shadow:
        0 20px 40px rgba(0, 102, 204, 0.30),
        0 6px 14px rgba(0, 73, 153, 0.18),
        inset 0 1px 0 rgba(255, 255, 255, 0.45);
}
.apple-kpi-hero-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1rem;
    position: relative;
}
.apple-kpi-hero-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 50px;
    height: 50px;
    border-radius: 15px;
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.3);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
}
.apple-kpi-hero-icon .apple-svg-icon { width: 26px; height: 26px; color: #FFFFFF; }
.apple-kpi-hero-badge {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.26);
    color: #FFFFFF;
}
.apple-kpi-hero-label {
    font-size: 0.82rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: rgba(255, 255, 255, 0.86);
    margin-bottom: 0.25rem;
    position: relative;
}
.apple-kpi-hero-value {
    font-size: 2.65rem;
    font-weight: 700;
    letter-spacing: -0.035em;
    font-variant-numeric: tabular-nums;
    line-height: 1.08;
    color: #FFFFFF;
    margin-bottom: 0.35rem;
    position: relative;
}
.apple-kpi-hero-sub {
    font-size: 0.8rem;
    color: rgba(255, 255, 255, 0.82);
    position: relative;
}
.apple-kpi-hero-footer {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 0.9rem;
    position: relative;
}
.apple-kpi-hero-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 10px;
    font-size: 0.74rem;
    font-weight: 600;
    background: rgba(255, 255, 255, 0.15);
    border: 1px solid rgba(255, 255, 255, 0.24);
    color: #FFFFFF;
}
.apple-kpi-hero-pill .apple-svg-icon { width: 14px; height: 14px; color: #FFFFFF; }

/* Kartu KPI Kecil (Sekunder) */
.apple-kpi-mini {
    position: relative;
    overflow: hidden;
    min-height: 116px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: linear-gradient(165deg, #FFFFFF 0%, #F4F8FD 100%);
    border: 1px solid var(--line);
    border-top: 1px solid #FFFFFF;
    border-radius: 18px;
    padding: 0.88rem 1rem;
    margin-bottom: 0.65rem;
    box-shadow: var(--shadow-sm), inset 0 1px 0 #FFFFFF;
    transition: transform 0.2s cubic-bezier(0.25, 1, 0.5, 1), box-shadow 0.2s ease, border-color 0.2s ease;
}
.apple-kpi-mini:hover {
    transform: translateY(-2px);
    border-color: var(--line-strong);
    box-shadow: 0 10px 22px rgba(0, 102, 204, 0.11);
}
.apple-kpi-mini-top {
    display: flex;
    align-items: center;
    gap: 9px;
    margin-bottom: 0.45rem;
}
.apple-kpi-mini-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: var(--badge);
    box-shadow: 0 4px 10px rgba(0, 102, 204, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.28);
    flex-shrink: 0;
}
.apple-kpi-mini-icon .apple-svg-icon { width: 18px; height: 18px; color: #FFFFFF; }
.apple-kpi-mini-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    line-height: 1.2;
}
.apple-kpi-mini-value {
    font-size: 1.42rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    font-variant-numeric: tabular-nums;
    line-height: 1.15;
}
.apple-kpi-mini-meta {
    font-size: 0.72rem;
    font-weight: 500;
    color: var(--muted);
    margin-top: 0.28rem;
}
.apple-kpi-mini-progress-wrap {
    margin-top: 0.35rem;
}
.apple-kpi-mini-progress-track {
    width: 100%;
    height: 5px;
    border-radius: 999px;
    background: #DBEAFE;
    overflow: hidden;
    margin-bottom: 3px;
}
.apple-kpi-mini-progress-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #0066CC 0%, #16A34A 100%);
}

/* ---------- [RENCANA 2] Filter ---------- */
.st-key-filter_panel {
    background: linear-gradient(180deg, #FFFFFF 0%, #F5F9FF 100%);
    border: 1px solid var(--line);
    border-radius: 22px;
    padding: 1.2rem 1.45rem 1.4rem 1.45rem;
    margin: 0.65rem 0 1.35rem 0;
    box-shadow: var(--shadow-sm);
}

/* Tombol Hapus Filter (Apple Blue & White glossy) */
.st-key-btn_reset_filter {
    margin-top: 0.2rem;
}
.st-key-btn_reset_filter button {
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 8px !important;
    min-height: 42px !important;
    border-radius: 12px !important;
    padding: 0.48rem 1rem !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
    color: var(--primary) !important;
    background: linear-gradient(180deg, #FFFFFF 0%, #EFF6FF 100%) !important;
    border: 1px solid var(--line-strong) !important;
    box-shadow: 0 3px 10px rgba(0, 102, 204, 0.08), inset 0 1px 0 #FFFFFF !important;
    transition: all 0.2s cubic-bezier(0.25, 1, 0.5, 1) !important;
}
.st-key-btn_reset_filter button::before {
    content: "";
    display: inline-block;
    width: 16px;
    height: 16px;
    background-color: currentColor;
    -webkit-mask-size: contain;
    mask-size: contain;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    flex-shrink: 0;
}
.st-key-btn_reset_filter button p {
    color: inherit !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    margin: 0 !important;
}
.st-key-btn_reset_filter button:hover:not(:disabled) {
    background: linear-gradient(180deg, #EFF6FF 0%, #DBEAFE 100%) !important;
    border-color: var(--primary) !important;
    color: var(--primary-deep) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(0, 102, 204, 0.14), inset 0 1px 0 #FFFFFF !important;
}
.st-key-btn_reset_filter button:active:not(:disabled) {
    transform: translateY(0);
}
.st-key-btn_reset_filter button:disabled {
    opacity: 0.45 !important;
    cursor: not-allowed !important;
    color: var(--muted) !important;
    border-color: var(--line) !important;
    box-shadow: none !important;
}

/* Kotak select & input: putih, border lembut, fokus biru */
[data-baseweb="select"] > div,
[data-baseweb="input"] > div {
    background: #FFFFFF !important;
    color: var(--obsidian) !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 12px !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
[data-baseweb="select"]:focus-within > div,
[data-baseweb="input"]:focus-within > div {
    border-color: var(--primary) !important;
    box-shadow: 0 0 0 3px rgba(0, 102, 204, 0.14) !important;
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
    color: #94A3B8 !important;
    -webkit-text-fill-color: #94A3B8 !important;
}

/* ---------- Popover: kalender & dropdown, biru & putih bersih (tanpa oranye) ---------- */
[data-baseweb="popover"],
[data-baseweb="popover"] > div {
    background: #FFFFFF !important;
    border: 1px solid var(--line-strong) !important;
    border-radius: 18px !important;
    box-shadow: 0 20px 44px rgba(0, 82, 204, 0.14) !important;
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
    background: #EFF6FF !important;
    border: 1px solid var(--line) !important;
    border-radius: 10px !important;
    color: var(--primary) !important;
    font-weight: 600 !important;
    padding: 4px 10px !important;
}
[data-baseweb="calendar"] button:hover { background: #DBEAFE !important; }
[data-baseweb="calendar"] [role="columnheader"] {
    color: #64748B !important;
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
    background-color: #EFF6FF !important;
    color: var(--primary) !important;
    border-radius: 999px !important;
}
[data-baseweb="calendar"] [aria-selected="true"],
[data-baseweb="calendar"] [aria-selected="true"] > div,
[data-baseweb="calendar"] [aria-selected="true"] * {
    background-color: var(--primary) !important;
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
    background-color: #EFF6FF !important;
    color: var(--primary) !important;
    border-radius: 8px;
}
[data-baseweb="popover"] [aria-selected="true"] {
    background-color: var(--primary) !important;
    color: #FFFFFF !important;
    border-radius: 8px;
}

/* Radio & checkbox: aktif = biru primer, titik/centang putih */
label[data-baseweb="checkbox"]:has(input:checked) > span:first-child,
label[data-baseweb="radio"]:has(input:checked) > div:first-child {
    background-color: var(--primary) !important;
    border-color: var(--primary) !important;
}
label[data-baseweb="radio"]:has(input:checked) > div:first-child > div {
    background-color: #FFFFFF !important;
}
label[data-baseweb="radio"] > div:first-child { border-color: #94A3B8 !important; }

/* ---------- Tab: pill apung (rata tengah) ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: #F1F6FC;
    padding: 6px;
    border-radius: 999px;
    border: 1px solid var(--line);
    width: fit-content;
    max-width: 100%;
    margin: 0 auto 1.35rem auto !important;
    justify-content: center;
    align-self: center;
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

.stTabs [data-baseweb="tab"]:not([aria-selected="true"]):hover {
    color: var(--primary) !important;
    background: rgba(0, 102, 204, 0.07) !important;
}
.stTabs [aria-selected="true"],
.stTabs [aria-selected="true"]:hover {
    background: var(--badge) !important;
    color: #FFFFFF !important;
    box-shadow: 0 4px 14px rgba(0, 102, 204, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.3) !important;
}
.stTabs [aria-selected="true"] p,
.stTabs [aria-selected="true"]:hover p { color: #FFFFFF !important; font-weight: 600 !important; }

/* ---------- Kartu grafik, tabel, expander ---------- */
[data-testid="stPlotlyChart"] {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 14px 16px 8px 16px;
    box-shadow: var(--shadow-md), 0 1px 3px rgba(0, 102, 204, 0.04);
    margin-bottom: 1.4rem;
}
[data-testid="stDataFrame"] {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: var(--shadow-sm);
    margin-bottom: 1.25rem;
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
    background-color: var(--primary);
    -webkit-mask-size: contain;
    mask-size: contain;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    flex-shrink: 0;
}

/* Alert info/warning/error: putih bersih, aksen biru */
[data-testid="stAlert"] {
    background: #F4F8FD !important;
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
.apple-footer .apple-svg-icon { width: 22px; height: 22px; color: var(--primary); }

/* =====================================================================
   LOADING & SKELETON (tambahan: tidak mengubah style di atas)
   ===================================================================== */
@keyframes sk-shimmer {
    0%   { background-position: 200% 0; }
    100% { background-position: -200% 0; }
}
@keyframes sk-spin { to { transform: rotate(360deg); } }
@keyframes sk-slide {
    0%   { transform: translateX(-100%); }
    100% { transform: translateX(260%); }
}
@keyframes sk-pulse {
    0%, 100% { transform: scale(0.6); opacity: 0.55; }
    50%      { transform: scale(1.5); opacity: 0; }
}
@keyframes sk-fade-in {
    from { opacity: 0; }
    to   { opacity: 1; }
}

.sk {
    display: block;
    background: linear-gradient(90deg, #E6EEF9 0%, #F6F9FE 45%, #E6EEF9 90%);
    background-size: 200% 100%;
    animation: sk-shimmer 1.6s ease-in-out infinite;
    border-radius: 10px;
}

.sk-card {
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    gap: 16px;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 14px 16px 12px 16px;
    box-shadow: var(--shadow-md), 0 1px 3px rgba(0, 102, 204, 0.04);
    margin-bottom: 1.4rem;
    overflow: hidden;
}
.sk-title { height: 16px; width: 46%; margin: 4px auto 0 auto; }
.sk-bars {
    flex: 1;
    display: flex;
    align-items: flex-end;
    gap: 2.2%;
    padding: 6px 4px 4px 4px;
    border-bottom: 1px solid var(--line);
}
.sk-bar { flex: 1; border-radius: 8px 8px 2px 2px; }
.sk-bar:nth-child(2n)  { animation-delay: 0.12s; }
.sk-bar:nth-child(3n)  { animation-delay: 0.24s; }
.sk-map {
    position: relative;
    flex: 1;
    border-radius: 14px;
}
.sk-map-pulse {
    position: absolute;
    top: 46%;
    left: 50%;
    width: 46px;
    height: 46px;
    margin: -23px 0 0 -23px;
    border-radius: 50%;
    background: rgba(0, 102, 204, 0.35);
    animation: sk-pulse 1.8s ease-out infinite;
}
.sk-table { gap: 12px; }
.sk-row { display: flex; gap: 14px; }
.sk-cell { height: 18px; }
.sk-w1 { flex: 1.2; }
.sk-w2 { flex: 2; }
.sk-w3 { flex: 1; }
.sk-line { height: 12px; border-radius: 6px; }
.sk-insight {
    height: 46px;
    border-radius: 14px;
    margin: -0.65rem 0 1.55rem 0;
}

.sk-kpi-grid {
    display: grid;
    grid-template-columns: 1.25fr 2.35fr;
    gap: 1rem;
    margin-bottom: 0.4rem;
}
.sk-kpi-hero {
    box-sizing: border-box;
    min-height: 248px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 1.35rem 1.45rem;
    border-radius: 22px;
    background: linear-gradient(145deg, #0A74DA 0%, #004999 100%);
    box-shadow: 0 16px 34px rgba(0, 102, 204, 0.18);
    position: relative;
    overflow: hidden;
}
.sk-kpi-hero::after,
.sk-hero-ico::after,
.sk-hero-pill::after,
.sk-hero-line::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(90deg, transparent 0%, rgba(255, 255, 255, 0.28) 50%, transparent 100%);
    animation: sk-slide 1.6s ease-in-out infinite;
}
.sk-kpi-hero::after { width: 40%; }
.sk-kpi-hero-top { display: flex; justify-content: space-between; align-items: center; }
.sk-hero-ico {
    position: relative; overflow: hidden;
    width: 50px; height: 50px; border-radius: 15px;
    background: rgba(255, 255, 255, 0.18);
}
.sk-hero-pill {
    position: relative; overflow: hidden; display: inline-block;
    width: 96px; height: 26px; border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
}
.sk-hero-line {
    position: relative; overflow: hidden; display: block;
    border-radius: 8px; background: rgba(255, 255, 255, 0.2);
}
.sk-hero-l1 { width: 38%; height: 12px; margin-bottom: 12px; }
.sk-hero-l2 { width: 72%; height: 38px; margin-bottom: 12px; }
.sk-hero-l3 { width: 56%; height: 11px; }
.sk-hero-foot { display: flex; gap: 8px; }
.sk-hero-foot .sk-hero-pill { width: 130px; border-radius: 10px; }

.sk-kpi-right {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 0.65rem;
    align-content: start;
}
.sk-kpi-mini {
    box-sizing: border-box;
    grid-column: span 2;
    min-height: 116px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 8px;
    background: linear-gradient(165deg, #FFFFFF 0%, #F4F8FD 100%);
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: 0.88rem 1rem;
    box-shadow: var(--shadow-sm);
}
.sk-kpi-mini:nth-child(n+4) { grid-column: span 3; }
.sk-kpi-mini-top { display: flex; align-items: center; gap: 9px; }
.sk-kpi-mini-top .sk-line { flex: 1; max-width: 60%; }
.sk-kpi-icon { width: 34px; height: 34px; border-radius: 10px; flex-shrink: 0; }
.sk-kpi-val { height: 22px; width: 52%; border-radius: 8px; }

.boot-loader {
    display: flex;
    align-items: center;
    gap: 22px;
    padding: 1.6rem 1.8rem;
    margin: 0.4rem 0 1.4rem 0;
    background: linear-gradient(180deg, #FFFFFF 0%, #F5F9FF 100%);
    border: 1px solid var(--line);
    border-radius: 22px;
    box-shadow: var(--shadow-md);
}
.boot-ring {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 68px;
    height: 68px;
    flex-shrink: 0;
    color: var(--primary);
}
.boot-ring::before {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 3px solid var(--line);
    border-top-color: var(--primary);
    animation: sk-spin 0.9s linear infinite;
}
.boot-ring .apple-svg-icon { width: 28px; height: 28px; color: var(--primary); }
.boot-text { flex: 1; min-width: 0; }
.boot-title {
    font-size: 1.08rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--obsidian);
}
.boot-sub {
    font-size: 0.86rem;
    color: var(--muted);
    margin: 0.2rem 0 0.8rem 0;
}
.boot-track {
    position: relative;
    height: 5px;
    border-radius: 999px;
    background: #DBEAFE;
    overflow: hidden;
}
.boot-fill {
    position: absolute;
    top: 0;
    left: 0;
    width: 38%;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #0066CC 0%, #3B82F6 100%);
    animation: sk-slide 1.3s ease-in-out infinite;
}

[data-testid="stPlotlyChart"],
.apple-kpi-hero,
.apple-kpi-mini {
    animation: sk-fade-in 0.35s ease both;
}

@media (max-width: 900px) {
    .sk-kpi-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
    .sk, .sk-hero-line::after, .sk-hero-pill::after, .sk-hero-ico::after,
    .sk-kpi-hero::after, .boot-fill, .sk-map-pulse { animation: none; }
    .boot-ring::before { animation-duration: 2.4s; }
}

/* ---------- Tab Klasifikasi (form & kartu hasil prediksi) ---------- */
[data-testid="stForm"] {
    background: linear-gradient(180deg, #FFFFFF 0%, #F5F9FF 100%) !important;
    border: 1px solid var(--line) !important;
    border-radius: 22px !important;
    padding: 1.35rem 1.5rem 1.45rem 1.5rem !important;
    box-shadow: var(--shadow-sm) !important;
}
[data-testid="stFormSubmitButton"] button {
    min-height: 44px !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    color: #FFFFFF !important;
    background: var(--badge) !important;
    border: 1px solid rgba(255, 255, 255, 0.25) !important;
    box-shadow: 0 6px 16px rgba(0, 102, 204, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.32) !important;
}
[data-testid="stFormSubmitButton"] button p {
    color: #FFFFFF !important;
    font-weight: 600 !important;
}
[data-testid="stFormSubmitButton"] button:hover {
    transform: translateY(-1px);
    box-shadow: 0 10px 22px rgba(0, 102, 204, 0.30) !important;
}
.pred-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    background: linear-gradient(165deg, #FFFFFF 0%, #F4F8FD 100%);
    border: 1px solid var(--line-strong);
    border-radius: 20px;
    padding: 1.25rem 1.5rem;
    margin: 1rem 0 1.2rem 0;
    box-shadow: var(--shadow-md);
}
.pred-label {
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin-bottom: 0.25rem;
}
.pred-value {
    font-size: 1.9rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    line-height: 1.1;
}
.pred-badge {
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 600;
    color: #FFFFFF;
}

/*ICONS*/
</style>
"""

st.markdown(BASE_CSS.replace("/*ICONS*/", build_icon_css()), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Koneksi + cache
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_con():
    return q.get_connection()


@st.cache_data(show_spinner=False)
def _run_cached(nama: str, filters: q.Filters, **kwargs):
    """Jalankan query_* ber-filter dan simpan hasilnya di cache."""
    return getattr(q, nama)(get_con(), filters, **kwargs)


def run(nama: str, filters: q.Filters, **kwargs):
    """Seperti query_* ber-cache, tetapi menampilkan skeleton selama query berjalan."""
    sk = _skeleton_untuk(nama)
    if sk is None:
        return _run_cached(nama, filters, **kwargs)
    slot = st.empty()
    slot.markdown(sk, unsafe_allow_html=True)
    try:
        return _run_cached(nama, filters, **kwargs)
    finally:
        slot.empty()


@st.cache_data(show_spinner=False)
def opsi(nama: str):
    """Query tanpa filter (pilihan filter)."""
    return getattr(q, nama)(get_con())


def rapikan(
    fig,
    tinggi: int = 340,
    x=None,
    y=None,
    legend=None,
    judul_grafik: str = "",
):
    """Gaya grafik seragam biru-putih + title lengkap rata tengah di atas grafik."""
    teks_utama = OBSIDIAN
    abu = MUTED_SLATE
    teks_title, margin_atas = build_chart_title(judul_grafik, ACTIVE_FILTERS)

    def judul(teks):
        return dict(text=teks, font=dict(color=abu, size=12))

    fig.update_layout(
        template="plotly_white",
        height=tinggi,
        title=dict(
            text=teks_title,
            x=0.5,
            xanchor="center",
            y=0.97,
            yanchor="top",
            font=dict(
                family='-apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif',
                size=13,
                color=abu,
            ),
        ),
        margin=dict(l=4, r=4, t=margin_atas, b=4),
        legend=dict(
            orientation="h",
            y=-0.3 if x else -0.22,
            title=judul(legend),
            font=dict(color=teks_utama, size=12),
            bgcolor="rgba(0,0,0,0)",
        ),
        font=dict(
            family='-apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif',
            color=teks_utama,
        ),
        hoverlabel=dict(
            font=dict(color="#FFFFFF", size=12),
            bgcolor=DEEP_BLUE,
            bordercolor=PRIMARY_BLUE,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(
        showgrid=False,
        title=judul(x),
        automargin=True,
        tickfont=dict(color=abu, size=11),
        linecolor=BORDER_GRAY,
        tickcolor=BORDER_GRAY,
    )
    fig.update_yaxes(
        gridcolor=MIST_BLUE,
        zerolinecolor=PALE_BLUE,
        title=judul(y),
        automargin=True,
        tickfont=dict(color=abu, size=11),
        linecolor=BORDER_GRAY,
        tickcolor=BORDER_GRAY,
    )
    fig.update_coloraxes(
        colorbar=dict(
            tickfont=dict(color=teks_utama), title=dict(font=dict(color=teks_utama))
        )
    )
    return fig


def tampil(
    df,
    buat_fig,
    tinggi: int = 340,
    x=None,
    y=None,
    legend=None,
    judul: str = "",
):
    """Gambar chart dari Polars DataFrame; tampilkan info bila kosong."""
    if df.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
        return
    fig = rapikan(
        buat_fig(df.to_pandas()),
        tinggi,
        x=x,
        y=y,
        legend=legend,
        judul_grafik=judul,
    )
    st.plotly_chart(fig, width="stretch", theme=None)


# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Loading screen: koneksi DuckDB -> Hugging Face + opsi filter
# ---------------------------------------------------------------------------
pertama_kali = "sudah_terhubung" not in st.session_state
boot = st.empty()
if pertama_kali:
    boot.markdown(
        loader_html(
            "Menghubungkan ke dataset LA 311",
            "Membaca data langsung dari Hugging Face, mohon tunggu sebentar.",
        )
        + skeleton_kpi_html()
        + skeleton_chart_html(360) * 3,
        unsafe_allow_html=True,
    )
try:
    get_con()
    rng = opsi("query_rentang_tanggal").row(0, named=True)
    OPSI_KATEGORI = opsi("query_opsi_kategori")["kategori"].to_list()
    OPSI_WILAYAH = opsi("query_opsi_wilayah")["wilayah"].to_list()
    OPSI_STATUS = opsi("query_opsi_status")["status_group"].to_list()
except (FileNotFoundError, ValueError, ConnectionError) as e:
    boot.empty()
    st.error(str(e))
    st.stop()
boot.empty()
st.session_state["sudah_terhubung"] = True

# ---------------------------------------------------------------------------
# [RENCANA 1] KPI - tempat disiapkan dulu (di atas), diisi setelah filter dibaca
# ---------------------------------------------------------------------------
kpi_slot = st.container(key="kpi")
kpi_ph = kpi_slot.empty()
kpi_ph.markdown(skeleton_kpi_html(), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# [RENCANA 2] Filter - di bawah KPI, berlaku untuk KPI dan semua tab
# ---------------------------------------------------------------------------
tmin, tmax = rng["tanggal_min"], rng["tanggal_max"]

PRESET_PERIODE = [
    "Semua Tanggal (2024)",
    "Kuartal 1 (Jan – Mar 2024)",
    "Kuartal 2 (Apr – Jun 2024)",
    "Kuartal 3 (Jul – Sep 2024)",
    "Kuartal 4 (Okt – Des 2024)",
    "Pilih Tanggal Manual",
]

st.session_state.setdefault("filter_waktu", PRESET_PERIODE[0])
st.session_state.setdefault("filter_kategori", "Semua")
st.session_state.setdefault("filter_wilayah", "Semua")
st.session_state.setdefault("filter_status", "Semua")
st.session_state.setdefault("filter_mulai", tmin)
st.session_state.setdefault("filter_akhir", tmax)


def reset_filters():
    """Kembalikan seluruh pilihan filter ke nilai awal."""
    st.session_state["filter_waktu"] = PRESET_PERIODE[0]
    st.session_state["filter_kategori"] = "Semua"
    st.session_state["filter_wilayah"] = "Semua"
    st.session_state["filter_status"] = "Semua"
    st.session_state["filter_mulai"] = tmin
    st.session_state["filter_akhir"] = tmax


is_filtered = (
    st.session_state["filter_waktu"] != PRESET_PERIODE[0]
    or st.session_state["filter_kategori"] != "Semua"
    or st.session_state["filter_wilayah"] != "Semua"
    or st.session_state["filter_status"] != "Semua"
)

with st.container(key="filter_panel"):
    hdr_left, hdr_right = st.columns([4.2, 1])
    with hdr_left:
        section_header("sliders", "Filter Data")
    with hdr_right:
        st.button(
            "Hapus Filter",
            key="btn_reset_filter",
            on_click=reset_filters,
            disabled=not is_filtered,
            use_container_width=True,
        )

    fc1, fc2, fc3, fc4 = st.columns([1.2, 1, 1, 1])
    with fc1:
        field_label("calendar", "Periode Waktu")
        mode_waktu = st.selectbox(
            "Periode Waktu",
            PRESET_PERIODE,
            key="filter_waktu",
            label_visibility="collapsed",
        )
    with fc2:
        field_label("tag", "Kategori Pengaduan")
        kategori = st.selectbox(
            "Kategori",
            ["Semua"] + OPSI_KATEGORI,
            key="filter_kategori",
            label_visibility="collapsed",
        )
    with fc3:
        field_label("map-pin", "Wilayah (Neighborhood Council)")
        wilayah = st.selectbox(
            "Wilayah (Neighborhood Council)",
            ["Semua"] + OPSI_WILAYAH,
            key="filter_wilayah",
            label_visibility="collapsed",
        )
    with fc4:
        field_label("check-square", "Status Laporan")
        status = st.selectbox(
            "Status",
            ["Semua"] + OPSI_STATUS,
            key="filter_status",
            label_visibility="collapsed",
        )

    if mode_waktu == "Pilih Tanggal Manual":
        dc1, dc2, _ = st.columns([1, 1, 2])
        with dc1:
            field_label("calendar", "Dari Tanggal")
            mulai = st.date_input(
                "Dari Tanggal",
                min_value=tmin,
                max_value=tmax,
                format="DD/MM/YYYY",
                key="filter_mulai",
                label_visibility="collapsed",
            )
        if st.session_state["filter_akhir"] < mulai:
            st.session_state["filter_akhir"] = mulai
        with dc2:
            field_label("calendar", "Sampai Tanggal")
            akhir = st.date_input(
                "Sampai Tanggal",
                min_value=mulai,
                max_value=tmax,
                format="DD/MM/YYYY",
                key="filter_akhir",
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
ACTIVE_FILTERS = f

# ---------------------------------------------------------------------------
# Pasang tab + SEMUA skeleton sebelum query data dijalankan
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab_klasifikasi, tab4 = st.tabs(
    ["Tren Temporal", "Distribusi", "Peta Wilayah", "Klasifikasi", "Tabel Data"]
)

with tab1:
    # 1. Tampilkan SEMUA judul + skeleton di awal (bisa langsung di-scroll sampai bawah)
    ph_b_chart, ph_b_ins = siapkan_slot_grafik("trending-up", "Laporan per bulan", "chart", 360)
    ph_ms_chart, ph_ms_ins = siapkan_slot_grafik("bar-chart", "Laporan masuk vs selesai", "chart", 360)
    ph_h_chart, ph_h_ins = siapkan_slot_grafik("activity", "Tren harian dan moving average", "chart", 360)
    ph_ph_chart, ph_ph_ins = siapkan_slot_grafik("calendar", "Pola per hari", "chart", 360)

with tab2:
    # 1. Pre-render semua skeleton di awal
    ph_j_chart, ph_j_ins = siapkan_slot_grafik("map-pin", "10 jalan dengan laporan terbanyak", "chart", 380)
    ph_dn_chart, ph_dn_ins = siapkan_slot_grafik("pie-chart", "Distribusi kategori", "chart", 380)
    ph_ks_chart, ph_ks_ins = siapkan_slot_grafik("stacked-bar", "Kategori berdasarkan status", "chart", 400)
    ph_tm_chart, ph_tm_ins = siapkan_slot_grafik("grid", "Kategori pengaduan pada 10 jalan teratas", "chart", 420)

    section_header("timer", "Waktu penyelesaian")
    field_label("filter", "Kelompokkan durasi berdasarkan:")
    dimensi = st.radio(
        "Kelompokkan berdasarkan",
        ["Kategori", "Departemen"],
        horizontal=True,
        label_visibility="collapsed",
    )
    ph_dr_chart = st.empty()
    ph_dr_ins = st.empty()
    ph_dr_chart.markdown(skeleton_chart_html(400), unsafe_allow_html=True)
    ph_dr_ins.markdown(skeleton_insight_html(), unsafe_allow_html=True)

with tab3:
    section_header("map", "Peta Persebaran Pengaduan Geospasial")
    ph_peta = st.empty()
    ph_peta.markdown(skeleton_map_html(520), unsafe_allow_html=True)

    # Pre-render skeleton wilayah & hotspot agar bisa langsung di-scroll
    ph_wil_chart, ph_wil_ins = siapkan_slot_grafik("compass", "Wilayah dengan laporan terbanyak", "chart", 420)
    ph_hot_tbl, ph_hot_ins = siapkan_slot_grafik("target", "Titik dengan konsentrasi tertinggi", "table", 420)

with tab4:
    ph_tabel = st.empty()
    if pertama_kali:
        ph_tabel.markdown(skeleton_table_html(420), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# [FITUR BARU] Tab Klasifikasi - Prediksi Status Laporan (Decision Tree)
# ---------------------------------------------------------------------------
OPSI_REQUEST_SOURCE = [
    "Mobile App",
    "Call",
    "Self Service",
    "Internet",
    "Driver Self Report",
    "Email",
    "Walk-in",
]
OPSI_USER_ORG = [
    "Self Service",
    "LASAN",
    "OCB",
    "BSL",
    "LADOT",
    "BSS",
    "LADBS",
    "ITA",
    "RAP",
]
OPSI_MOBILE_OS = ["Tidak Ada (None)", "Android", "iOS"]
OPSI_APC = [
    "South Los Angeles APC",
    "Central APC",
    "West Los Angeles APC",
    "East Los Angeles APC",
    "Silver Lake APC",
    "South Valley APC",
    "North Valley APC",
    "Harbor APC",
]
OPSI_POLICE_PRECINCT = [
    "SOUTHWEST",
    "CENTRAL",
    "WEST LOS ANGELES",
    "HOLLENBECK",
    "NORTHEAST",
    "77TH STREET",
    "DEVONSHIRE",
    "FOOTHILL",
    "HARBOR",
    "HOLLYWOOD",
    "MISSION",
    "NEWTON",
    "NORTH HOLLYWOOD",
    "OLYMPIC",
    "PACIFIC",
    "RAMPART",
    "SOUTHEAST",
    "TOPANGA",
    "VAN NUYS",
    "WEST VALLEY",
    "WILSHIRE",
]

with tab_klasifikasi:
    section_header("cpu", "Prediksi Status Laporan (Decision Tree)")
    icon_caption(
        "info",
        "Masukkan detail laporan pengaduan untuk memprediksi status penanganannya "
        "beserta probabilitas tiap kelas menggunakan Decision_Tree_Model.pkl.",
    )

    with st.form("form_klasifikasi"):
        c1, c2, c3 = st.columns(3, gap="medium")

        with c1:
            field_label("calendar", "Tanggal & Jam Laporan")
            tgl_input = st.date_input(
                "Tanggal Laporan",
                value=date(2024, 12, 26),
                format="DD/MM/YYYY",
                label_visibility="collapsed",
            )
            jam_input = st.time_input(
                "Jam Laporan",
                value=time(8, 15),
                label_visibility="collapsed",
            )
            field_label("tag", "Kategori Pengaduan")
            req_type_in = st.selectbox(
                "RequestType",
                OPSI_KATEGORI if OPSI_KATEGORI else ["Bulky Items"],
                label_visibility="collapsed",
            )
            field_label("layers", "Sumber Laporan")
            req_source_in = st.selectbox(
                "RequestSource",
                OPSI_REQUEST_SOURCE,
                label_visibility="collapsed",
            )
            field_label("building", "Organisasi Pelapor")
            user_org_in = st.selectbox(
                "CreatedByUserOrganization",
                OPSI_USER_ORG,
                label_visibility="collapsed",
            )

        with c2:
            field_label("activity", "Sistem Operasi Mobile")
            mobile_os_in = st.selectbox(
                "MobileOS",
                OPSI_MOBILE_OS,
                label_visibility="collapsed",
            )
            field_label("check-circle", "Laporan Anonim")
            anonymous_in = st.selectbox(
                "Anonymous",
                ["No", "Yes"],
                label_visibility="collapsed",
            )
            field_label("check-square", "Alamat Terverifikasi")
            addr_verified_in = st.selectbox(
                "AddressVerified",
                ["Yes", "No"],
                label_visibility="collapsed",
            )
            field_label("map-pin", "ZipCode & Council District (CD)")
            zc1, zc2 = st.columns(2)
            with zc1:
                zipcode_in = st.number_input(
                    "ZipCode", min_value=90000, max_value=99999, value=90001, step=1
                )
            with zc2:
                cd_in = st.number_input(
                    "CD", min_value=1.0, max_value=15.0, value=9.0, step=1.0
                )

        with c3:
            field_label("compass", "Koordinat Lokasi")
            lc1, lc2 = st.columns(2)
            with lc1:
                lat_in = st.number_input(
                    "Latitude", value=34.0522, format="%.4f", step=0.001
                )
            with lc2:
                lon_in = st.number_input(
                    "Longitude", value=-118.2437, format="%.4f", step=0.001
                )
            field_label("map", "APC (Area Planning Commission)")
            apc_in = st.selectbox(
                "APC",
                OPSI_APC,
                label_visibility="collapsed",
            )
            field_label("building", "Wilayah (Neighborhood Council)")
            nc_in = st.selectbox(
                "NCName",
                OPSI_WILAYAH if OPSI_WILAYAH else ["South Park"],
                label_visibility="collapsed",
            )
            field_label("target", "Police Precinct")
            precinct_in = st.selectbox(
                "PolicePrecinct",
                OPSI_POLICE_PRECINCT,
                label_visibility="collapsed",
            )

        submitted = st.form_submit_button(
            "Prediksi Status Laporan",
            use_container_width=True,
        )

    if submitted:
        waktu_str = jam_input.strftime("%H:%M:%S") if jam_input else "08:15:00"
        payload = {
            "CreatedDate": f"{tgl_input.isoformat()} {waktu_str}",
            "RequestType": req_type_in,
            "RequestSource": req_source_in,
            "CreatedByUserOrganization": user_org_in,
            "MobileOS": None if mobile_os_in == "Tidak Ada (None)" else mobile_os_in,
            "Anonymous": anonymous_in,
            "AddressVerified": addr_verified_in,
            "ZipCode": int(zipcode_in),
            "Latitude": float(lat_in),
            "Longitude": float(lon_in),
            "APC": apc_in,
            "CD": float(cd_in),
            "NCName": nc_in,
            "PolicePrecinct": precinct_in,
        }

        try:
            with st.spinner("Menjalankan prediksi dengan model Decision Tree..."):
                df_pred = q.predict_status(payload)
        except Exception as err:
            st.error(f"Gagal menjalankan prediksi: {err}")
        else:
            hasil = df_pred.row(0, named=True)
            pred_status = hasil["Predicted Status"]
            warna_status = STATUS_COLORS.get(pred_status, PRIMARY_BLUE)

            prob_rows = [
                {"Status": k.replace(" (%)", ""), "Probabilitas (%)": float(v)}
                for k, v in hasil.items()
                if k.endswith("(%)")
            ]
            prob_rows.sort(key=lambda r: r["Probabilitas (%)"], reverse=True)
            top_prob = prob_rows[0]["Probabilitas (%)"] if prob_rows else 0.0

            st.markdown(
                f"""
                <div class="pred-card">
                    <div>
                        <div class="pred-label">Prediksi Status Laporan</div>
                        <div class="pred-value" style="color: {warna_status};">
                            {html.escape(pred_status)}
                        </div>
                    </div>
                    <span class="pred-badge" style="background: {warna_status};">
                        Keyakinan {top_prob:.2f}%
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            df_prob = pd.DataFrame(prob_rows).sort_values("Probabilitas (%)")
            fig_prob = px.bar(
                df_prob,
                x="Probabilitas (%)",
                y="Status",
                orientation="h",
                color="Status",
                color_discrete_map=STATUS_COLORS,
                text_auto=".2f",
            )
            fig_prob.update_traces(textposition="outside")
            fig_prob.update_layout(showlegend=False)
            fig_prob.update_xaxes(range=[0, 108])

            st.plotly_chart(
                rapikan(
                    fig_prob,
                    tinggi=280,
                    x="Probabilitas (%)",
                    y="Status",
                    judul_grafik="Distribusi probabilitas prediksi per status",
                ),
                width="stretch",
                theme=None,
            )

            with st.expander("Lihat tabel hasil prediksi lengkap"):
                st.dataframe(df_pred, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# [RENCANA 1] Isi KPI (1 Hero Card Besar + 5 Compact Card Kecil)
# ---------------------------------------------------------------------------
k = run("query_kpi", f).row(0, named=True)
rate = k["completion_rate_pct"]
median = k["median_hari"]
total_lap = k["total_laporan"]
total_denom = max(total_lap, 1)

pct_selesai = (k["laporan_selesai"] / total_denom) * 100
pct_terbuka = (k["laporan_terbuka"] / total_denom) * 100
pct_batal = (k["laporan_dibatalkan"] / total_denom) * 100
pct_alih = (k["laporan_dialihkan"] / total_denom) * 100

with kpi_ph.container():
    col_hero, col_grid = st.columns([1.25, 2.35], gap="medium")

    with col_hero:
        render_hero_kpi_card(
            icon_name="layers",
            label="Total Laporan",
            value=f"{total_lap:,}",
            subtitle="Akumulasi pengaduan publik sesuai filter aktif",
        )

    with col_grid:
        r1_c1, r1_c2, r1_c3 = st.columns(3, gap="small")
        with r1_c1:
            render_mini_kpi_card(
                icon_name="check-circle",
                label="Laporan Selesai",
                value=f"{k['laporan_selesai']:,}",
                value_color=KPI_VALUE_COLORS["selesai"],
                meta=f"Closed • {pct_selesai:.1f}% dari total",
            )
        with r1_c2:
            render_mini_kpi_card(
                icon_name="clock",
                label="Laporan Terbuka",
                value=f"{k['laporan_terbuka']:,}",
                value_color=KPI_VALUE_COLORS["terbuka"],
                meta=f"Open • {pct_terbuka:.1f}% dari total",
            )
        with r1_c3:
            render_mini_kpi_card(
                icon_name="gauge",
                label="Completion Rate",
                value=f"{rate:.1f}%" if rate is not None else "-",
                value_color=KPI_VALUE_COLORS["rate"],
                meta="Selesai / (Selesai + Terbuka)",
                progress_pct=float(rate) if rate is not None else 0.0,
            )

        r2_c1, r2_c2 = st.columns(2, gap="small")
        with r2_c1:
            render_mini_kpi_card(
                icon_name="x-circle",
                label="Dibatalkan",
                value=f"{k['laporan_dibatalkan']:,}",
                value_color=KPI_VALUE_COLORS["batal"],
                meta=f"Cancelled • {pct_batal:.1f}% dari total",
            )
        with r2_c2:
            render_mini_kpi_card(
                icon_name="arrow-up-right",
                label="Dialihkan",
                value=f"{k['laporan_dialihkan']:,}",
                value_color=KPI_VALUE_COLORS["alih"],
                meta=f"Referred Out • {pct_alih:.1f}% dari total",
            )

if not total_lap:
    kpi_slot.warning("Tidak ada data untuk kombinasi filter ini.")
    for slot in (ph_b_chart, ph_ms_chart, ph_h_chart, ph_ph_chart, ph_j_chart,
                 ph_dn_chart, ph_ks_chart, ph_tm_chart, ph_dr_chart, ph_peta,
                 ph_wil_chart, ph_hot_tbl, ph_tabel):
        slot.info("Tidak ada data untuk kombinasi filter ini.")
    for slot in (ph_b_ins, ph_ms_ins, ph_h_ins, ph_ph_ins, ph_j_ins, ph_dn_ins,
                 ph_ks_ins, ph_tm_ins, ph_dr_ins, ph_wil_ins, ph_hot_ins):
        slot.empty()
    st.stop()

# ---------------------------------------------------------------------------
# [RENCANA 3] Tab 1 - Tren temporal (1 kolom tersusun ke bawah)
# ---------------------------------------------------------------------------
with tab1:
    # 2. Isi satu per satu saat query selesai
    df_bulanan = _run_cached("query_tren_bulanan", f)
    with ph_b_chart.container():
        def fig_bulanan(d):
            fig = px.line(
                d, x="bulan", y="total_laporan", markers=True,
                color_discrete_sequence=[PRIMARY_BLUE],
            )
            fig.update_traces(
                line=dict(width=2.6, color=PRIMARY_BLUE),
                marker=dict(size=7, color=PRIMARY_BLUE, line=dict(width=1.8, color="#FFFFFF")),
                fill="tozeroy", fillcolor="rgba(0, 102, 204, 0.08)",
            )
            return fig
        tampil(
            df_bulanan, fig_bulanan, tinggi=360,
            x="Bulan", y="Jumlah laporan", judul="Tren laporan per bulan",
        )
    if not df_bulanan.is_empty():
        d_b = df_bulanan.to_pandas()
        top_b = d_b.loc[d_b["total_laporan"].idxmax()]
        low_b = d_b.loc[d_b["total_laporan"].idxmin()]
        with ph_b_ins.container():
            render_insight(
                f"Laporan terbanyak terjadi pada bulan <b>{pd.to_datetime(top_b['bulan']).strftime('%B %Y')}</b> "
                f"({int(top_b['total_laporan']):,} laporan), sedangkan terendah pada "
                f"<b>{pd.to_datetime(low_b['bulan']).strftime('%B %Y')}</b> "
                f"({int(low_b['total_laporan']):,} laporan)."
            )
    else:
        ph_b_ins.empty()

    df_ms = _run_cached("query_masuk_vs_selesai", f)
    with ph_ms_chart.container():
        def fig_masuk_selesai(d):
            fig = go.Figure()
            fig.add_bar(x=d["bulan"], y=d["masuk"], name="Masuk", marker_color=DEEP_BLUE)
            fig.add_bar(x=d["bulan"], y=d["selesai"], name="Selesai", marker_color=SOFT_BLUE)
            fig.update_layout(barmode="group", bargap=0.22)
            return fig
        tampil(
            df_ms, fig_masuk_selesai, tinggi=360,
            x="Bulan", y="Jumlah laporan", judul="Perbandingan laporan masuk vs selesai",
        )
    if not df_ms.is_empty():
        d_ms = df_ms.to_pandas()
        d_ms["selisih"] = d_ms["masuk"] - d_ms["selesai"]
        total_masuk = int(d_ms["masuk"].sum())
        total_selesai = int(d_ms["selesai"].sum())
        rasio = (total_selesai / total_masuk * 100) if total_masuk > 0 else 0.0
        gap_b = d_ms.loc[d_ms["selisih"].idxmax()]
        with ph_ms_ins.container():
            render_insight(
                f"Total <b>{total_selesai:,}</b> laporan selesai dari <b>{total_masuk:,}</b> laporan masuk "
                f"(rasio <b>{rasio:.1f}%</b>). Selisih antrean masuk vs selesai terbesar ada di bulan "
                f"<b>{pd.to_datetime(gap_b['bulan']).strftime('%B %Y')}</b> ({int(gap_b['selisih']):,} laporan)."
            )
            icon_caption(
                "info", "Selesai = laporan Closed dalam filter, menurut bulan ClosedDate."
            )
    else:
        ph_ms_ins.empty()

    df_harian = _run_cached("query_tren_harian", f)
    with ph_h_chart.container():
        def fig_harian(d):
            fig = go.Figure()
            fig.add_scatter(
                x=d["tanggal"], y=d["total_laporan"], mode="lines",
                name="Harian", line=dict(color=ICE_BLUE, width=1),
            )
            fig.add_scatter(
                x=d["tanggal"], y=d["ma_7"], mode="lines",
                name="MA 7 hari", line=dict(color=SKY_BLUE, width=2.2),
            )
            fig.add_scatter(
                x=d["tanggal"], y=d["ma_30"], mode="lines",
                name="MA 30 hari", line=dict(color=DEEP_BLUE, width=2.8),
            )
            fig.update_xaxes(hoverformat="%A, %b %-d, %Y")
            fig.update_layout(hovermode="x unified")
            return fig
        tampil(
            df_harian, fig_harian, tinggi=360,
            x="Tanggal", y="Jumlah laporan per hari", judul="Tren harian dan moving average",
        )
    if not df_harian.is_empty():
        d_h = df_harian.to_pandas()
        top_h = d_h.loc[d_h["total_laporan"].idxmax()]
        rata_h = d_h["total_laporan"].mean()
        with ph_h_ins.container():
            render_insight(
                f"Rata-rata masuk <b>{rata_h:,.0f} laporan/hari</b>. Lonjakan harian tertinggi terjadi pada "
                f"<b>{pd.to_datetime(top_h['tanggal']).strftime('%d/%m/%Y')}</b> dengan "
                f"<b>{int(top_h['total_laporan']):,} laporan</b>."
            )
    else:
        ph_h_ins.empty()

    df_hari = _run_cached("query_pola_hari", f)
    with ph_ph_chart.container():
        tampil(
            df_hari,
            lambda d: px.bar(
                d, x="hari", y="total_laporan", color_discrete_sequence=[PRIMARY_BLUE]
            ),
            tinggi=360, x="Hari", y="Jumlah laporan", judul="Pola jumlah laporan per hari",
        )
    if not df_hari.is_empty():
        d_ph = df_hari.to_pandas()
        top_ph = d_ph.loc[d_ph["total_laporan"].idxmax()]
        low_ph = d_ph.loc[d_ph["total_laporan"].idxmin()]
        with ph_ph_ins.container():
            render_insight(
                f"Hari paling sibuk adalah <b>{html.escape(str(top_ph['hari']))}</b> "
                f"({int(top_ph['total_laporan']):,} laporan), sedangkan paling sepi adalah "
                f"<b>{html.escape(str(low_ph['hari']))}</b> ({int(low_ph['total_laporan']):,} laporan)."
            )
    else:
        ph_ph_ins.empty()

# ---------------------------------------------------------------------------
# [RENCANA 4] Tab 2 - Distribusi (1 kolom tersusun ke bawah)
# ---------------------------------------------------------------------------
with tab2:
    # 2. Isi data satu per satu
    df_jalan = _run_cached("query_top_10_jalan", f)
    with ph_j_chart.container():
        tampil(
            df_jalan,
            lambda d: px.bar(
                d.sort_values("total_laporan"), x="total_laporan", y="nama_jalan",
                orientation="h", color_discrete_sequence=[PRIMARY_BLUE],
            ),
            tinggi=380, x="Jumlah laporan", y="Nama jalan", judul="10 jalan dengan laporan terbanyak",
        )
    if not df_jalan.is_empty():
        top_j = df_jalan.row(0, named=True)
        with ph_j_ins.container():
            render_insight(
                f"Jalan dengan jumlah pengaduan tertinggi adalah <b>{html.escape(str(top_j['nama_jalan']))}</b> "
                f"dengan <b>{int(top_j['total_laporan']):,} laporan</b>."
            )
    else:
        ph_j_ins.empty()

    df_donut = _run_cached("query_kategori_donut", f)
    with ph_dn_chart.container():
        def fig_donut(d):
            fig = px.pie(
                d, names="kategori", values="total_laporan", hole=0.58,
                color_discrete_sequence=MONOCHROME, color_discrete_map={"Others": PALE_BLUE},
            )
            fig.update_traces(marker=dict(line=dict(color="#FFFFFF", width=2)))
            return fig
        tampil(
            df_donut, fig_donut, tinggi=380,
            legend="Kategori", judul="Distribusi kategori pengaduan",
        )
    if not df_donut.is_empty():
        d_dn = df_donut.to_pandas()
        total_dn = d_dn["total_laporan"].sum()
        d_dn_utama = d_dn[d_dn["kategori"] != "Others"]
        if not d_dn_utama.empty and total_dn > 0:
            top_k = d_dn_utama.loc[d_dn_utama["total_laporan"].idxmax()]
            pct_k = (
                float(top_k["persentase"])
                if "persentase" in d_dn_utama.columns
                else (float(top_k["total_laporan"]) / float(total_dn)) * 100
            )
            with ph_dn_ins.container():
                render_insight(
                    f"Kategori terbesar adalah <b>{html.escape(str(top_k['kategori']))}</b> "
                    f"sebanyak <b>{int(top_k['total_laporan']):,} laporan</b> "
                    f"(<b>{pct_k:.2f}%</b> dari total sesuai filter)."
                )
        else:
            ph_dn_ins.empty()
    else:
        ph_dn_ins.empty()

    df_ks = _run_cached("query_kategori_status", f)
    with ph_ks_chart.container():
        def fig_kat_status(d):
            fig = px.bar(
                d, x="total_laporan", y="kategori", color="status_group",
                orientation="h", color_discrete_map=STATUS_COLORS,
            )
            fig.update_yaxes(categoryorder="total ascending")
            return fig
        tampil(
            df_ks, fig_kat_status, tinggi=400,
            x="Jumlah laporan", y="Kategori", legend="Status",
            judul="Distribusi kategori berdasarkan status",
        )
    if not df_ks.is_empty():
        d_ks = df_ks.to_pandas()
        d_open = d_ks[d_ks["status_group"] == "Open"]
        if not d_open.empty:
            top_o = d_open.loc[d_open["total_laporan"].idxmax()]
            with ph_ks_ins.container():
                render_insight(
                    f"Kategori dengan laporan berstatus <b>Open</b> terbanyak adalah "
                    f"<b>{html.escape(str(top_o['kategori']))}</b> "
                    f"({int(top_o['total_laporan']):,} laporan belum selesai)."
                )
        else:
            ph_ks_ins.empty()
    else:
        ph_ks_ins.empty()

    df_tm = _run_cached("query_kategori_per_jalan", f)
    with ph_tm_chart.container():
        def fig_treemap(d):
            fig = px.treemap(
                d, path=["nama_jalan", "kategori"], values="total_laporan",
                color="total_laporan", color_continuous_scale=[PALE_BLUE, SKY_BLUE, DEEP_BLUE],
            )
            fig.update_traces(
                marker=dict(line=dict(width=2, color="#FFFFFF")),
                texttemplate=(
                    "<b>%{label}</b><br>"
                    "<span style='font-size:16px'>%{value:,} laporan</span><br>"
                    "<span style='font-size:14px'>%{percentParent:.1%} dari jalan ini • %{percentRoot:.1%} total</span>"
                ),
                textposition="middle center",
                textfont=dict(color="#FFFFFF", size=20),
                insidetextfont=dict(color="#FFFFFF", size=20),
                pathbar=dict(textfont=dict(size=14)),
            )
            fig.update_coloraxes(showscale=False)
            return fig
        tampil(
            df_tm, fig_treemap, tinggi=420,
            judul="Komposisi kategori pada 10 jalan teratas",
        )
    if not df_tm.is_empty():
        d_tm = df_tm.to_pandas()
        top_tm = d_tm.loc[d_tm["total_laporan"].idxmax()]
        with ph_tm_ins.container():
            render_insight(
                f"Kombinasi paling dominan adalah <b>{html.escape(str(top_tm['kategori']))}</b> di "
                f"<b>{html.escape(str(top_tm['nama_jalan']))}</b> "
                f"({int(top_tm['total_laporan']):,} laporan)."
            )
    else:
        ph_tm_ins.empty()

    if dimensi == "Kategori":
        df_durasi = _run_cached("query_durasi_per_kategori", f).head(15)
        sumbu = "kategori"
        judul_durasi = "Rata-rata waktu penyelesaian per kategori"
    else:
        df_durasi = _run_cached("query_durasi_per_owner", f)
        sumbu = "departemen"
        judul_durasi = "Rata-rata waktu penyelesaian per departemen"
    with ph_dr_chart.container():
        tampil(
            df_durasi,
            lambda d: px.bar(
                d.sort_values("rata_rata_hari"), x="rata_rata_hari", y=sumbu,
                orientation="h", color_discrete_sequence=[PRIMARY_BLUE],
                hover_data=["median_hari", "n_selesai"],
            ),
            tinggi=400, x="Rata-rata waktu penyelesaian (hari)", y=dimensi, judul=judul_durasi,
        )
    if not df_durasi.is_empty():
        d_dr = df_durasi.to_pandas()
        paling_lama = d_dr.loc[d_dr["rata_rata_hari"].idxmax()]
        paling_cepat = d_dr.loc[d_dr["rata_rata_hari"].idxmin()]
        with ph_dr_ins.container():
            render_insight(
                f"Rata-rata penyelesaian paling lama pada <b>{html.escape(str(paling_lama[sumbu]))}</b> "
                f"(<b>{float(paling_lama['rata_rata_hari']):.2f} hari</b>), sedangkan paling cepat pada "
                f"<b>{html.escape(str(paling_cepat[sumbu]))}</b> "
                f"(<b>{float(paling_cepat['rata_rata_hari']):.2f} hari</b>)."
            )
            icon_caption(
                "info", "Rata-rata hari dari dibuat hingga ditutup, hanya laporan Closed."
            )
    else:
        ph_dr_ins.empty()

# ---------------------------------------------------------------------------
# [RENCANA 5] Tab 3 - Peta (Light, 1 kolom ke bawah)
# ---------------------------------------------------------------------------
PETA = dict(center=dict(lat=34.05, lon=-118.25), zoom=8.8, map_style="carto-positron")


@st.fragment
def render_peta_geospasial(active_filters: q.Filters):
    field_label("filter", "Mode tampilan titik peta:")
    mode = st.radio(
        "Tampilan peta",
        ["Titik laporan", "Titik per status"],
        horizontal=True,
        label_visibility="collapsed",
        key="radio_mode_peta",
    )

    df_titik = run("query_peta_sampel", active_filters, n=5000)
    if df_titik.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
        return

    t = df_titik.to_pandas()
    hover = (
        t["SRNumber"].astype(str)
        + "<br>"
        + t["kategori"]
        + "<br>"
        + t["status_group"]
    )

    fig = go.Figure()
    if mode == "Titik laporan":
        fig.add_trace(
            go.Densitymap(
                lat=t["lat"],
                lon=t["lon"],
                radius=14,
                colorscale=[
                    [0.0, "rgba(219, 234, 254, 0.0)"],
                    [0.2, "#93C5FD"],
                    [0.5, "#3B82F6"],
                    [0.8, "#0066CC"],
                    [1.0, "#003366"],
                ],
                colorbar=dict(
                    title=dict(text="Kepadatan", font=dict(color=OBSIDIAN, size=12)),
                    tickfont=dict(color=OBSIDIAN, size=11),
                    thickness=14,
                    len=0.75,
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        judul_peta = "Peta kepadatan persebaran pengaduan"
    else:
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
        judul_peta = "Peta persebaran titik pengaduan per status"

    fig = rapikan(
        fig,
        520,
        legend="Status" if mode == "Titik per status" else None,
        judul_grafik=judul_peta,
    )
    fig.update_layout(
        uirevision="keep-map-view",
        map=dict(
            uirevision="keep-map-view",
            style=PETA["map_style"],
            center=PETA["center"],
            zoom=PETA["zoom"],
        ),
    )

    st.plotly_chart(
        fig,
        key="peta_geospasial_utama",
        width="stretch",
        theme=None,
        config={"scrollZoom": True, "displayModeBar": True},
    )

    if mode == "Titik laporan":
        icon_caption(
            "info",
            "Area biru yang lebih pekat menunjukkan konsentrasi pengaduan yang lebih "
            "tinggi (berdasarkan sampel acak 5.000 titik). Zoom untuk melihat detail "
            "kepadatan per kawasan.",
        )
    else:
        icon_caption(
            "info",
            "Setiap titik = satu laporan (sampel acak 5.000 titik agar peta tetap "
            "ringan). Zoom untuk melihat posisinya, arahkan kursor untuk melihat "
            "nomor laporan, kategori, dan status.",
        )


with tab3:
    with ph_peta.container():
        render_peta_geospasial(f)

    df_wil = _run_cached("query_distribusi_wilayah", f, sertakan_unknown=False).head(15)
    with ph_wil_chart.container():
        tampil(
            df_wil,
            lambda d: px.bar(
                d.sort_values("total_laporan"), x="total_laporan", y="wilayah",
                orientation="h", color_discrete_sequence=[PRIMARY_BLUE],
                hover_data=["completion_rate_pct"],
            ),
            tinggi=420, x="Jumlah laporan", y="Wilayah (Neighborhood Council)",
            judul="15 wilayah dengan laporan terbanyak",
        )
    if not df_wil.is_empty():
        top_w = df_wil.row(0, named=True)
        with ph_wil_ins.container():
            render_insight(
                f"Wilayah dengan pengaduan terbanyak adalah <b>{html.escape(str(top_w['wilayah']))}</b> "
                f"({int(top_w['total_laporan']):,} laporan, completion rate "
                f"<b>{float(top_w['completion_rate_pct']):.1f}%</b>)."
            )
    else:
        ph_wil_ins.empty()

    df_hot = _run_cached("query_hotspot", f)
    with ph_hot_tbl.container():
        if df_hot.is_empty():
            st.info("Tidak ada data untuk kombinasi filter ini.")
        else:
            st.dataframe(df_hot, width="stretch", hide_index=True, height=420)
    if not df_hot.is_empty():
        top_hs = df_hot.row(0, named=True)
        with ph_hot_ins.container():
            render_insight(
                f"Titik hotspot terpadat berada di koordinat "
                f"<b>({float(top_hs['lat']):.3f}, {float(top_hs['lon']):.3f})</b> "
                f"dengan <b>{int(top_hs['total_laporan']):,} laporan</b>."
            )
    else:
        ph_hot_ins.empty()

# ---------------------------------------------------------------------------
# [RENCANA 6] Tab 4 - Tabel detail
# ---------------------------------------------------------------------------
with tab4:
    section_header("table", "Rincian Data Pengaduan")
    total = run("query_jumlah_baris", f)
    ph_tabel.empty()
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
st.markdown(
    '<div class="apple-footer"><span class="apple-svg-icon icon-database"></span>'
    "<span>Sumber data: LA 311 Service Requests 2024 (Hugging Face, GPL-3.0).</span></div>",
    unsafe_allow_html=True,
)