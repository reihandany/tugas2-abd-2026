"""Backend analitik LA 311: DuckDB (cleaning + query SQL) -> hasil Polars.

Alur:
    Parquet publik Hugging Face (hf://datasets/311-data/2024)
    -> DuckDB view `laporan` (cleaning + kolom turunan dihitung saat query)
    -> agregasi SQL -> hasil berupa Polars DataFrame -> Streamlit/Plotly

Tidak ada file lokal wajib untuk deployment: DuckDB membaca langsung
kolom dan baris yang dibutuhkan dari Hugging Face lewat HTTP range request.

Semua fungsi query_* menerima `filters` (opsional) sehingga filter dashboard
(tanggal, kategori, wilayah, status) otomatis berlaku di semua grafik.

PEMETAAN KE PROPOSAL (Bagian 5 - Rencana Tampilan Dashboard):
    [RENCANA 1] Header & Key Metrics KPI
    [RENCANA 2] Filter Interaktif
    [RENCANA 3] Tab 1 - Tren Temporal
    [RENCANA 4] Tab 2 - Analisis Distribusi & Anomali
    [RENCANA 5] Tab 3 - Peta Wilayah / Spasial
    [RENCANA 6] Tab 4 - Tabel Data Detail
    [FITUR BARU] Tab Klasifikasi - Prediksi Status Laporan (Decision Tree)
    [PENDUKUNG] Bukan tampilan dashboard (dokumentasi / optimasi)
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import duckdb
import joblib
import pandas as pd
import polars as pl
# ---------------------------------------------------------------------------
# Konfigurasi Sumber Data (Hugging Face Public Dataset)
# ---------------------------------------------------------------------------
HF_REPO_ID = "311-data/2024"
HF_CANDIDATE_URIS = (
    f"hf://datasets/{HF_REPO_ID}/**/*.parquet",
    f"hf://datasets/{HF_REPO_ID}@~parquet/**/*.parquet",
)
AGG_PATH = Path("data/processed/agg_daily.parquet")  # opsional (export_agregat)

TAHUN_DATA = 2024  # batas "laporan selesai" pada query masuk vs selesai

# ---------------------------------------------------------------------------
# Konfigurasi Model Klasifikasi (Decision Tree)
# ---------------------------------------------------------------------------
MODEL_PATH = Path(__file__).resolve().parent.parent / "Decision_Tree_Model.pkl"
# Jika file .pkl disimpan di dalam folder src/, ganti baris di atas menjadi:
# MODEL_PATH = Path(__file__).resolve().parent / "Decision_Tree_Model.pkl"

FITUR_MODEL = [
    "RequestType",
    "RequestSource",
    "CreatedByUserOrganization",
    "MobileOS",
    "Anonymous",
    "AddressVerified",
    "ZipCode",
    "Latitude",
    "Longitude",
    "APC",
    "CD",
    "NCName",
    "PolicePrecinct",
    "CreatedYear",
    "CreatedMonth",
    "CreatedDay",
    "CreatedHour",
    "CreatedDayOfWeek",
]

# Kolom yang harus ada di file mentah
KOLOM_WAJIB = {
    "SRNumber", "CreatedDate", "UpdatedDate", "ClosedDate",
    "RequestType", "Status", "Owner", "RequestSource",
    "Direction", "StreetName", "Suffix", "ZipCode",
    "Latitude", "Longitude", "NCName", "APC",
}

OWNER_NAMES = {
    "LASAN": "LA Sanitation",
    "OCB": "Office of Community Beautification",
    "BSL": "Bureau of Street Lighting",
    "ITA": "Information Technology Agency",
    "LADWP": "Dept. of Water and Power",
    "BSS": "Bureau of Street Services",
    "RAP": "Recreation and Parks",
    "LADOT": "Dept. of Transportation",
    "LADBS": "Dept. of Building and Safety",
    "LAAS": "Animal Services",
}


# ===========================================================================
# KONEKSI DUCKDB + CLEANING (view `laporan`)
# ===========================================================================
def _sql_owner_name() -> str:
    kasus = " ".join(
        f"WHEN '{kode}' THEN '{nama}'" for kode, nama in OWNER_NAMES.items()
    )
    return f"CASE COALESCE(Owner, 'Unknown') {kasus} ELSE COALESCE(Owner, 'Unknown') END"


def _sql_cleaning(sumber: str) -> str:
    """SELECT yang membersihkan data mentah dan membentuk kolom turunan."""
    return f"""
        SELECT
            SRNumber,
            CAST(CreatedDate AS TIMESTAMP)                     AS CreatedDate,
            CAST(UpdatedDate AS TIMESTAMP)                     AS UpdatedDate,
            CAST(ClosedDate  AS TIMESTAMP)                     AS ClosedDate,
            CAST(CreatedDate AS DATE)                          AS created_day,
            DATE_TRUNC('month', CAST(CreatedDate AS TIMESTAMP)) AS created_month,
            COALESCE(RequestType, 'Unknown')                   AS RequestType,
            COALESCE(Status, 'Unknown')                        AS Status,
            CASE
                WHEN Status = 'Closed'                         THEN 'Closed'
                WHEN Status IN ('Open', 'Pending', 'Forward')  THEN 'Open'
                WHEN Status = 'Cancelled'                      THEN 'Cancelled'
                WHEN Status = 'Referred Out'                   THEN 'Referred Out'
                ELSE 'Lainnya'
            END                                                AS status_group,
            COALESCE(Owner, 'Unknown')                         AS Owner,
            {_sql_owner_name()}                                AS owner_name,
            RequestSource,
            CASE
                WHEN StreetName IS NULL OR TRIM(StreetName) = '' THEN 'Unknown'
                ELSE CONCAT_WS(' ',
                               NULLIF(TRIM(Direction), ''),
                               TRIM(StreetName),
                               NULLIF(TRIM(Suffix), ''))
            END                                                AS street_full,
            COALESCE(NCName, 'Unknown')                        AS nc_name,
            COALESCE(APC, 'Unknown')                           AS apc,
            NULLIF(ZipCode, 0)                                 AS zipcode,
            Latitude,
            Longitude,
            -- durasi hanya valid untuk laporan Closed dengan ClosedDate >= CreatedDate
            CASE
                WHEN Status = 'Closed'
                     AND ClosedDate IS NOT NULL
                     AND ClosedDate >= CreatedDate
                THEN CAST(DATE_DIFF('second', CreatedDate, ClosedDate) AS DOUBLE)
                     / CAST(86400 AS DOUBLE)
            END                                                AS duration_days,
            CAST(1.0 AS DOUBLE)                                AS nilai_metrik
        FROM read_parquet('{sumber}')
    """


def _resolve_hf_source(con: duckdb.DuckDBPyConnection) -> tuple[str, set[str]]:
    """Temukan URI Parquet aktif di Hugging Face dan ambil daftar kolomnya."""
    last_error: Exception | None = None
    for uri in HF_CANDIDATE_URIS:
        try:
            rows = con.execute(
                f"DESCRIBE SELECT * FROM read_parquet('{uri}')"
            ).fetchall()
            if rows:
                return uri, {baris[0] for baris in rows}
        except duckdb.Error as err:
            last_error = err

    raise ConnectionError(
        f"Gagal mengakses dataset Hugging Face '{HF_REPO_ID}'. "
        f"Pastikan koneksi internet tersedia dan repo publik. Detail: {last_error}"
    )


def get_connection(materialize: bool = False) -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB ke Hugging Face dengan `laporan` siap pakai.

    materialize=False (default): `laporan` berupa VIEW, data dibaca remote
        dari Hugging Face saat query (hemat RAM untuk Streamlit Cloud).
    materialize=True: `laporan` disalin ke tabel in-memory sekali di awal.
    """
    con = duckdb.connect(database=":memory:")

    # Direktori sementara lintas OS (Windows lokal & Linux Streamlit Cloud)
    duckdb_home = Path(tempfile.gettempdir()) / "duckdb_home"
    duckdb_home.mkdir(parents=True, exist_ok=True)
    safe_home = duckdb_home.as_posix().replace("'", "''")
    con.execute(f"SET home_directory='{safe_home}';")

    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute("SET memory_limit='650MB';")
    con.execute("SET threads=2;")
    con.execute("SET enable_http_metadata_cache=true;")

    sumber, kolom = _resolve_hf_source(con)
    kurang = KOLOM_WAJIB - kolom
    if kurang:
        raise ValueError(
            f"Kolom berikut tidak ada di {sumber}: {sorted(kurang)}. "
            "Pastikan dataset adalah LA 311 Service Requests 2024."
        )

    jenis = "TABLE" if materialize else "VIEW"
    con.execute(f"CREATE {jenis} laporan AS {_sql_cleaning(sumber)}")
    return con


