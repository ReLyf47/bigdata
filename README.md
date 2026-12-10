# Big Data — Kelompok 8

Repository mata kuliah **Big Data** (**Kelompok 8**: Alif Akbar Arraiyan & Farid Yusron Syabani) untuk analitik laporan kecelakaan lalu lintas Amerika Serikat (**US Accidents — Kaggle** Januari 2020–Maret 2023 yang diperkaya dengan **NHTSA Crash API**).

**Tugas Besar (`TuBes/`)** telah selesai dijalankan dan diverifikasi pada server produksi pada **10 Desember 2026** (Airflow DAG `tubes_etl_elt_production`, run `tubes_verified_20261210`) dengan arsitektur ganda **ETL** dan **ELT** yang membaca/menulis ke Supabase PostgreSQL terdedikasi serta ditayangkan melalui **dua dashboard Apache Superset** terpisah (`ETL` & `ELT`).

![Arsitektur Pipeline Produksi TuBes](TuBes/output/pdf/architecture.png)

## Navigasi Cepat Tugas Besar (`TuBes/`)

| Dokumen / Direktori | Deskripsi |
|---|---|
| [Ringkasan Tugas Besar (`TuBes/README.md`)](TuBes/README.md) | Ikhtisar arsitektur produksi, perintah verifikasi, dan kamus skema warehouse. |
| [Laporan Akhir PDF (`Laporan_Tugas_Besar_Kelompok_8.pdf`)](TuBes/output/pdf/Laporan_Tugas_Besar_Kelompok_8.pdf) | Laporan lengkap ter-render (6 halaman) beserta diagram, metrik server, dan audit. |
| [Checklist Soal (`TuBes/CHECKLIST.md`)](TuBes/CHECKLIST.md) | Pemetaan butir soal baris 1–134 terhadap implementasi dan bukti aktual. |
| [Panduan Integrasi Server (`TuBes/production/README.md`)](TuBes/production/README.md) | Detail Airflow, Apache Beam, Airbyte Cloud, dbt, pemisahan schema, dan role read-only. |
| [Panduan Dashboard Superset (`TuBes/dashboard/README.md`)](TuBes/dashboard/README.md) | Cara menjalankan & verifikasi 2 dashboard Apache Superset (`ETL` & `ELT`). |
| [Bukti Produksi (`TuBes/evidence/production/`)](TuBes/evidence/production/) | 9 berkas JSON bukti eksekusi nyata dan screenshot UI Airflow. |

## Ringkasan Hasil Produksi Terverifikasi (10 Desember 2026)

| Komponen | Alur & Eksekusi | Hasil Terverifikasi |
|---|---|---|
| **Sumber Data** | `us_accidents_sample.csv` + `nhtsa_api_live.json` | `296.927` baris CSV × `46` kolom (`128` duplikat uji) + `8.798` rekaman JSON NHTSA. |
| **Pipeline ETL** | Airflow → Apache Beam (`DirectRunner`) → Supabase `tubes_etl` | Task `44,342 s` (extract `4,101 s`, transform `7,541 s`, COPY `27,041 s`); **`296.799`** baris × **`18`** kolom, star schema + `ref_state`. |
| **Pipeline ELT (Extract/Load)** | Airflow → Airbyte Cloud (`codex/tubes-sources`) → Supabase `tubes_raw` | Job `119061119` CSV (`PT4M5S`, `296.927` baris JSONB) & `119061467` JSON (`PT1M47S`, `8.798` objek `Results`); multiset cocok 100%. |
| **Pipeline ELT (Transform/Test)** | dbt `run` → `publish_elt` → `dbt test` → Supabase `tubes_elt` | View `tubes_staging` (`164,357 s`, `0 MB` disk), `publish_elt` (`73,988 s`), `dbt test` (`131,833 s`, `warehouse_integrity` **PASS**). |
| **Audit Per Baris & Kualitas** | `compare_every_row_and_analytics` (`38,257 s`) | **`0` selisih** dari `296.799` baris × `18` kolom (delta maks `2,22e-16`), `0` selisih `dim_date` (`1.129`), `dim_state` (`53`), `dim_weather` (`7`), **`8/8`** uji mutu lulus, `18` constraint PK/FK, **`8/8`** query analitik identik. |
| **Dashboard Read-Only** | Apache Superset `6.1.0` (`tubes_dashboard`, `read_only = on`) | 2 dashboard (`tubes-mobilitas-etl` & `tubes-mobilitas-elt`), `6/6` chart HTTP `200`, `0` error, baseline & filter (`2022 + CA + Sev 4`) cocok 100% (`etl_equals_elt: true`). |

### Cuplikan Bukti Visual

| Airflow Graph DAG (`success`) | Audit Log Per Baris (`0` Selisih) |
|---|---|
| ![Airflow DAG Graph](TuBes/evidence/production/screenshots/03_airflow_dag_graph.png) | ![Airflow Audit Log](TuBes/evidence/production/screenshots/07_airflow_log_compare_audit.png) |

| Dashboard Superset — ETL (`tubes_etl`) | Dashboard Superset — ELT (`tubes_elt`) |
|---|---|
| ![Superset Dashboard ETL](TuBes/dashboard/dashboard_etl.png) | ![Superset Dashboard ELT](TuBes/dashboard/dashboard_elt.png) |

## Struktur Folder

