# PANDUAN EKSEKUSI ELT PIPELINE & SUPABASE (MINGGU 11)
**Tugas Minggu 11 — Mata Kuliah Big Data**  
**Kelompok 8:**  
- Alif Akbar Arraiyan (101032330121)  
- Farid Yusron Syabani (101032300192)  

Implementasi Minggu 11 menjalankan arsitektur ELT Minggu 9 secara penuh:
**Apache Airflow 2.10.2 (`100.110.57.7`) → Airbyte Cloud (`File HTTPS`) → Supabase PostgreSQL `oijoxqstduwxbjlwcjqt` (skema `raw` JSONB) → `dbt-postgres` (skema `staging` views → skema `analytics` tables) → Power BI**.

---

## 1. Struktur Deliverable Minggu 11

```
tugas/minggu11/
├── README_ELT_SUPABASE.md
├── Tugas_Minggu11_Kelompok8/
│   ├── PowerBI/
│   │   ├── BigData.pbip                  # Proyek Power BI Desktop (PBIP) 2 halaman
│   │   ├── BigData.Report/               # Definisi visual PBIR (US Accidents & NHTSA Fatal Cases)
│   │   └── BigData.SemanticModel/        # Model semantik TMDL ke skema `analytics` Supabase
│   ├── Source_Code/
│   │   ├── ELT_Pipeline.ipynb            # Notebook verifikasi lokal (SQLite) & audit ELT
│   │   ├── postgres_elt_transform.sql    # SQL referensi ekuivalen model dbt PostgreSQL
│   │   ├── powerbi_analytics_query.pq    # Power Query M ke skema `analytics` Supabase
│   │   ├── airflow_dags/
│   │   │   └── nhtsa_elt_dag.py          # DAG Apache Airflow (`nhtsa_elt_airbyte_dbt_pipeline`)
│   │   ├── dbt_nhtsa/                    # Proyek dbt-postgres (seed, staging, marts, tests)
│   │   └── server_infra/                 # Dockerfile (/home/airflow/dbt-venv) & docker-compose.yaml
│   ├── Dataset/
│   │   ├── raw_dataset.csv               # 266,656 baris raw
│   │   ├── raw_nhtsa_api_cases.csv       # 8,798 kasus API mentah
│   │   ├── transformed_dataset.csv       # 266,656 baris x 27 kolom analytics
│   │   ├── nhtsa_api_cases.csv           # 8,779 kasus x 12 kolom analytics
│   │   └── supabase_local.db             # Cermin SQLite lokal (raw_* & analytics_*)
│   ├── Documentation/
│   │   ├── Dokumentasi_ELT.pdf
│   │   ├── Dokumentasi_ELT.docx
│   │   └── elt_metrics.json
│   └── Screenshots/
│       ├── 01_extract_airbyte_sources.png ... 09_diagram_implementation.png
│       └── pipeline_log.txt
└── Tugas_Minggu11_Kelompok8.zip
```

---

## 2. Konfigurasi Infrastruktur Live (Production)

### A. Supabase PostgreSQL (`faridys28@gmail.com's Project`, Ref: `oijoxqstduwxbjlwcjqt`)
- **Host (Session Pooler IPv4):** `aws-1-ap-southeast-2.pooler.supabase.com`
- **Port:** `5432` | **Database:** `postgres` | **User:** `postgres.oijoxqstduwxbjlwcjqt` | **SSL:** `require`
- **Skema & Tabel:**
  - `raw.raw_raw__stream_accidents_raw` (266.656 baris JSONB dari Airbyte)
  - `raw.raw_raw__stream_nhtsa_api_cases_raw` (1 payload JSONB berisi 8.798 objek `Results` dari Airbyte)
  - `raw.nhtsa_states` (53 entitas referensi state dari `dbt seed`)
  - `staging.stg_accidents` & `staging.stg_nhtsa_api_cases` (view ekstraksi JSONB)
  - `analytics.accidents` (266.656 baris × 27 kolom, checksum `Severity` = `576.217`)
  - `analytics.nhtsa_api_cases` (8.779 baris × 12 kolom, checksum `St_Case` = `2.269.732.984`)

### B. Airbyte Cloud (`faridys74@gmail.com`)
- **Destination:** `Supabase PostgreSQL Raw` (`9eabb36c-621e-4869-b8af-0210113087b0`, `Disable Final Tables`, internal/default schema `raw`).
- **Connection 1:** `NHTSA Crash API Raw JSON → Supabase PostgreSQL Raw` (`0a3a8e3f-cdb3-45e5-80f5-99b5dd95d7a0`).
- **Connection 2:** `Kaggle US Accidents 2020-2024 Raw → Supabase PostgreSQL Raw` (`924677f4-76ad-470a-a551-90f0baa2ceb7`).

### C. Apache Airflow + dbt (`100.110.57.7:8080`, `~/etl-nhtsa`)
- `Dockerfile` menambahkan `/home/airflow/dbt-venv` (`dbt-postgres`) agar tidak bentrok dengan `apache-beam==2.59.0`.
- DAG `nhtsa_elt_airbyte_dbt_pipeline` mengeksekusi berurutan:
  `[trigger_airbyte_nhtsa_api, trigger_airbyte_kaggle_accidents] >> verify_raw_layer_in_supabase >> dbt_seed_and_run >> dbt_test_and_audit`.
- Eksekusi live (`manual__2026-11-28T15:22:31.326207+00:00`) selesai **00:04:00** dengan **23/23 `dbt test` PASS**.

### D. Power BI (Skema `analytics`)
- Proyek Power BI Project (`.pbip`) siap pakai tersedia di `Tugas_Minggu11_Kelompok8/PowerBI/BigData.pbip` (2 halaman: **US Accidents Analytics** dari `analytics.accidents` dan **NHTSA Fatal Cases** dari `analytics.nhtsa_api_cases`).
- Buka `PowerBI/BigData.pbip` di **Power BI Desktop (Windows)**, klik **Refresh**, lalu masukkan kredensial PostgreSQL (`aws-1-ap-southeast-2.pooler.supabase.com`, Database `postgres`, User `postgres.oijoxqstduwxbjlwcjqt`), atau gunakan **Get Data → PostgreSQL database** dengan skrip `Source_Code/powerbi_analytics_query.pq`.