def execute_query(con, sql: str, params: list | None = None) -> pl.DataFrame:
    """Jalankan SQL (dengan parameter) dan kembalikan Polars DataFrame.

    Memakai cursor terpisah agar aman dipakai dari beberapa thread Streamlit.
    """
    cur = con.cursor()
    try:
        rel = cur.sql(sql, params=params or None)
        fetch = getattr(rel, "to_arrow_table", None) or rel.fetch_arrow_table
        return pl.from_arrow(fetch())
    finally:
        cur.close()


# ===========================================================================
# FILTER DASHBOARD
# ===========================================================================
@dataclass(frozen=True)
class Filters:
    """Filter dashboard. Nilai None = tidak difilter."""
    start_date: date | None = None
    end_date: date | None = None
    request_type: str | None = None
    nc_name: str | None = None
    status_group: str | None = None


def _filtered_cte(filters: Filters | None) -> tuple[str, list]:
    """CTE `f` = view laporan setelah filter dashboard (parameterized)."""
    f = filters or Filters()
    conds, params = [], []
    if f.start_date:
        conds.append("created_day >= ?")
        params.append(f.start_date)
    if f.end_date:
        conds.append("created_day <= ?")
        params.append(f.end_date)
    if f.request_type:
        conds.append("RequestType = ?")
        params.append(f.request_type)
    if f.nc_name:
        conds.append("nc_name = ?")
        params.append(f.nc_name)
    if f.status_group:
        conds.append("status_group = ?")
        params.append(f.status_group)
    where = " AND ".join(conds) if conds else "TRUE"
    return f"f AS (SELECT * FROM laporan WHERE {where})", params