```text
bigdata/
├── README.md                  # Halaman utama repository ini
├── TuBes/                     # Tugas Besar: pipeline produksi, dbt, Superset, bukti, & PDF
│   ├── production/            # Airflow DAG, Beam ETL, Airbyte client, dbt_tubes, role read-only
│   ├── dashboard/             # Provisioning & verifikasi dual dashboard Apache Superset (ETL & ELT)
│   ├── evidence/production/   # Bukti JSON aktual server & screenshots/ UI Airflow
│   ├── output/pdf/            # Diagram arsitektur (.png) & Laporan Akhir Tugas Besar (.pdf)
│   ├── CHECKLIST.md           # Verifikasi butir soal 1–134
│   └── ...                    # Baseline SQLite offline tetap dipertahankan (run.py, warehouse.py)
├── script/etl-nhtsa/          # Infrastruktur & DAG referensi Minggu 10–11
├── tugas/
│   ├── minggu10/              # Arsip luaran Tugas Minggu 10 (ETL + Power BI)
│   └── minggu11/              # Arsip luaran Tugas Minggu 11 (ELT + dbt + Power BI)
├── data/                      # Snapshot & dataset sumber/terproses lokal
├── src/                       # Modul ETL & utilitas laporan sebelumnya
└── docs/                      # Dokumentasi & aset arsip minggu sebelumnya
```

## Konfigurasi Supabase PostgreSQL Cloud (Produksi)

Untuk menjaga batas kapasitas Free Tier PostgreSQL dan mengisolasi objek Tugas Besar, proyek lama `oijoxqstduwxbjlwcjqt` telah digantikan oleh proyek aktif terdedikasi **`tubes-bigdata-k8`**:

- **Project Ref**: `rzixiqphbzelsomjtwld` (`ap-southeast-2`, PostgreSQL `17.12`, status **Healthy**)
- **Session Pooler Host / Port / DB**: `aws-1-ap-southeast-2.pooler.supabase.com` · `5432` · `postgres`
- **Pemisahan Schema** (`542 MB` total):
  - `tubes_raw` (`411 MB`): raw JSONB hasil ingest Airbyte Cloud (`tubes_raw_raw__stream_tubes_accidents`, `tubes_raw_raw__stream_tubes_nhtsa`)
  - `tubes_staging` (`0 MB`, view SQL): `stg_tubes_accidents`, `stg_tubes_nhtsa`, `tubes_clean`
  - `tubes_etl` (`62 MB`): warehouse star schema & view `dashboard_accidents` dari Apache Beam ETL
  - `tubes_elt` (`58 MB`): warehouse star schema & view `dashboard_accidents` dari dbt ELT
- **Akses Dashboard Read-Only**: role `tubes_dashboard` (`default_transaction_read_only = on`) hanya diberi `USAGE` & `SELECT` pada `tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents` (tidak diberi akses baca `tubes_raw`/`tubes_staging` maupun write/DDL). DSN runtime & kredensial disimpan lokal di server/runtime (`.env` / `runtime/dashboard_connection.json`) dan tidak pernah di-commit ke Git.

## Panduan Menjalankan

### 1. Uji Unit, Diagram, PDF, dan Dashboard (`TuBes/`)

```bash
TuBes/.venv/bin/python TuBes/test_cleaning.py -v
TuBes/production/dbt_tubes/.runtime/dbt-venv/bin/python -m unittest discover -s TuBes/production -p "test_*.py" -v
dot -Tpng -Gdpi=185 TuBes/architecture.dot -o TuBes/output/pdf/architecture.png
TuBes/.venv/bin/python TuBes/report.py
```

Untuk menjalankan kedua dashboard Apache Superset (`http://127.0.0.1:8088/superset/dashboard/tubes-mobilitas-etl/` dan `.../tubes-mobilitas-elt/`) pada Supabase PostgreSQL setelah `python -m production.dashboard_role` menyiapkan DSN read-only:

```bash
cd TuBes/dashboard
export TUBES_DASHBOARD_BACKEND=postgres
export TUBES_DASHBOARD_PG_DSN="$(python -c 'import json; print(json.load(open("../runtime/dashboard_connection.json"))["dsn"])')"
bash superset.sh provision
bash superset.sh serve
```

Untuk menjalankan ulang baseline lokal SQLite secara offline (`TuBes/runtime/etl.sqlite` & `elt.sqlite`):

```bash
TuBes/.venv/bin/python TuBes/run.py --runs 3
```

### 2. Arsip Minggu 10 & 11 (Power BI Desktop & Notebook)

Arsip tugas minggu sebelumnya tetap tersimpan utuh di [tugas/minggu10](tugas/minggu10) dan [tugas/minggu11](tugas/minggu11) (termasuk panduan ELT di [README_ELT_SUPABASE.md](tugas/minggu11/README_ELT_SUPABASE.md)). Untuk pengguna Windows yang membuka arsip Power BI Desktop:

1. Tarik pembaruan repository: `git pull origin main`.
2. Di **Power BI Desktop**, pilih **Get Data → Text/CSV** ke `Dataset/transformed_dataset.csv` pada folder arsip minggu terkait, atau **Get Data → PostgreSQL database** ke host pooler `aws-1-ap-southeast-2.pooler.supabase.com`, database `postgres`, dengan kredensial masing-masing.
3. Eksekusi ulang notebook lokal Minggu 10 (butuh `pandas`, `numpy`, `nbformat`, `ipykernel`, `nbconvert`, `reportlab`):

```bash
jupyter nbconvert --to notebook --execute \
  tugas/minggu10/Tugas_Minggu10_Kelompok8/Source_Code/ETL_Pipeline.ipynb \
  --output ETL_Pipeline.ipynb --ExecutePreprocessor.timeout=1200
```

## Catatan
- Seluruh angka metrik, durasi, dan audit pada README ini berasal dari eksekusi aktual di server dan terdokumentasi di [TuBes/evidence/production/](TuBes/evidence/production/).
- Kredensial runtime (`SUPABASE_DB_URI`, token Airbyte, sandi role dashboard) tidak pernah disimpan atau di-commit di repository ini.
