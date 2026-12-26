"""Unit test untuk src/queries.py (Proyek LA 311 2024).

Jalankan dari akar repo:
    python -m pytest -q

Memakai tabel `laporan` kecil buatan sendiri (in-memory DuckDB) agar bisa
berjalan cepat di GitHub Actions tanpa mengakses Hugging Face.
"""

from datetime import date

import duckdb
import pytest

from src import queries as q


@pytest.fixture
def con():
    con = duckdb.connect(database=":memory:")
    con.execute("""
        CREATE TABLE laporan AS
        SELECT
            'SR-' || LPAD(CAST(range AS VARCHAR), 4, '0')         AS SRNumber,
            TIMESTAMP '2024-01-01 08:00:00'
                + INTERVAL (range % 10) DAYS                      AS CreatedDate,
            TIMESTAMP '2024-01-01 08:00:00'
                + INTERVAL (range % 10) DAYS                      AS UpdatedDate,
            CASE
                WHEN range % 4 = 0 THEN TIMESTAMP '2024-01-01 08:00:00'
                    + INTERVAL (range % 10 + 2) DAYS
                ELSE NULL
            END                                                   AS ClosedDate,
            DATE '2024-01-01' + INTERVAL (range % 10) DAYS        AS created_day,
            DATE_TRUNC('month', DATE '2024-01-01'
                + INTERVAL (range % 10) DAYS)                     AS created_month,
            CASE
                WHEN range % 3 = 0 THEN 'Bulky Items'
                WHEN range % 3 = 1 THEN 'Graffiti Removal'
                ELSE 'Illegal Dumping'
            END                                                   AS RequestType,
            CASE
                WHEN range % 4 = 0 THEN 'Closed'
                WHEN range % 4 = 1 THEN 'Open'
                WHEN range % 4 = 2 THEN 'Cancelled'
                ELSE 'Referred Out'
            END                                                   AS Status,
            CASE
                WHEN range % 4 = 0 THEN 'Closed'
                WHEN range % 4 = 1 THEN 'Open'
                WHEN range % 4 = 2 THEN 'Cancelled'
                ELSE 'Referred Out'
            END                                                   AS status_group,
            CASE WHEN range % 2 = 0 THEN 'LASAN' ELSE 'OCB' END   AS Owner,
            CASE
                WHEN range % 2 = 0 THEN 'LA Sanitation'
                ELSE 'Office of Community Beautification'
            END                                                   AS owner_name,
            'Mobile App'                                          AS RequestSource,
            CASE
                WHEN range % 5 = 0 THEN 'Unknown'
                ELSE 'N MAIN ST'
            END                                                   AS street_full,
            CASE
                WHEN range % 2 = 0 THEN 'Downtown'
                ELSE 'Hollywood'
            END                                                   AS nc_name,
            'Central'                                             AS apc,
            90012                                                 AS zipcode,
            34.05 + (range % 5) * 0.01                            AS Latitude,
            -118.24 - (range % 5) * 0.01                          AS Longitude,
            CASE
                WHEN range % 4 = 0 THEN 2.0
                ELSE NULL
            END                                                   AS duration_days,
            1.0                                                   AS nilai_metrik
        FROM range(20)
    """)
    return con


def test_kpi_hitung_total_dan_completion_rate(con):
    """Total 20 laporan: 5 Closed, 5 Open, 5 Cancelled, 5 Referred Out -> completion rate 50%."""
    hasil = q.query_kpi(con)
    assert hasil.height == 1
    assert hasil["total_laporan"][0] == 20
    assert hasil["laporan_selesai"][0] == 5
    assert hasil["laporan_terbuka"][0] == 5
    assert hasil["laporan_dibatalkan"][0] == 5
    assert hasil["laporan_dialihkan"][0] == 5
    assert hasil["completion_rate_pct"][0] == pytest.approx(50.0)


def test_kpi_dengan_filter_wilayah_dan_tanggal(con):
    """Filter rentang tanggal 1–5 Jan 2024 dan wilayah 'Downtown' menyaring baris dengan benar."""
    flt = q.Filters(
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 5),
        nc_name="Downtown",
    )
    hasil = q.query_total_laporan(con, filters=flt)
    # 0, 2, 4 (genap = Downtown) dalam 10 hari pertama (range % 10 < 5)
    assert hasil["total_laporan"][0] == 6


def test_tren_harian_terurut_dan_ada_moving_average(con):
    """Tren harian menghasilkan 10 hari terurut dan kolom ma_7, ma_30."""
    hasil = q.query_tren_harian(con)
    assert hasil.height == 10
    assert hasil["tanggal"].is_sorted()
    assert {"ma_7", "ma_30"}.issubset(set(hasil.columns))


def test_distribusi_kategori_total_100_persen(con):
    """Persentase seluruh kategori berjumlah sekitar 100%."""
    hasil = q.query_distribusi_kategori(con)
    assert hasil.height == 3
    assert hasil["total_laporan"].sum() == 20
    assert hasil["persentase"].sum() == pytest.approx(100.0, abs=0.1)


def test_top_10_jalan_dan_pagination_detail(con):
    """Jalan 'Unknown' tidak masuk peringkat, dan pagination membatasi jumlah baris."""
    top_jalan = q.query_top_10_jalan(con)
    assert "Unknown" not in top_jalan["nama_jalan"].to_list()
    assert top_jalan["total_laporan"].sum() == 16

    halaman_1 = q.query_tabel_detail(con, limit=5, offset=0)
    assert halaman_1.height == 5
    assert q.query_jumlah_baris(con) == 20