def _run(con, select_sql: str, filters: Filters | None = None,
         ctes: list[str] | None = None, params: list | None = None
         ) -> pl.DataFrame:
    """Susun `WITH f AS (...), <ctes> <select>` lalu jalankan.

    `params` hanya untuk placeholder di select akhir (setelah CTE filter).
    """
    cte_f, p = _filtered_cte(filters)
    parts = [cte_f] + (ctes or [])
    sql = "WITH " + ",\n".join(parts) + "\n" + select_sql
    return execute_query(con, sql, p + (params or []))


# ===========================================================================
# [RENCANA 2] FILTER INTERAKTIF (di bawah KPI)
# ===========================================================================
def query_rentang_tanggal(con):
    """[RENCANA 2] Batas min/max tanggal untuk pemilih rentang tanggal."""
    return _run(con, """
        SELECT MIN(created_day) AS tanggal_min,
               MAX(created_day) AS tanggal_max
        FROM f
    """)


def query_opsi_kategori(con):
    """[RENCANA 2] Daftar kategori (RequestType) untuk filter kategori."""
    return _run(con, """
        SELECT RequestType AS kategori, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY total_laporan DESC
    """)


def query_opsi_wilayah(con):
    """[RENCANA 2] Daftar wilayah (Neighborhood Council) untuk filter wilayah."""
    return _run(con, """
        SELECT nc_name AS wilayah, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY wilayah
    """)


def query_opsi_status(con):
    """[RENCANA 2] Daftar status_group untuk filter status."""
    return _run(con, """
        SELECT status_group, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY total_laporan DESC
    """)


# ===========================================================================
# [RENCANA 1] HEADER & KEY METRICS KPI
# ===========================================================================
def query_total_laporan(con, filters: Filters | None = None):
    """[RENCANA 1] Total Reports (versi ringan, hanya total + jumlah unik)."""
    return _run(con, """
        SELECT COUNT(*) AS total_laporan,
               COUNT(DISTINCT SRNumber) AS laporan_unik
        FROM f
    """, filters)


def query_kpi(con, filters: Filters | None = None):
    """[RENCANA 1] Semua kartu KPI header dalam satu query."""
    return _run(con, """
        SELECT
            COUNT(*)                                              AS total_laporan,
            COUNT(DISTINCT SRNumber)                              AS laporan_unik,
            COUNT(*) FILTER (WHERE status_group = 'Closed')       AS laporan_selesai,
            COUNT(*) FILTER (WHERE status_group = 'Open')         AS laporan_terbuka,
            COUNT(*) FILTER (WHERE status_group = 'Cancelled')    AS laporan_dibatalkan,
            COUNT(*) FILTER (WHERE status_group = 'Referred Out') AS laporan_dialihkan,
            COUNT(*) FILTER (WHERE status_group = 'Lainnya')      AS laporan_lainnya,
            ROUND(100.0::DOUBLE
                  * COUNT(*) FILTER (WHERE status_group = 'Closed')
                  / NULLIF(COUNT(*) FILTER (
                        WHERE status_group IN ('Closed', 'Open')), 0),
                  2)                                              AS completion_rate_pct,
            ROUND(MEDIAN(duration_days), 2)                       AS median_hari,
            ROUND(AVG(duration_days), 2)                          AS rata_rata_hari
        FROM f
    """, filters)


