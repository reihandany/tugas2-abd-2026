"""Backend analitik LA 311: DuckDB (cleaning + query SQL) -> hasil Polars.

Alur:
    Parquet mentah (data/raw/2024.parquet, tidak diubah)
    -> DuckDB view `laporan` (cleaning + kolom turunan dihitung saat query)
    -> agregasi SQL -> hasil berupa Polars DataFrame -> Streamlit/Plotly

Tidak ada file hasil cleaning yang ditulis: file mentah dibaca langsung
oleh DuckDB (kolom yang tidak dipakai tidak ikut dibaca dari disk).

Semua fungsi query_* menerima `filters` (opsional) sehingga filter dashboard
(tanggal, kategori, wilayah, status) otomatis berlaku di semua grafik.

PEMETAAN KE PROPOSAL (Bagian 5 - Rencana Tampilan Dashboard):
    [RENCANA 1] Header & Key Metrics KPI
    [RENCANA 2] Filter Interaktif (Sidebar)
    [RENCANA 3] Tab 1 - Tren Temporal
    [RENCANA 4] Tab 2 - Analisis Distribusi & Anomali
    [RENCANA 5] Tab 3 - Peta Wilayah / Spasial
    [RENCANA 6] Tab 4 - Tabel Data Detail
    [PENDUKUNG] Bukan tampilan dashboard (dokumentasi / optimasi)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import polars as pl

# ---------------------------------------------------------------------------
# Konfigurasi
# ---------------------------------------------------------------------------
RAW_PATH = Path("data/raw/2024.parquet")
AGG_PATH = Path("data/processed/agg_daily.parquet")  # opsional (export_agregat)

TAHUN_DATA = 2024  # batas "laporan selesai" pada query masuk vs selesai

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
            -- TODO: cek dulu daftar Status asli di data (lihat catatan nomor 3),
            -- lalu lengkapi CASE ini supaya tidak ada yang jatuh ke 'Lainnya'.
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


def get_connection(materialize: bool = False) -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB dengan `laporan` = data mentah yang sudah dibersihkan.

    materialize=False (default): `laporan` berupa VIEW, data dibaca dari parquet
        saat query (hemat memori).
    materialize=True: `laporan` disalin ke tabel in-memory sekali di awal
        (query lebih cepat, memakai lebih banyak RAM).
    """
    if not RAW_PATH.exists():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {RAW_PATH}")

    con = duckdb.connect(database=":memory:")
    sumber = RAW_PATH.as_posix()

    kolom = {
        baris[0]
        for baris in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{sumber}')"
        ).fetchall()
    }
    kurang = KOLOM_WAJIB - kolom
    if kurang:
        raise ValueError(
            f"Kolom berikut tidak ada di {RAW_PATH}: {sorted(kurang)}. "
            "Pastikan file adalah dataset LA 311 asli."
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
# FILTER SIDEBAR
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
# Dipakai untuk mengisi pilihan filter: slider tanggal, dropdown kategori,
# dropdown wilayah, dan dropdown status.
# ===========================================================================
def query_rentang_tanggal(con):
    """[RENCANA 2] Batas min/max tanggal untuk slider rentang tanggal."""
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
# Total Reports, Closed Reports, Open Reports, Completion Rate
# ===========================================================================
def query_total_laporan(con, filters: Filters | None = None):
    """[RENCANA 1] Total Reports (versi ringan, hanya total + jumlah unik)."""
    return _run(con, """
        SELECT COUNT(*) AS total_laporan,
               COUNT(DISTINCT SRNumber) AS laporan_unik
        FROM f
    """, filters)


def query_kpi(con, filters: Filters | None = None):
    """[RENCANA 1] Semua kartu KPI header dalam satu query.

    Mengikuti SEMUA filter dashboard (tanggal, kategori, wilayah, status),
    jadi KPI berubah sesuai filter yang dipilih.

    Kolom -> kartu di dashboard:
        total_laporan        -> Total Laporan
        laporan_selesai      -> Laporan Selesai (Closed)
        laporan_terbuka      -> Laporan Terbuka (Open)
        laporan_dibatalkan   -> Laporan Dibatalkan (Cancelled)
        laporan_dialihkan    -> Laporan Dialihkan (Referred Out)
        completion_rate_pct  -> Completion Rate
        laporan_lainnya, laporan_unik, median_hari -> info tambahan (caption)

    Completion Rate = Closed / (Closed + Open). Cancelled, Referred Out, dan
    Lainnya tidak masuk penyebut, jadi konsisten dengan kartu Closed dan Open.
    Catatan: jika filter status dipilih (misalnya Closed), status lain bernilai
    0 sehingga completion rate menjadi 100% (atau kosong jika tidak ada Open).
    Total = selesai + terbuka + dibatalkan + dialihkan + lainnya.
    """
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
    """[RENCANA 1] Pendukung KPI: distribusi status (tabel/caption di bawah KPI).

    per_grup=True memakai status_group (kelompok).
    """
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
# Line chart bulanan, tren harian, moving average, masuk vs selesai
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
    """[RENCANA 3] Perbandingan laporan masuk vs selesai per bulan.

    Catatan: 'selesai' dihitung dari laporan yang dibuat dalam filter dan
    ditutup (Closed) sebelum akhir TAHUN_DATA, dikelompokkan menurut bulan
    ClosedDate. Tulis penjelasan ini di caption grafik.
    """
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
    """[RENCANA 3] Tambahan: pola laporan per jam (opsional, di luar proposal)."""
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
# Top 10 jalan, donut kategori, stacked bar kategori x status,
# kategori per jalan, durasi penyelesaian, anomali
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
# Peta persebaran lat/long, distribusi wilayah administratif, hotspot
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
    """[RENCANA 5] Distribusi per wilayah (NC): jumlah, completion rate, centroid.

    Completion rate di sini memakai penyebut Closed + Open, sama dengan KPI.
    """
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
# Nomor laporan, tanggal, jalan, jenis, status, departemen, tanggal selesai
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
# [PENDUKUNG] PEMERIKSAAN KUALITAS DATA (untuk dokumentasi cleaning)
# Tidak tampil di dashboard utama; dipakai untuk laporan / lampiran.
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