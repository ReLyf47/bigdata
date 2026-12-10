# Tugas Besar Big Data | Kelompok 8

Pipeline ETL dan ELT untuk analitik laporan kecelakaan lalu lintas Amerika Serikat (Januari 2020–Maret 2023) yang melanjutkan ETL Python Minggu 10 dan ELT Supabase Minggu 11. Eksekusi produksi pada server telah selesai diverifikasi pada **10 Desember 2026** (Airflow DAG `tubes_etl_elt_production`, run `tubes_verified_20261210`) dan seluruh skrip SQLite lokal tetap dipertahankan sebagai baseline eksperimen single-host yang dapat diputar ulang offline.

- **Laporan akhir** — [Laporan Tugas Besar](output/pdf/Laporan_Tugas_Besar_Kelompok_8.pdf)
- **Pemeriksaan instruksi** — [Checklist sesuai nomor baris soal 1–134](CHECKLIST.md)
- **Bukti server produksi** — [Ringkasan status](evidence/production/status.json), [task Airflow](evidence/production/airflow_tasks.json), [ETL Beam](evidence/production/beam_etl.json), [job Airbyte](evidence/production/airbyte_jobs_observed.json), [verifikasi raw](evidence/production/raw_verification.json), [eksekusi dbt](evidence/production/dbt_elt.json), [audit kesamaan PostgreSQL](evidence/production/postgres_verification.json), [verifikasi dashboard](evidence/production/dashboard_verification.json), dan [screenshot verifikasi Airflow](evidence/production/screenshots/)
- **Panduan integrasi server** — [production/README.md](production/README.md)
- **Dashboard** — [Panduan dua dashboard Apache Superset (ETL & ELT)](dashboard/README.md) dan [hasil uji 6 visual & 3 filter pada Supabase](dashboard/verification.json)
- **Baseline lokal SQLite (tambahan)** — [Benchmark 3 putaran SQLite](evidence/benchmark.json) serta [hasil delapan query](evidence/query_results.json)

## Arsitektur Pipeline Produksi

![Arsitektur Pipeline Produksi](output/pdf/architecture.png)

1. **Sumber & Snapshot Bersama (`TuBes/runtime/source/`)**:
   - `us_accidents_sample.csv` (`296.927` baris × `46` kolom, `122.079.516` byte) dari arsip `us-accidents.zip` (`7.728.394` rekaman) dengan filter deterministik tahun 2020–2023 dan `crc32(ID) % 16 == 0`, ditambah `128` baris asli yang diputar ulang utuh untuk menguji deduplikasi. Dipublikasikan melalui Git HTTPS (`codex/tubes-sources` pada `ReLyf47/bigdata`) untuk Airbyte File source.
   - `nhtsa_api_live.json` (`8.798` rekaman × `9` atribut, `1.677.560` byte) dari NHTSA Crash API.
2. **Pipeline ETL (Airflow → Apache Beam → Supabase `tubes_etl`)**:
   - `production/beam_etl.py` menyalin input mentah ke `runtime/production/etl/lake/` (`4,101 s`), membersihkan, mengimputasi median, membatasi outlier Tukey `1,5 × IQR`, menormalisasi min-max, melakukan encoding cuaca `0`–`6`, menggabungkan konteks fatal NHTSA per negara bagian–tahun, serta menghitung fitur turunan di Pandas/Beam (`7,541 s`), lalu memuat `296.799` baris × `18` kolom fakta dan `3` tabel dimensi ke schema `tubes_etl` (`27,041 s`; total task Airflow `44,342 s`).
3. **Pipeline ELT (Airflow → Airbyte Cloud → Supabase `tubes_raw` → dbt → `tubes_elt`)**:
   - Airbyte Cloud (`production/airbyte.py`) memuat data mentah tanpa preprocessing ke `tubes_raw.tubes_raw_raw__stream_tubes_accidents` (`296.927` baris JSONB; job `119061119`, `PT4M5S`) dan `tubes_raw.tubes_raw_raw__stream_tubes_nhtsa` (`1` payload JSONB berisi `8.798` objek `Results`; job `119061467`, `PT1M47S`).
   - `production/execute.py dbt` menjalankan `dbt run` (`tubes_staging` view SQL `164,357 s`), `dbt run-operation publish_elt` (`tubes_elt` star schema `73,988 s`), dan `dbt test` (`warehouse_integrity`, `131,833 s`).
4. **Verifikasi & Dashboard**:
   - `compare_every_row_and_analytics` (`38,257 s`) memverifikasi 8 aturan kualitas, PK/FK star schema, `0` selisih pada `296.799` baris fakta × `18` kolom (delta maksimum `2,22e-16`), `0` selisih pada `dim_date` (`1.129`), `dim_state` (`53`), dan `dim_weather` (`7`), serta hasil identik di seluruh `8` query `analysis.sql`.
   - Apache Superset menyediakan dua dashboard terpisah (`tubes-mobilitas-etl` dan `tubes-mobilitas-elt`) yang membaca langsung `tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents` memakai role read-only `tubes_dashboard`.