def query_distribusi_status(con, filters: Filters | None = None,
                            per_grup: bool = False):
    """[RENCANA 1] Pendukung KPI: distribusi status."""
    kolom = "status_group" if per_grup else "Status"
    return _run(con, f"""
        SELECT {kolom} AS status,
               COUNT(*) AS total_laporan,
               ROUND(100.0::DOUBLE * COUNT(*) / SUM(COUNT(*)) OVER (), 2)
                   AS persentase
        FROM f
        GROUP BY 1
        ORDER BY total_laporan DESC
    """, filters)


# ===========================================================================
# [RENCANA 3] TAB 1 - TREN TEMPORAL
# ===========================================================================
def query_tren_bulanan(con, filters: Filters | None = None):
    """[RENCANA 3] Line chart jumlah laporan bulanan."""
    return _run(con, """
        SELECT created_month AS bulan, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY 1
    """, filters)


def query_tren_harian(con, filters: Filters | None = None):
    """[RENCANA 3] Tren per hari + moving average 7 dan 30 hari."""
    return _run(con, """
        SELECT
            created_day AS tanggal,
            COUNT(*)    AS total_laporan,
            AVG(COUNT(*)) OVER (ORDER BY created_day
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)  AS ma_7,
            AVG(COUNT(*)) OVER (ORDER BY created_day
                ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS ma_30
        FROM f GROUP BY created_day ORDER BY created_day
    """, filters)


def query_masuk_vs_selesai(con, filters: Filters | None = None):
    """[RENCANA 3] Perbandingan laporan masuk vs selesai per bulan."""
    return _run(con, """
        SELECT bulan,
               COALESCE(masuk, 0)   AS masuk,
               COALESCE(selesai, 0) AS selesai
        FROM masuk FULL JOIN selesai USING (bulan)
        ORDER BY bulan
    """, filters, ctes=[
        "masuk AS (SELECT created_month AS bulan, COUNT(*) AS masuk "
        "FROM f GROUP BY 1)",
        "selesai AS (SELECT DATE_TRUNC('month', ClosedDate) AS bulan, "
        "COUNT(*) AS selesai FROM f "
        "WHERE status_group = 'Closed' AND ClosedDate IS NOT NULL "
        f"AND ClosedDate < TIMESTAMP '{TAHUN_DATA + 1}-01-01 00:00:00' "
        "GROUP BY 1)",
    ])


def query_pola_hari(con, filters: Filters | None = None):
    """[RENCANA 3] Tren jumlah laporan berdasarkan hari dalam seminggu."""
    return _run(con, """
        SELECT ISODOW(CreatedDate) AS urut,
               CASE ISODOW(CreatedDate)
                   WHEN 1 THEN 'Senin'  WHEN 2 THEN 'Selasa'
                   WHEN 3 THEN 'Rabu'   WHEN 4 THEN 'Kamis'
                   WHEN 5 THEN 'Jumat'  WHEN 6 THEN 'Sabtu'
                   ELSE 'Minggu' END AS hari,
               COUNT(*) AS total_laporan
        FROM f GROUP BY 1, 2 ORDER BY 1
    """, filters)


def query_pola_jam(con, filters: Filters | None = None):
    """[RENCANA 3] Tambahan: pola laporan per jam."""
    return _run(con, """
        SELECT HOUR(CreatedDate) AS jam, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY 1
    """, filters)


def query_tren_top_kategori(con, filters: Filters | None = None, n: int = 5):
    """[RENCANA 3] Tambahan: tren bulanan untuk n kategori terbanyak."""
    return _run(con, """
        SELECT created_month AS bulan, RequestType AS kategori,
               COUNT(*) AS total_laporan
        FROM f
        WHERE RequestType IN (SELECT RequestType FROM top)
        GROUP BY 1, 2 ORDER BY 1, 2
    """, filters, ctes=[
        f"top AS (SELECT RequestType FROM f GROUP BY 1 "
        f"ORDER BY COUNT(*) DESC LIMIT {int(n)})"
    ])


# ===========================================================================
# [RENCANA 4] TAB 2 - ANALISIS DISTRIBUSI & ANOMALI
# ===========================================================================
def query_top_10_jalan(con, filters: Filters | None = None, n: int = 10):
    """[RENCANA 4] Bar chart Top 10 jalan (jalan 'Unknown' tidak diperingkat)."""
    return _run(con, f"""
        SELECT street_full AS nama_jalan, COUNT(*) AS total_laporan
        FROM f
        WHERE street_full <> 'Unknown'
        GROUP BY 1
        ORDER BY total_laporan DESC
        LIMIT {int(n)}
    """, filters)


