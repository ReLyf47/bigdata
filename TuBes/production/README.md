# Integrasi Pipeline Server Produksi

Pipeline server **Kelompok 8** telah selesai dijalankan dan diverifikasi pada **10 Desember 2026** melalui Airflow DAG `tubes_etl_elt_production` (run `tubes_verified_20261210`) di `http://100.110.57.7:8080`, terhubung ke proyek Supabase PostgreSQL dedicated `tubes-bigdata-k8` (`rzixiqphbzelsomjtwld`, `ap-southeast-2`, PostgreSQL 17.12).

Seluruh bukti aktual server tersimpan di [evidence/production/](../evidence/production/):
- [status.json](../evidence/production/status.json) — status penyelesaian akhir dan ringkasan seluruh pemeriksaan.
- [airflow_tasks.json](../evidence/production/airflow_tasks.json) — status keempat task Airflow (`success`) dan durasi masing-masing.
- [beam_etl.json](../evidence/production/beam_etl.json) — log extract, audit transformasi Pandas/Beam, durasi load COPY ke `tubes_etl`, dan 8 aturan validasi.
- [airbyte_jobs_observed.json](../evidence/production/airbyte_jobs_observed.json) dan [airbyte_jobs.json](../evidence/production/airbyte_jobs.json) — metadata job Airbyte Cloud CSV (`119061119`, `PT4M5S`, `296.927` baris, `328.442.913` byte) dan JSON (`119061467`, `PT1M47S`, `1` payload, `1.519.194` byte).
- [raw_verification.json](../evidence/production/raw_verification.json) — verifikasi `information_schema` dan kecocokan multiset seluruh `296.927 × 46` nilai CSV (termasuk `128` duplikat dan nilai kosong) serta kesamaan mendalam `8.798` objek JSON NHTSA.
- [dbt_elt.json](../evidence/production/dbt_elt.json) — durasi `dbt run` (`164,357 s`), `publish_elt` (`73,988 s`), `dbt test` (`131,833 s`), dan validasi `tubes_elt`.
- [postgres_verification.json](../evidence/production/postgres_verification.json) — audit 8 aturan mutu pada `tubes_etl` dan `tubes_elt`, PK/FK star schema, `0` selisih dari `296.799` baris × `18` kolom fakta (toleransi `1e-6`), `0` selisih pada `3` dimensi, ukuran schema, dan kesamaan `8` query analitik.
- [dashboard_verification.json](../evidence/production/dashboard_verification.json) — verifikasi read-only Superset pada kedua dashboard (`tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents`) beserta kesetaraan ETL = ELT.

## Arsitektur Eksekusi Server

1. **ETL (`etl_beam_to_supabase`, `44,342 s`)**: Apache Airflow mengeksekusi `production/beam_etl.py` dengan Apache Beam `DirectRunner` (`Python 3.12`, `apache-beam 2.59.0`, `pandas 2.1.4`). Tahap extract menyalin snapshot tetap ke `runtime/production/etl/lake/` (`4,101 s`), Pandas melakukan deduplikasi, imputasi median, clipping Tukey `1,5 × IQR`, normalisasi min-max, encoding cuaca, join NHTSA, serta 5+ fitur turunan (`7,541 s`), lalu `production/postgres.py` memuat hasil ke schema `tubes_etl` via `COPY` (`27,041 s`).
2. **ELT Extract & Load (`elt_airbyte_to_supabase_raw`)**: `production/airbyte.py` memicu dua koneksi Airbyte Cloud (File HTTPS ke branch `codex/tubes-sources` pada `ReLyf47/bigdata`, CSV dengan `{"dtype": "string", "keep_default_na": false}`, mode `full_refresh_overwrite`) menuju schema `tubes_raw`:
   - `tubes_raw.tubes_raw_raw__stream_tubes_accidents` (`296.927` baris JSONB; job `119061119`, `PT4M5S`).
   - `tubes_raw.tubes_raw_raw__stream_tubes_nhtsa` (`1` payload JSONB berisi `8.798` rekaman `Results`; job `119061467`, `PT1M47S`).
   - Checkpoint per run (`runtime/production/airbyte-*.json`) memastikan retry Airflow (`4,209 s` pada try ke-3 setelah penyelarasan nama tabel raw dari `information_schema`) memakai ulang job Airbyte yang sudah sukses tanpa membuat sinkronisasi duplikat.
3. **ELT Transform & Test (`elt_dbt_transform_and_test`, `377,382 s` task / `376,634 s` internal)**: `production/execute.py dbt` menjalankan `/home/airflow/dbt-venv/bin/dbt` untuk:
   - `dbt run` (`164,357 s`): membangun view SQL `stg_tubes_accidents`, `stg_tubes_nhtsa`, dan `tubes_clean` pada schema `tubes_staging` (0 MB penyimpanan permanen).
   - `dbt run-operation publish_elt` (`73,988 s`): mengevaluasi `tubes_clean` satu kali ke temp table transaksi lalu mengisi `dim_state`, `dim_date`, `dim_weather`, dan `fact_accident` pada schema `tubes_elt`.
   - `dbt test` (`131,833 s`): menjalankan `tests/warehouse_integrity.sql` lalu `validate("tubes_elt")`.
