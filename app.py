"""LA 311 Public Service Analytics - dashboard Streamlit.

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
    page_icon="📊",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Tema: putih + biru
# ---------------------------------------------------------------------------
BLUE = "#2563EB"
BLUE_DARK = "#1E3A8A"
BLUE_LIGHT = "#93C5FD"
GRAY = "#CBD5E1"
BLUES = ["#1E3A8A", "#2563EB", "#60A5FA", "#93C5FD", "#BFDBFE"]
STATUS_COLORS = {
    "Closed": BLUE,
    "Open": BLUE_LIGHT,
    "Referred Out": "#64748B",
    "Cancelled": GRAY,
    "Lainnya": "#E2E8F0",
}

# Warna titik peta per status (sama dengan warna angka di kartu KPI)
STATUS_MAP_COLORS = {
    "Closed": "#22C55E",        # hijau
    "Open": "#FACC15",          # kuning
    "Cancelled": "#EF4444",     # merah
    "Referred Out": "#FB923C",  # oranye
    "Lainnya": "#94A3B8",       # abu-abu
}

st.markdown(
    """
    <style>
    /* Tema putih + biru, diatur dari sini (tanpa file config) */
    :root {color-scheme: light;}
    .stApp, [data-testid="stHeader"] {background: #FFFFFF; color: #000000;}
    .block-container {padding-top: 2.2rem; max-width: 1280px;}

    h1 {font-weight: 700; letter-spacing: -0.02em; color: #000000;}
    h2, h3 {font-weight: 600; color: #000000;}
    h3 {font-size: 1.02rem !important;}
    [data-testid="stMarkdownContainer"] p, label p, [data-testid="stCaptionContainer"] {
        color: #000000;
    }
    /* KPI: card hitam, teks putih */
    [data-testid="stMetric"] {
        background: #000000; border-radius: 12px; padding: 1rem 1rem;
    }
    [data-testid="stMetric"] * {color: #FFFFFF !important;}
    [data-testid="stMetricValue"] {font-size: 1.6rem; font-weight: 600;}
    [data-testid="stMetricLabel"] p {font-size: 0.85rem; opacity: 0.85;}
    /* Warna angka KPI (urutan kolom): 2 selesai hijau, 3 terbuka kuning,
       4 dibatalkan merah, 5 dialihkan oranye, 6 completion rate hijau */
    .st-key-kpi [data-testid="stHorizontalBlock"] > div:nth-child(2) [data-testid="stMetricValue"] *,
    .st-key-kpi [data-testid="stHorizontalBlock"] > div:nth-child(6) [data-testid="stMetricValue"] * {
        color: #22C55E !important;
    }
    .st-key-kpi [data-testid="stHorizontalBlock"] > div:nth-child(3) [data-testid="stMetricValue"] * {
        color: #FACC15 !important;
    }
    .st-key-kpi [data-testid="stHorizontalBlock"] > div:nth-child(4) [data-testid="stMetricValue"] * {
        color: #EF4444 !important;
    }
    .st-key-kpi [data-testid="stHorizontalBlock"] > div:nth-child(5) [data-testid="stMetricValue"] * {
        color: #FB923C !important;
    }

    /* Input: putih, fokus biru */
    [data-baseweb="select"] > div, [data-baseweb="input"] > div, input {
        background: #FFFFFF; color: #000000; border-color: #CBD5E1;
    }
    [data-baseweb="select"]:focus-within > div, [data-baseweb="input"]:focus-within {
        border-color: #2563EB !important;
    }

    /* Teks isi input (rentang tanggal, angka, dropdown) hitam */
    [data-testid="stDateInput"] input,
    [data-testid="stNumberInput"] input,
    [data-baseweb="select"] input,
    [data-baseweb="select"] [class*="singleValue"],
    [data-baseweb="select"] div[value] {
        color: #000000 !important;
        -webkit-text-fill-color: #000000 !important;
        background: #FFFFFF !important;
    }
    [data-baseweb="select"] * {color: #000000;}
    [data-testid="stDateInput"] input::placeholder {
        color: #475569 !important; -webkit-text-fill-color: #475569 !important;
    }

    /* Popup kalender dan daftar dropdown: putih, teks hitam */
    [data-baseweb="popover"] [data-baseweb="calendar"],
    [data-baseweb="popover"] [data-baseweb="calendar"] *,
    [data-baseweb="popover"] ul, [data-baseweb="popover"] li,
    [data-baseweb="popover"] [role="option"] {
        background-color: #FFFFFF; color: #000000;
    }
    [data-baseweb="calendar"] [aria-selected="true"],
    [data-baseweb="calendar"] [aria-selected="true"] * {
        background-color: #2563EB !important; color: #FFFFFF !important;
    }
    [data-baseweb="popover"] [role="option"]:hover,
    [data-baseweb="popover"] li:hover {background-color: #DBEAFE;}

    label[data-baseweb="checkbox"]:has(input:checked) > span:first-child {
        background-color: #2563EB !important; border-color: #2563EB !important;
    }

    /* Tab dan radio memakai biru */
    .stTabs [data-baseweb="tab-highlight"] {background-color: #2563EB;}
    .stTabs [aria-selected="true"] p {color: #2563EB; font-weight: 600;}
    label[data-baseweb="radio"]:has(input:checked) > div:first-child {
        background-color: #2563EB !important; border-color: #2563EB !important;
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
    """Gaya grafik seragam. x / y = judul sumbu, legend = judul legend."""
    hitam = "#000000"

    def judul(teks):
        return dict(text=teks, font=dict(color=hitam, size=13))

    fig.update_layout(
        template="plotly_white",
        height=tinggi,
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(
            orientation="h", y=-0.3 if x else -0.22,
            title=judul(legend), font=dict(color=hitam),
        ),
        font=dict(color=hitam),
        hoverlabel=dict(font=dict(color=hitam), bgcolor="white"),
        paper_bgcolor="white",
        plot_bgcolor="white",
    )
    fig.update_xaxes(
        showgrid=False, title=judul(x), automargin=True,
        tickfont=dict(color=hitam), linecolor=hitam, tickcolor=hitam,
    )
    fig.update_yaxes(
        gridcolor="#E2E8F0", title=judul(y), automargin=True,
        tickfont=dict(color=hitam), linecolor=hitam, tickcolor=hitam,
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
# Header
# ---------------------------------------------------------------------------
st.title("LA 311 Public Service Analytics")
st.caption("Persebaran dan penanganan pengaduan masyarakat Los Angeles, 2024")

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

st.subheader("Filter")
fc1, fc2, fc3, fc4 = st.columns([1.3, 1, 1, 1])
with fc1:
    slot_tgl = st.container()
    semua_tanggal = st.checkbox("Semua tanggal", value=True)
    with slot_tgl:
        tgl = st.date_input(
            "Rentang tanggal", value=(tmin, tmax), min_value=tmin, max_value=tmax,
            disabled=semua_tanggal,
        )
kategori = fc2.selectbox(
    "Kategori", ["Semua"] + opsi("query_opsi_kategori")["kategori"].to_list()
)
wilayah = fc3.selectbox(
    "Wilayah (Neighborhood Council)",
    ["Semua"] + opsi("query_opsi_wilayah")["wilayah"].to_list(),
)
status = fc4.selectbox(
    "Status", ["Semua"] + opsi("query_opsi_status")["status_group"].to_list()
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
    c1.metric("Total Laporan", f"{k['total_laporan']:,}")
    c2.metric("Laporan Selesai", f"{k['laporan_selesai']:,}")
    c3.metric("Laporan Terbuka", f"{k['laporan_terbuka']:,}")
    c4.metric("Laporan Dibatalkan", f"{k['laporan_dibatalkan']:,}")
    c5.metric("Laporan Dialihkan", f"{k['laporan_dialihkan']:,}")
    c6.metric("Completion Rate", f"{rate:.1f}%" if rate is not None else "-")
    st.caption(
        f"Dibatalkan = Cancelled, Dialihkan = Referred Out. Status lain: "
        f"{k['laporan_lainnya']:,}. "
        f"Completion rate = selesai / (selesai + terbuka). "
        + (f"Median waktu penyelesaian {median:.1f} hari." if median is not None else "")
    )

if not k["total_laporan"]:
    st.warning("Tidak ada data untuk kombinasi filter ini.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(
    ["Tren Temporal", "Distribusi & Anomali", "Peta Wilayah", "Tabel Data"]
)

# ---------------------------------------------------------------------------
# [RENCANA 3] Tab 1 - Tren temporal
# ---------------------------------------------------------------------------
with tab1:
    a, b = st.columns(2)
    with a:
        st.subheader("Laporan per bulan")
        tampil(
            run("query_tren_bulanan", f),
            lambda d: px.line(
                d, x="bulan", y="total_laporan", markers=True,
                color_discrete_sequence=[BLUE],
            ),
            x="Bulan", y="Jumlah laporan",
        )
    with b:
        st.subheader("Laporan masuk vs selesai")

        def fig_masuk_selesai(d):
            fig = go.Figure()
            fig.add_bar(x=d["bulan"], y=d["masuk"], name="Masuk", marker_color=BLUE)
            fig.add_bar(
                x=d["bulan"], y=d["selesai"], name="Selesai", marker_color=BLUE_LIGHT
            )
            fig.update_layout(barmode="group")
            return fig

        tampil(
            run("query_masuk_vs_selesai", f), fig_masuk_selesai,
            x="Bulan", y="Jumlah laporan",
        )
        st.caption("Selesai = laporan Closed dalam filter, menurut bulan ClosedDate.")

    col_h, col_p = st.columns([2, 1])
    with col_h:
        st.subheader("Tren harian dan moving average")

        def fig_harian(d):
            fig = go.Figure()
            fig.add_scatter(
                x=d["tanggal"], y=d["total_laporan"], mode="lines",
                name="Harian", line=dict(color=BLUE_LIGHT, width=1),
            )
            fig.add_scatter(
                x=d["tanggal"], y=d["ma_7"], mode="lines",
                name="MA 7 hari", line=dict(color=BLUE, width=2.5),
            )
            fig.add_scatter(
                x=d["tanggal"], y=d["ma_30"], mode="lines",
                name="MA 30 hari", line=dict(color=BLUE_DARK, width=2.5),
            )
            fig.update_layout(hovermode="x unified")
            return fig

        tampil(
            run("query_tren_harian", f), fig_harian,
            x="Tanggal", y="Jumlah laporan per hari",
        )
    with col_p:
        st.subheader("Pola per hari")
        tampil(
            run("query_pola_hari", f),
            lambda d: px.bar(
                d, x="hari", y="total_laporan", color_discrete_sequence=[BLUE]
            ),
            x="Hari", y="Jumlah laporan",
        )

# ---------------------------------------------------------------------------
# [RENCANA 4] Tab 2 - Distribusi & anomali
# ---------------------------------------------------------------------------
with tab2:
    a, b = st.columns(2)
    with a:
        st.subheader("10 jalan dengan laporan terbanyak")
        tampil(
            run("query_top_10_jalan", f),
            lambda d: px.bar(
                d.sort_values("total_laporan"), x="total_laporan", y="nama_jalan",
                orientation="h", color_discrete_sequence=[BLUE],
            ),
            tinggi=380, x="Jumlah laporan", y="Nama jalan",
        )
    with b:
        st.subheader("Distribusi kategori")
        tampil(
            run("query_kategori_donut", f),
            lambda d: px.pie(
                d, names="kategori", values="total_laporan", hole=0.55,
                color_discrete_sequence=BLUES,
                color_discrete_map={"Others": GRAY},
            ),
            tinggi=380, legend="Kategori",
        )

    st.subheader("Kategori berdasarkan status")

    def fig_kat_status(d):
        fig = px.bar(
            d, x="total_laporan", y="kategori", color="status_group",
            orientation="h", color_discrete_map=STATUS_COLORS,
        )
        fig.update_yaxes(categoryorder="total ascending")
        return fig

    tampil(
        run("query_kategori_status", f), fig_kat_status, tinggi=400,
        x="Jumlah laporan", y="Kategori", legend="Status",
    )

    st.subheader("Kategori pengaduan pada 10 jalan teratas")

    def fig_treemap(d):
        fig = px.treemap(
            d, path=["nama_jalan", "kategori"], values="total_laporan",
            color="total_laporan", color_continuous_scale=["#DBEAFE", BLUE, BLUE_DARK],
        )
        fig.update_coloraxes(showscale=False)
        return fig

    tampil(run("query_kategori_per_jalan", f), fig_treemap, tinggi=420)

    st.subheader("Waktu penyelesaian")
    dimensi = st.radio(
        "Kelompokkan berdasarkan", ["Kategori", "Departemen"],
        horizontal=True, label_visibility="collapsed",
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
            d.sort_values("rata_rata_hari"), x="rata_rata_hari", y=sumbu,
            orientation="h", color_discrete_sequence=[BLUE],
            hover_data=["median_hari", "n_selesai"],
        ),
        tinggi=400,
        x="Rata-rata waktu penyelesaian (hari)", y=dimensi,
    )
    st.caption("Rata-rata hari dari dibuat hingga ditutup, hanya laporan Closed.")

    with st.expander("Hari dengan lonjakan atau penurunan tidak wajar"):
        df_anomali = run("query_anomali_harian", f)
        if df_anomali.is_empty():
            st.write("Tidak ada hari anomali (|z-score| > 3).")
        else:
            st.dataframe(df_anomali, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# [RENCANA 5] Tab 3 - Peta
# ---------------------------------------------------------------------------
PETA = dict(
    center=dict(lat=34.05, lon=-118.25), zoom=8.8, map_style="open-street-map"
)

with tab3:
    mode = st.radio(
        "Tampilan peta", ["Titik laporan", "Titik per status"],
        horizontal=True, label_visibility="collapsed",
    )
    df_titik = run("query_peta_sampel", f, n=5000)
    if df_titik.is_empty():
        st.info("Tidak ada data untuk kombinasi filter ini.")
    else:
        t = df_titik.to_pandas()
        hover = (
            t["SRNumber"].astype(str) + "<br>" + t["kategori"]
            + "<br>" + t["status_group"]
        )
        fig = go.Figure()
        # Cincin putih di bawah titik supaya tampil seperti koin
        fig.add_trace(
            go.Scattermap(
                lat=t["lat"], lon=t["lon"], mode="markers",
                marker=dict(size=15, color="#FFFFFF"),
                hoverinfo="skip", showlegend=False,
            )
        )
        if mode == "Titik laporan":
            fig.add_trace(
                go.Scattermap(
                    lat=t["lat"], lon=t["lon"], mode="markers",
                    marker=dict(size=11, color=BLUE),
                    text=hover, hoverinfo="text", showlegend=False,
                )
            )
        else:
            for nama, grup in t.groupby("status_group"):
                fig.add_trace(
                    go.Scattermap(
                        lat=grup["lat"], lon=grup["lon"], mode="markers",
                        marker=dict(
                            size=11,
                            color=STATUS_MAP_COLORS.get(nama, "#94A3B8"),
                        ),
                        text=hover[grup.index], hoverinfo="text", name=nama,
                    )
                )
        fig.update_layout(
            map=dict(
                style=PETA["map_style"], center=PETA["center"], zoom=PETA["zoom"]
            )
        )
        st.plotly_chart(
            rapikan(fig, 520, legend="Status" if mode == "Titik per status" else None),
            width="stretch", theme=None,
        )
        st.caption(
            "Setiap koin = satu laporan (sampel acak 5.000 titik agar peta tetap "
            "ringan). Zoom untuk melihat posisinya, arahkan kursor untuk melihat "
            "nomor laporan, kategori, dan status."
        )

    a, b = st.columns([3, 2])
    with a:
        st.subheader("Wilayah dengan laporan terbanyak")
        tampil(
            run("query_distribusi_wilayah", f, sertakan_unknown=False).head(15),
            lambda d: px.bar(
                d.sort_values("total_laporan"), x="total_laporan", y="wilayah",
                orientation="h", color_discrete_sequence=[BLUE],
                hover_data=["completion_rate_pct"],
            ),
            tinggi=420, x="Jumlah laporan", y="Wilayah (Neighborhood Council)",
        )
    with b:
        st.subheader("Titik dengan konsentrasi tertinggi")
        df_hot = run("query_hotspot", f)
        if df_hot.is_empty():
            st.info("Tidak ada data untuk kombinasi filter ini.")
        else:
            st.dataframe(df_hot, width="stretch", hide_index=True, height=420)

# ---------------------------------------------------------------------------
# [RENCANA 6] Tab 4 - Tabel detail
# ---------------------------------------------------------------------------
with tab4:
    total = run("query_jumlah_baris", f)
    col_a, col_b, _ = st.columns([1, 1, 3])
    ukuran = col_a.selectbox("Baris per halaman", [25, 50, 100], index=1)
    maks = max(1, math.ceil(total / ukuran))
    hal = col_b.number_input("Halaman", min_value=1, max_value=maks, value=1, step=1)

    df_tabel = run(
        "query_tabel_detail", f, limit=ukuran, offset=(int(hal) - 1) * ukuran
    )
    st.dataframe(df_tabel, width="stretch", hide_index=True)
    st.caption(f"{total:,} baris, halaman {int(hal):,} dari {maks:,}.")

st.divider()
st.caption("Sumber data: LA 311 Service Requests 2024 (Hugging Face, GPL-3.0).")