def query_distribusi_kategori(con, filters: Filters | None = None):
    """[RENCANA 4] Distribusi seluruh kategori pengaduan (data lengkap)."""
    return _run(con, """
        SELECT RequestType AS kategori,
               COUNT(*) AS total_laporan,
               ROUND(100.0::DOUBLE * COUNT(*) / SUM(COUNT(*)) OVER (), 2)
                   AS persentase
        FROM f GROUP BY 1 ORDER BY total_laporan DESC
    """, filters)


def query_kategori_donut(con, filters: Filters | None = None, top_n: int = 5):
    """[RENCANA 4] Donut chart distribusi kategori: top_n kategori + 'Others'."""
    return _run(con, f"""
        SELECT CASE WHEN rk <= {int(top_n)} THEN kategori ELSE 'Others' END
                   AS kategori,
               CAST(SUM(n) AS BIGINT) AS total_laporan,
               ROUND(100.0::DOUBLE * SUM(n) / SUM(SUM(n)) OVER (), 2)
                   AS persentase
        FROM ranked
        GROUP BY 1
        ORDER BY total_laporan DESC
    """, filters, ctes=[
        "cnt AS (SELECT RequestType AS kategori, COUNT(*) AS n "
        "FROM f GROUP BY 1)",
        "ranked AS (SELECT *, ROW_NUMBER() OVER (ORDER BY n DESC) AS rk "
        "FROM cnt)",
    ])


def query_kategori_status(con, filters: Filters | None = None, n: int = 10):
    """[RENCANA 4] Stacked bar chart: n kategori teratas x status_group."""
    return _run(con, """
        SELECT RequestType AS kategori, status_group,
               COUNT(*) AS total_laporan
        FROM f
        WHERE RequestType IN (SELECT RequestType FROM top)
        GROUP BY 1, 2 ORDER BY 1, 2
    """, filters, ctes=[
        f"top AS (SELECT RequestType FROM f GROUP BY 1 "
        f"ORDER BY COUNT(*) DESC LIMIT {int(n)})"
    ])


def query_kategori_per_jalan(con, filters: Filters | None = None,
                             n_jalan: int = 10):
    """[RENCANA 4] Analisis kategori pengaduan berdasarkan nama jalan."""
    return _run(con, """
        SELECT street_full AS nama_jalan, RequestType AS kategori,
               COUNT(*) AS total_laporan
        FROM f
        WHERE street_full IN (SELECT street_full FROM top_jalan)
        GROUP BY 1, 2 ORDER BY 1, total_laporan DESC
    """, filters, ctes=[
        f"top_jalan AS (SELECT street_full FROM f "
        f"WHERE street_full <> 'Unknown' GROUP BY 1 "
        f"ORDER BY COUNT(*) DESC LIMIT {int(n_jalan)})"
    ])


def query_distribusi_owner(con, filters: Filters | None = None):
    """[RENCANA 4] Distribusi laporan per departemen penanggung jawab."""
    return _run(con, """
        SELECT owner_name AS departemen,
               Owner      AS kode,
               COUNT(*)   AS total_laporan,
               ROUND(100.0::DOUBLE * COUNT(*) / SUM(COUNT(*)) OVER (), 2)
                   AS persentase
        FROM f GROUP BY 1, 2 ORDER BY total_laporan DESC
    """, filters)


def query_durasi_per_kategori(con, filters: Filters | None = None,
                              min_laporan: int = 100):
    """[RENCANA 4] Wawasan: rata-rata waktu penyelesaian per kategori."""
    return _run(con, """
        SELECT RequestType AS kategori,
               COUNT(duration_days)                        AS n_selesai,
               ROUND(AVG(duration_days), 2)                AS rata_rata_hari,
               ROUND(MEDIAN(duration_days), 2)             AS median_hari,
               ROUND(QUANTILE_CONT(duration_days, 0.9), 2) AS p90_hari
        FROM f
        GROUP BY 1
        HAVING COUNT(duration_days) >= ?
        ORDER BY rata_rata_hari DESC
    """, filters, params=[int(min_laporan)])


def query_durasi_per_owner(con, filters: Filters | None = None,
                           min_laporan: int = 100):
    """[RENCANA 4] Wawasan: rata-rata waktu penyelesaian per instansi."""
    return _run(con, """
        SELECT owner_name AS departemen,
               COUNT(duration_days)            AS n_selesai,
               ROUND(AVG(duration_days), 2)    AS rata_rata_hari,
               ROUND(MEDIAN(duration_days), 2) AS median_hari
        FROM f
        GROUP BY 1
        HAVING COUNT(duration_days) >= ?
        ORDER BY rata_rata_hari DESC
    """, filters, params=[int(min_laporan)])