4. **Audit Per Baris & Analitik (`compare_every_row_and_analytics`, `38,257 s`)**: `production/execute.py verify` memeriksa 8 aturan kualitas di kedua schema, melakukan `FULL JOIN` pada seluruh `296.799` baris × `18` kolom (`0` selisih, delta maksimum `2,22e-16`), membandingkan seluruh 3 dimensi via `EXCEPT` (`0` selisih), mencatat PK/FK dari `information_schema.table_constraints`, dan memastikan keluaran identik pada seluruh `8` query `analysis.sql`.

## Pemisahan Schema dan Ukuran Database

Pengujian sebelumnya pada proyek lama `oijoxqstduwxbjlwcjqt` mengalami kegagalan recovery WAL akibat disk penuh (`1,98 GB / 2,00 GB` dari gabungan schema Minggu 11, data raw, dan retry WAL). Untuk menjaga batas Free Tier Supabase tetap aman, proyek baru `rzixiqphbzelsomjtwld` didedikasikan khusus untuk TuBes dengan pemisahan schema (`tubes_raw` `411 MB`, `tubes_etl` `62 MB`, `tubes_elt` `58 MB`, total DB `542 MB`, `tubes_staging` sebagai view `0 MB`) serta menjeda ketiga DAG terjadwal lama Minggu 10/11 di Airflow.

## Konfigurasi Server dan Dashboard Read-Only

- Server `/home/user/etl-nhtsa` memasang folder `TuBes` di `/opt/airflow/scripts/TuBes`, DAG di `/opt/airflow/dags/tubes_dag.py`, serta variabel environment `SUPABASE_DB_URI`, `AIRBYTE_CLIENT_ID`, dan `AIRBYTE_CLIENT_SECRET` di `.env` (jangan pernah mencetak atau melakukan commit rahasia).
- `python -m production.dashboard_role` membuat role PostgreSQL `tubes_dashboard` dengan `default_transaction_read_only = on` serta hak `USAGE` dan `SELECT` terbatas pada `tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents` (menolak `tubes_raw`, `tubes_staging`, dan operasi tulis/DDL), lalu menyimpan DSN terisolasi ke `runtime/dashboard_connection.json` (mode `0600`, diabaikan Git).
- Untuk menjalankan kedua dashboard Superset (`tubes-mobilitas-etl` dan `tubes-mobilitas-elt`) ke Supabase PostgreSQL, baca DSN dari `runtime/dashboard_connection.json` ke `TUBES_DASHBOARD_PG_DSN` lalu jalankan `bash dashboard/superset.sh provision` dan `serve`. Untuk menjalankan ulang demo lokal SQLite yang tetap dipertahankan, tetapkan `TUBES_DASHBOARD_BACKEND=sqlite`.

## Screenshot Verifikasi Airflow (`../evidence/production/screenshots/`)

| Berkas | Cakupan Verifikasi |
|---|---|
| [01_airflow_dags_list.png](../evidence/production/screenshots/01_airflow_dags_list.png) | Daftar DAG Airflow (`tubes_etl_elt_production` aktif hijau `success`; 3 DAG Minggu 10/11 berstatus paused). |
| [02_airflow_dag_grid.png](../evidence/production/screenshots/02_airflow_dag_grid.png) | Tampilan Grid DAG untuk run `tubes_verified_20261210` dengan keempat task hijau `success`. |
| [03_airflow_dag_graph.png](../evidence/production/screenshots/03_airflow_dag_graph.png) | Tampilan Graph DAG menunjukkan dependensi 4 task produksi seluruhnya hijau `success`. |
| [04_airflow_log_beam_etl.png](../evidence/production/screenshots/04_airflow_log_beam_etl.png) | Log task `etl_beam_to_supabase`: extract CSV (`296.927`) + JSON (`8.798`), transform (`296.799 × 18`), COPY ke `tubes_etl`, exit code `0`. |
| [05_airflow_log_airbyte.png](../evidence/production/screenshots/05_airflow_log_airbyte.png) | Log task `elt_airbyte_to_supabase_raw`: job Airbyte Cloud `119061119` & `119061467` berstatus `succeeded`, exit code `0`. |
| [06_airflow_log_dbt_elt.png](../evidence/production/screenshots/06_airflow_log_dbt_elt.png) | Log task `elt_dbt_transform_and_test`: `dbt run` (`PASS=3`), `publish_elt`, dan `dbt test` (`warehouse_integrity` `PASS=1`), exit code `0`. |
| [07_airflow_log_compare_audit.png](../evidence/production/screenshots/07_airflow_log_compare_audit.png) | Log task `compare_every_row_and_analytics`: `rows_matched: 296799`, `different_rows: 0`, seluruh `8` pemeriksaan kualitas `true`, exit code `0`. |
