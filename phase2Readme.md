## 7. Referensi fungsi query

### Daftar isi

| Bagian | Isi |
|---|---|
| [7.1 Opsi filter](#71-opsi-filter) | Pilihan nilai untuk filter |
| [7.2 KPI dan ringkasan](#72-kpi-dan-ringkasan) | Angka ringkasan dan distribusi status |
| [7.3 Tren waktu](#73-tren-waktu) | Bulanan, harian, pola hari dan jam |
| [7.4 Distribusi dan kinerja](#74-distribusi-dan-kinerja) | Kategori, jalan, instansi, durasi, anomali |
| [7.5 Spasial](#75-spasial) | Grid, sampel titik, wilayah, hotspot |
| [7.6 Data rinci (pagination)](#76-data-rinci-pagination) | Tabel laporan per halaman |
| [7.7 Lain-lain](#77-lain-lain) | Kualitas data dan ekspor agregat |

---

### 7.1 Opsi filter

| Fungsi | Kolom hasil | Keterangan |
|---|---|---|
| `query_rentang_tanggal` | `tanggal_min`, `tanggal_max` | Batas tanggal data |
| `query_opsi_kategori` | `kategori`, `total_laporan` | Urut terbanyak |
| `query_opsi_wilayah` | `wilayah`, `total_laporan` | Urut abjad |
| `query_opsi_status` | `status_group`, `total_laporan` | Urut terbanyak |

### 7.2 KPI dan ringkasan

| Fungsi | Parameter | Kolom hasil | Keterangan |
|---|---|---|---|
| `query_kpi` | — | `total_laporan`, `laporan_selesai`, `laporan_terbuka`, `laporan_dibatalkan`, `laporan_dialihkan`, `completion_rate_pct`, `median_hari`, `rata_rata_hari` | 1 baris |
| `query_total_laporan` | — | `total_laporan`, `laporan_unik` | 1 baris |
| `query_distribusi_status` | `per_grup=False` | `status`, `total_laporan`, `persentase` | `per_grup=True` memakai `status_group`, bukan `Status` asli |

### 7.3 Tren waktu

| Fungsi | Parameter | Kolom hasil | Keterangan |
|---|---|---|---|
| `query_tren_bulanan` | — | `bulan`, `total_laporan` | Urut waktu |
| `query_tren_harian` | — | `tanggal`, `total_laporan`, `ma_7`, `ma_30` | Hanya hari yang punya laporan |
| `query_masuk_vs_selesai` | — | `bulan`, `masuk`, `selesai` | `FULL JOIN` bulan masuk dan bulan selesai; yang kosong diisi 0 |
| `query_pola_hari` | — | `urut`, `hari`, `total_laporan` | `urut` ISO 1 (Senin) – 7 (Minggu); `hari` berbahasa Indonesia |
| `query_pola_jam` | — | `jam`, `total_laporan` | `jam` 0–23 |
| `query_tren_top_kategori` | `n=5` | `bulan`, `kategori`, `total_laporan` | Tren bulanan n kategori terbanyak |

### 7.4 Distribusi dan kinerja

| Fungsi | Parameter | Kolom hasil | Keterangan |
|---|---|---|---|
| `query_top_10_jalan` | `n=10` | `nama_jalan`, `total_laporan` | Jalan `'Unknown'` dikecualikan |
| `query_distribusi_kategori` | — | `kategori`, `total_laporan`, `persentase` | Semua kategori |
| `query_kategori_donut` | `top_n=5` | `kategori`, `total_laporan`, `persentase` | Sisanya digabung jadi `'Others'` |
| `query_kategori_status` | `n=10` | `kategori`, `status_group`, `total_laporan` | n kategori teratas × status |
| `query_kategori_per_jalan` | `n_jalan=10` | `nama_jalan`, `kategori`, `total_laporan` | Komposisi kategori di n jalan teratas |
| `query_distribusi_owner` | — | `departemen`, `kode`, `total_laporan`, `persentase` | `departemen` = `owner_name`, `kode` = `Owner` |
| `query_durasi_per_kategori` | `min_laporan=100` | `kategori`, `n_selesai`, `rata_rata_hari`, `median_hari`, `p90_hari` | Urut rata-rata terlama |
| `query_durasi_per_owner` | `min_laporan=100` | `departemen`, `n_selesai`, `rata_rata_hari`, `median_hari` | Urut rata-rata terlama |
| `query_anomali_harian` | `z_min=3.0` | `tanggal`, `total_laporan`, `z_score` | Hanya hari dengan `\|z\| > z_min`; urut z-score tertinggi |

> `min_laporan` membuang grup dengan `n_selesai` di bawah ambang agar rata-rata tidak menyesatkan karena sampel kecil.

### 7.5 Spasial

| Fungsi | Parameter | Kolom hasil | Keterangan |
|---|---|---|---|
| `query_peta_grid` | `desimal=2` | `lat`, `lon`, `total_laporan` | 2 desimal ≈ 1 km, 3 desimal ≈ 100 m |
| `query_peta_sampel` | `n=20000` | `SRNumber`, `lat`, `lon`, `kategori`, `status_group` | Sampel acak (seed 42), konsisten untuk filter yang sama |
| `query_distribusi_wilayah` | `sertakan_unknown=True` | `wilayah`, `total_laporan`, `completion_rate_pct`, `lat`, `lon` | `lat`/`lon` = rata-rata koordinat laporan di wilayah itu |
| `query_hotspot` | `n=20`, `desimal=3` | `lat`, `lon`, `total_laporan` | Grid dengan laporan terbanyak |
| `query_distribusi_zip` | — | `zipcode`, `total_laporan` | `zipcode` kosong dikecualikan |
| `query_distribusi_apc` | — | `area_perencanaan`, `total_laporan` | |

> Baris dengan `Latitude` atau `Longitude` kosong dikeluarkan dari `query_peta_grid`, `query_peta_sampel`, dan `query_hotspot`.

### 7.6 Data rinci (pagination)

| Fungsi | Parameter | Hasil | Keterangan |
|---|---|---|---|
| `query_tabel_detail` | `limit=100`, `offset=0` | `nomor_laporan`, `tanggal_laporan`, `nama_jalan`, `jenis_pengaduan`, `status`, `departemen`, `tanggal_penyelesaian` | Urut `CreatedDate DESC, SRNumber` |
| `query_jumlah_baris` | — | `int` | Total baris hasil filter, untuk menghitung jumlah halaman |

### 7.7 Lain-lain

| Fungsi | Parameter | Hasil | Keterangan |
|---|---|---|---|
| `query_kualitas_data` | — | `pemeriksaan`, `jumlah` | Tanpa filter, mencakup seluruh dataset |
| `export_agregat` | `out_path=data/processed/agg_daily.parquet` | `Path` file yang ditulis | Agregasi harian ke Parquet (ZSTD). Kolom: `created_month`, `created_day`, `kategori`, `status_group`, `owner_name`, `nc_name`, `n`, `rata_rata_hari` |