def query_anomali_harian(con, filters: Filters | None = None,
                         z_min: float = 3.0):
    """[RENCANA 4] Anomali: hari dengan lonjakan/penurunan (|z-score| > z_min)."""
    return _run(con, """
        SELECT d.created_day AS tanggal,
               d.n           AS total_laporan,
               ROUND((d.n - s.mu) / NULLIF(s.sd, 0), 2) AS z_score
        FROM daily d CROSS JOIN stat s
        WHERE ABS((d.n - s.mu) / NULLIF(s.sd, 0)) > ?
        ORDER BY z_score DESC
    """, filters, ctes=[
        "daily AS (SELECT created_day, COUNT(*) AS n FROM f GROUP BY 1)",
        "stat AS (SELECT AVG(n) AS mu, STDDEV_SAMP(n) AS sd FROM daily)",
    ], params=[float(z_min)])


# ===========================================================================
# [RENCANA 5] TAB 3 - PETA WILAYAH / SPASIAL
# ===========================================================================
def query_peta_grid(con, filters: Filters | None = None, desimal: int = 2):
    """[RENCANA 5] Density map: agregasi grid (2 desimal ~ 1 km)."""
    d = int(desimal)
    return _run(con, f"""
        SELECT ROUND(Latitude, {d})  AS lat,
               ROUND(Longitude, {d}) AS lon,
               COUNT(*)              AS total_laporan
        FROM f
        WHERE Latitude IS NOT NULL AND Longitude IS NOT NULL
        GROUP BY 1, 2
    """, filters)


def query_peta_sampel(con, filters: Filters | None = None, n: int = 20000):
    """[RENCANA 5] Scatter map: sampel titik acak (seed 42) agar tetap ringan."""
    return _run(con, f"""
        SELECT SRNumber, Latitude AS lat, Longitude AS lon,
               RequestType AS kategori, status_group
        FROM f
        WHERE Latitude IS NOT NULL AND Longitude IS NOT NULL
        USING SAMPLE reservoir({int(n)} ROWS) REPEATABLE (42)
    """, filters)


def query_distribusi_wilayah(con, filters: Filters | None = None,
                             sertakan_unknown: bool = True):
    """[RENCANA 5] Distribusi per wilayah (NC): jumlah, completion rate, centroid."""
    cond = "" if sertakan_unknown else "WHERE nc_name <> 'Unknown'"
    return _run(con, f"""
        SELECT nc_name AS wilayah,
               COUNT(*) AS total_laporan,
               ROUND(100.0::DOUBLE
                     * COUNT(*) FILTER (WHERE status_group = 'Closed')
                     / NULLIF(COUNT(*) FILTER (
                           WHERE status_group IN ('Closed', 'Open')), 0),
                     2) AS completion_rate_pct,
               ROUND(AVG(Latitude), 5)  AS lat,
               ROUND(AVG(Longitude), 5) AS lon
        FROM f
        {cond}
        GROUP BY 1
        ORDER BY total_laporan DESC
    """, filters)


def query_distribusi_zip(con, filters: Filters | None = None):
    """[RENCANA 5] Distribusi laporan berdasarkan kode pos (wilayah administratif)."""
    return _run(con, """
        SELECT zipcode, COUNT(*) AS total_laporan
        FROM f WHERE zipcode IS NOT NULL
        GROUP BY 1 ORDER BY total_laporan DESC
    """, filters)


def query_distribusi_apc(con, filters: Filters | None = None):
    """[RENCANA 5] Distribusi laporan berdasarkan Area Planning Commission."""
    return _run(con, """
        SELECT apc AS area_perencanaan, COUNT(*) AS total_laporan
        FROM f GROUP BY 1 ORDER BY total_laporan DESC
    """, filters)


def query_hotspot(con, filters: Filters | None = None, n: int = 20,
                  desimal: int = 3):
    """[RENCANA 5] Identifikasi lokasi dengan konsentrasi laporan tertinggi."""
    d = int(desimal)
    return _run(con, f"""
        SELECT ROUND(Latitude, {d})  AS lat,
               ROUND(Longitude, {d}) AS lon,
               COUNT(*)              AS total_laporan
        FROM f
        WHERE Latitude IS NOT NULL AND Longitude IS NOT NULL
        GROUP BY 1, 2
        ORDER BY total_laporan DESC
        LIMIT {int(n)}
    """, filters)