## Bukti Visual Verifikasi

- **Airflow UI ([evidence/production/screenshots/](evidence/production/screenshots/))**:
  - [Daftar DAG (`01_airflow_dags_list.png`)](evidence/production/screenshots/01_airflow_dags_list.png) · [Grid DAG (`02_airflow_dag_grid.png`)](evidence/production/screenshots/02_airflow_dag_grid.png) · [Graph DAG (`03_airflow_dag_graph.png`)](evidence/production/screenshots/03_airflow_dag_graph.png)
  - [Log Beam ETL (`04_airflow_log_beam_etl.png`)](evidence/production/screenshots/04_airflow_log_beam_etl.png) · [Log Airbyte Cloud (`05_airflow_log_airbyte.png`)](evidence/production/screenshots/05_airflow_log_airbyte.png) · [Log dbt ELT (`06_airflow_log_dbt_elt.png`)](evidence/production/screenshots/06_airflow_log_dbt_elt.png) · [Log Audit Per Baris (`07_airflow_log_compare_audit.png`)](evidence/production/screenshots/07_airflow_log_compare_audit.png)
- **Apache Superset Dual Dashboard**:
  - **ETL**: [Baseline ETL](dashboard/dashboard_etl.png) · [Filtered ETL](dashboard/dashboard_etl_filtered.png)
  - **ELT**: [Baseline ELT](dashboard/dashboard_elt.png) · [Filtered ELT](dashboard/dashboard_elt_filtered.png)

## Uji Unit, Diagram, dan Pembuatan PDF

```bash
TuBes/.venv/bin/python TuBes/test_cleaning.py -v
TuBes/production/dbt_tubes/.runtime/dbt-venv/bin/python -m unittest discover -s TuBes/production -p "test_*.py" -v
dot -Tpng -Gdpi=185 TuBes/architecture.dot -o TuBes/output/pdf/architecture.png
TuBes/.venv/bin/python TuBes/report.py
```

Untuk menjalankan baseline lokal SQLite secara offline (`TuBes/runtime/etl.sqlite` dan `elt.sqlite`):

```bash
TuBes/.venv/bin/python TuBes/run.py --runs 3
```

## Kamus Skema Warehouse (`tubes_etl` dan `tubes_elt`)

| Tabel | PK | Isi |
|---|---|---|
| `fact_accident` | `accident_id` | Waktu, severity, jarak dan suhu hasil pembersihan, fitur turunan, serta konteks NHTSA. FK `date_key`, `state_code`, `weather_key` menuju dimensi. |
| `dim_date` | `date_key` | Tanggal ISO, tahun, bulan, hari dalam minggu (`0` = Senin). |
| `dim_state` | `state_code` | Kode USPS dan nama negara bagian. Referensi `ref_state` memetakan USPS ke FIPS dari NHTSA. |
| `dim_weather` | `weather_key` | Kode cuaca `0`–`6` untuk Unknown, Clear, Cloudy, Rain, Snow, Fog, Other. |

| Kolom fakta (`18` kolom) | Makna |
|---|---|
| `accident_id`, `date_key`, `state_code`, `weather_key` | Kunci laporan, tanggal, negara bagian, dan grup cuaca. |
| `start_time`, `end_time` | Waktu lokal dari Kaggle, `TIMESTAMP WITHOUT TIME ZONE`. |
| `severity` | Skala `1`–`4` tingkat dampak gangguan lalu lintas pada Kaggle. |
| `distance_mi`, `temperature_f` | Jarak dampak (mil) dan suhu (`°F`), setelah imputasi median dan pembatasan Tukey `1,5 × IQR`. |
| `duration_min`, `crash_hour`, `is_weekend`, `rush_hour` | Selisih menit, jam mulai, indikator Sabtu/Minggu, dan indikator hari kerja jam `07–09` atau `16–18`. |
| `distance_norm`, `temperature_norm` | Normalisasi min-max pada nilai hasil pembersihan. |
| `nhtsa_fatal_cases`, `nhtsa_fatalities`, `nhtsa_fatalities_per_case` | Jumlah kasus fatal, korban meninggal, dan rasio korban per kasus per negara bagian–tahun (`NULL` bila tidak tercakup). |

`dashboard_accidents` menyajikan fakta dan atribut dimensi untuk Superset. Gunakan `nhtsa_state_year_context` untuk menjumlahkan kasus fatal lintas negara bagian atau tahun karena angka tersebut berulang pada fakta Kaggle. Tahun 2023 hanya mencakup tiga bulan (`Januari–Maret`), dan cakupan NHTSA terbatas pada Alabama dan Virginia.

Sumber publik dan definisi data tersedia di [US Accidents – Kaggle](https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents), [NHTSA Crash API](https://crashviewer.nhtsa.dot.gov/crashviewer/CrashAPI/), dan [NHTSA FARS](https://www.nhtsa.gov/crash-data-systems/fatality-analysis-reporting-system).