# ===========================================================================
# [RENCANA 6] TAB 4 - TABEL DATA DETAIL (dibatasi + pagination)
# ===========================================================================
def query_tabel_detail(con, filters: Filters | None = None,
                       limit: int = 100, offset: int = 0):
    """[RENCANA 6] Tabel detail laporan, memakai LIMIT/OFFSET untuk pagination."""
    return _run(con, f"""
        SELECT SRNumber     AS nomor_laporan,
               CreatedDate  AS tanggal_laporan,
               street_full  AS nama_jalan,
               RequestType  AS jenis_pengaduan,
               Status       AS status,
               owner_name   AS departemen,
               ClosedDate   AS tanggal_penyelesaian
        FROM f
        ORDER BY CreatedDate DESC, SRNumber
        LIMIT {int(limit)} OFFSET {int(offset)}
    """, filters)


def query_jumlah_baris(con, filters: Filters | None = None) -> int:
    """[RENCANA 6] Total baris hasil filter (untuk menghitung jumlah halaman)."""
    return _run(con, "SELECT COUNT(*) AS n FROM f", filters)["n"][0]


# ===========================================================================
# [FITUR BARU] KLASIFIKASI STATUS LAPORAN (DECISION TREE)
# ===========================================================================
@lru_cache(maxsize=2)
def load_model(model_path: str = str(MODEL_PATH)):
    """Load model Decision Tree (.pkl) sekali saja agar hemat RAM & cepat."""
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(
            f"File model tidak ditemukan di: {path}. "
            "Pastikan Decision_Tree_Model.pkl sudah ada di path tersebut."
        )

    import sys
    import sklearn

    if sklearn.__version__ != "1.8.0":
        raise RuntimeError(
            f"Model butuh scikit-learn 1.8.0, yang terpasang "
            f"{sklearn.__version__} di {sys.executable}"
        )
    return joblib.load(path)


def _prepare_prediction_features(
    data: dict | list[dict] | pd.DataFrame | pl.DataFrame,
) -> pd.DataFrame:
    """Konversi input ke pandas DataFrame + feature engineering CreatedDate."""
    if isinstance(data, dict):
        df = pd.DataFrame([data])
    elif isinstance(data, list):
        df = pd.DataFrame(data)
    elif isinstance(data, pl.DataFrame):
        df = data.to_pandas()
    elif isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        raise TypeError(
            "Input harus berupa dict, list[dict], pandas DataFrame, atau Polars DataFrame."
        )

    if "CreatedDate" in df.columns:
        dt = pd.to_datetime(df["CreatedDate"])
        df["CreatedYear"] = dt.dt.year
        df["CreatedMonth"] = dt.dt.month
        df["CreatedDay"] = dt.dt.day
        df["CreatedHour"] = dt.dt.hour
        df["CreatedDayOfWeek"] = dt.dt.dayofweek
        df = df.drop(columns=["CreatedDate"])

    kurang = [kol for kol in FITUR_MODEL if kol not in df.columns]
    if kurang:
        raise ValueError(f"Kolom fitur berikut belum ada di input: {kurang}")

    return df[FITUR_MODEL]


def predict_status(
    data: dict | list[dict] | pd.DataFrame | pl.DataFrame,
    model_path: Path | str = MODEL_PATH,
) -> pl.DataFrame:
    """Prediksi status laporan beserta probabilitas (%) dalam Polars DataFrame.

    Bisa dipanggil untuk 1 data (dict) dari form Streamlit maupun batch (list/DataFrame).
    """
    model = load_model(str(model_path))
    X = _prepare_prediction_features(data)

    predictions = model.predict(X)
    probabilities = model.predict_proba(X)

    rows = []
    for i, pred in enumerate(predictions):
        row = {
            "Data": f"Data {i + 1}",
            "Predicted Status": str(pred),
        }
        for status, prob in zip(model.classes_, probabilities[i]):
            row[f"{status} (%)"] = round(float(prob) * 100, 2)
        rows.append(row)

    return pl.DataFrame(rows)


# ===========================================================================
# [PENDUKUNG] PEMERIKSAAN KUALITAS DATA (untuk dokumentasi cleaning)
# ===========================================================================
def query_kualitas_data(con):
    return _run(con, """
        SELECT 'Jalan tidak diketahui (StreetName kosong)' AS pemeriksaan,
               COUNT(*) AS jumlah FROM f WHERE street_full = 'Unknown'
        UNION ALL
        SELECT 'SRNumber duplikat', COUNT(*) - COUNT(DISTINCT SRNumber) FROM f
        UNION ALL
        SELECT 'ClosedDate lebih awal dari CreatedDate', COUNT(*)
        FROM f WHERE ClosedDate IS NOT NULL AND ClosedDate < CreatedDate
        UNION ALL
        SELECT 'Status Closed tanpa ClosedDate', COUNT(*)
        FROM f WHERE Status = 'Closed' AND ClosedDate IS NULL
        UNION ALL
        SELECT 'Punya ClosedDate tetapi status bukan Closed', COUNT(*)
        FROM f WHERE Status <> 'Closed' AND ClosedDate IS NOT NULL
        UNION ALL
        SELECT 'Koordinat kosong', COUNT(*)
        FROM f WHERE Latitude IS NULL OR Longitude IS NULL
        UNION ALL
        SELECT 'Koordinat di luar wilayah Los Angeles', COUNT(*)
        FROM f WHERE Latitude NOT BETWEEN 33.6 AND 34.5
                  OR Longitude NOT BETWEEN -118.8 AND -118.1
        UNION ALL
        SELECT 'Wilayah (NCName) tidak diketahui', COUNT(*)
        FROM f WHERE nc_name = 'Unknown'
        UNION ALL
        SELECT 'ZipCode tidak valid / kosong', COUNT(*)
        FROM f WHERE zipcode IS NULL
        UNION ALL
        SELECT 'Status tidak terklasifikasi (status_group = Lainnya)', COUNT(*)
        FROM f WHERE status_group = 'Lainnya'
    """)


# ===========================================================================
# [PENDUKUNG] EKSPOR TABEL AGREGAT (opsional)
# ===========================================================================
def export_agregat(con, out_path: Path | str = AGG_PATH) -> Path:
    """Simpan agregasi harian (bukan data mentah) ke parquet kecil."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
        COPY (
            SELECT created_month, created_day, RequestType AS kategori,
                   status_group, owner_name, nc_name,
                   COUNT(*) AS n, AVG(duration_days) AS rata_rata_hari
            FROM laporan
            GROUP BY ALL
        ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    return out_path


# ===========================================================================
# Uji cepat: python src/queries.py
# ===========================================================================
if __name__ == "__main__":
    con = get_connection()
    uji = {
        "total_laporan": query_total_laporan,
        "kpi": query_kpi,
        "distribusi_status": query_distribusi_status,
        "distribusi_kategori": query_distribusi_kategori,
        "kategori_donut": query_kategori_donut,
        "distribusi_wilayah": query_distribusi_wilayah,
        "top_10_jalan": query_top_10_jalan,
        "tren_bulanan": query_tren_bulanan,
        "tren_harian": query_tren_harian,
        "masuk_vs_selesai": query_masuk_vs_selesai,
        "distribusi_owner": query_distribusi_owner,
        "durasi_per_kategori": query_durasi_per_kategori,
        "durasi_per_owner": query_durasi_per_owner,
        "anomali_harian": query_anomali_harian,
        "peta_grid": query_peta_grid,
        "hotspot": query_hotspot,
        "tabel_detail": query_tabel_detail,
        "kualitas_data": query_kualitas_data,
    }
    for nama, fn in uji.items():
        df = fn(con)
        print(f"[OK] {nama:<22} shape={df.shape}")
    print(query_kpi(con))
    print(query_kualitas_data(con))

    # Uji cepat prediksi model Decision Tree
    sample_data = [
        {
            "CreatedDate": "2024-12-26 08:15:00",
            "RequestType": "Bulky Items",
            "RequestSource": "Mobile App",
            "CreatedByUserOrganization": "Self Service",
            "MobileOS": "Android",
            "Anonymous": "No",
            "AddressVerified": "Yes",
            "ZipCode": 90001,
            "Latitude": 34.0522,
            "Longitude": -118.2437,
            "APC": "South Los Angeles APC",
            "CD": 9.0,
            "NCName": "South Park",
            "PolicePrecinct": "SOUTHWEST",
        },
        {
            "CreatedDate": "2024-12-26 10:30:00",
            "RequestType": "Graffiti Removal",
            "RequestSource": "Call",
            "CreatedByUserOrganization": "LASAN",
            "MobileOS": None,
            "Anonymous": "Yes",
            "AddressVerified": "Yes",
            "ZipCode": 90012,
            "Latitude": 34.0614,
            "Longitude": -118.2450,
            "APC": "Central APC",
            "CD": 13.0,
            "NCName": "Chinatown",
            "PolicePrecinct": "CENTRAL",
        },
    ]
    print("\n[OK] Hasil Prediksi Decision Tree:")
    print(predict_status(sample_data))