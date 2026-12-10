# Pemeriksaan Instruksi Per Baris (Soal 1–134)

**Status pipeline server (10 Desember 2026):** **LULUS & SELESAI**. Seluruh empat task pada Airflow DAG `tubes_etl_elt_production` (run `tubes_verified_20261210`) berstatus `success`, Supabase proyek `tubes-bigdata-k8` (`rzixiqphbzelsomjtwld`) sehat (`542 MB`), isi `tubes_raw` tervalidasi penuh baris demi baris terhadap snapshot, `dbt run` + `publish_elt` + `dbt test` lulus, perbandingan seluruh `296.799` baris × `18` kolom + `3` dimensi + `8` query PostgreSQL mencatat **0 selisih**, dan dua dashboard Apache Superset terhubung langsung secara *read-only* ke `tubes_etl.dashboard_accidents` (ETL) dan `tubes_elt.dashboard_accidents` (ELT). Bukti produksi tersimpan di [evidence/production/](evidence/production/), sementara skrip serta benchmark SQLite lokal (`evidence/benchmark.json`) tetap dipertahankan sebagai baseline single-host offline.

Nomor mengikuti teks soal asli baris 1–134. **Lulus** menunjukkan implementasi dan verifikasi dengan bukti nyata.

## Baris 1–57 | Informasi Umum, Tujuan, Topik, Dataset, dan Arsitektur

| Baris | Butir | Status dan bukti |
|---|---|---|
| 1–3 | Judul, cakupan proyek, dan informasi umum | Dicatat di halaman 1 [laporan akhir](output/pdf/Laporan_Tugas_Besar_Kelompok_8.pdf). |
| 4 | Mata kuliah Big Data | Dicatat di halaman 1 laporan akhir. |
| 5 | Bentuk Tugas Besar | Dicatat di halaman 1 laporan akhir. |
| 6 | Individu atau kelompok (maksimal 2 mahasiswa) | Kelompok 8: Alif Akbar Arraiyan (`101032330121`) dan Farid Yusron Syabani (`101032300192`), halaman 1 laporan. |
| 7 | Batas waktu pengumpulan | Dicatat di halaman 1 laporan: Kamis, 31 Desember 2026 pukul 21.00 WIB. |
| 8–9 | Judul dan pengantar tujuan tugas | Dicatat; bukti pemenuhan tiap tujuan ada pada baris 10–16. |
| 10 | Merancang arsitektur pengolahan data berskala besar | Lulus — diagram sistem pada [architecture.dot](architecture.dot) dan halaman 2 laporan; ekstraksi snapshot memindai `7.728.394` rekaman arsip secara streaming (`runtime/source/manifest.json`). |
| 11 | Mengimplementasikan dua pendekatan pipeline ETL dan ELT | Lulus — ETL (`production/beam_etl.py` → `tubes_etl`) dan ELT (`production/airbyte.py` → `tubes_raw` → `production/dbt_tubes/` → `tubes_elt`) pada [airflow_tasks.json](evidence/production/airflow_tasks.json); implementasi lokal `etl.py` & `elt.py` tetap tersedia. |
| 12 | Mengelola data multisumber dan multiformat secara konsisten | Lulus — CSV Kaggle US Accidents dan JSON NHTSA Crash API pada snapshot bersama (`raw_verification.json` & `beam_etl.json`). |
| 13 | Transformasi lanjut (cleaning, standardisasi, enrichment, validasi) | Lulus — audit transformasi pada [beam_etl.json](evidence/production/beam_etl.json), model dbt [dbt_tubes/models/](production/dbt_tubes/models/), dan 8 aturan validasi di [postgres_verification.json](evidence/production/postgres_verification.json). |
| 14 | Memuat data ke warehouse dengan skema jelas dan terdokumentasi | Lulus — [production/warehouse.sql](production/warehouse.sql) (`fact_accident` + `dim_date`, `dim_state`, `dim_weather`), PK/FK pada `postgres_verification.json`, kamus skema di [README.md](README.md) dan halaman 2 laporan. |
| 15 | Dashboard analitik interaktif terhubung langsung ke warehouse | Lulus — dua dashboard Apache Superset `6.1.0` (`tubes-mobilitas-etl` & `tubes-mobilitas-elt`) membaca langsung `tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents` via role *read-only* `tubes_dashboard` ([dashboard_verification.json](evidence/production/dashboard_verification.json)). |
| 16 | Analisis komparatif ETL dan ELT dari eksperimen nyata | Lulus — pengukuran waktu & ukuran schema aktual pada server produksi ([airflow_tasks.json](evidence/production/airflow_tasks.json), [beam_etl.json](evidence/production/beam_etl.json), [airbyte_jobs_observed.json](evidence/production/airbyte_jobs_observed.json), [dbt_elt.json](evidence/production/dbt_elt.json)) disertai baseline 3 putaran SQLite lokal ([benchmark.json](evidence/benchmark.json)). |
| 17–18 | Pilihan topik / studi kasus | Dipilih **Analitik Transportasi dan Mobilitas Perkotaan** (baris 21). |
| 19–20 | E-commerce/retail dan perilaku platform digital | Opsi lain (tidak dipilih). |
| 21 | Analitik Transportasi dan Mobilitas Perkotaan | Dipilih — studi laporan kecelakaan lalu lintas AS (Januari 2020–Maret 2023) dan konteks fatal NHTSA. |
| 22–30 | Opsi IoT, kesehatan, pendidikan, keuangan, energi, media sosial, manufaktur, pariwisata, pertanian | Opsi lain (tidak dipilih). |
| 31 | Konteks permasalahan dan tujuan analitik dijelaskan singkat | Lulus — halaman 1 laporan menjelaskan konteks gangguan mobilitas, volume laporan, tingkat keparahan, sebaran wilayah, konteks fatal, serta konsistensi ETL vs ELT. |
| 32–33 | Judul dan pengantar spesifikasi dataset | Dicatat; bukti pemenuhan syarat ada pada baris 34–48. |
| 34 | Jumlah data minimal 200.000 baris setelah preprocessing | Lulus — tepat `296.799` baris fakta pada `tubes_etl.fact_accident` dan `tubes_elt.fact_accident` (`postgres_verification.json`). |
| 35 | Jumlah kolom minimal 12 kolom | Lulus — `18` kolom fakta terdokumentasi pada `fact_accident` (`postgres_verification.json`). |
| 36 | Berasal dari minimal dua sumber berbeda | Lulus — dataset Kaggle US Accidents (file CSV) dan snapshot NHTSA Crash API (API JSON). |
| 37 | (Opsional) Minimal dua format berbeda | Terpenuhi — format CSV (`us_accidents_sample.csv`) dan JSON (`nhtsa_api_live.json`). |
| 38–39 | Kandungan dataset: kolom numerik | Lulus — `Severity`, `Distance(mi)`, dan `Temperature(F)` pada CSV; `Fatals` pada JSON. |
| 40 | Kolom kategorikal | Lulus — `State` dan `Weather_Condition`. |
| 41 | Kolom tanggal/waktu | Lulus — `Start_Time`, `End_Time`, dan `CrashDate` (epoch ms `/Date(...)/`). |
| 42 | Missing value | Lulus — `6.733` nilai suhu kosong dan `6.791` kondisi cuaca kosong pada input mentah CSV (terverifikasi utuh di `raw_verification.json`, ditangani menjadi `6.729` imputasi median dan `6.785` kode `0 Unknown` setelah deduplikasi). |
| 43 | Duplicate data | Lulus — `128` baris asli CSV diputar ulang identik, dipertahankan di `tubes_raw` (`raw_verification.json`), dan terdeteksi sebagai duplikat ID saat deduplikasi di ETL maupun ELT. |
| 44 | Minimal satu kolom ID sebagai PK atau FK | Lulus — `accident_id` sebagai `PRIMARY KEY` pada `fact_accident`, disertai 3 `FOREIGN KEY` (`date_key`, `state_code`, `weather_key`) ke dimensi (`postgres_verification.json`). |
| 45–48 | Augmentasi/generasi bila data awal kecil, metode, alasan, potensi bias/keterbatasan | Tidak berlaku karena arsip awal berisi `7.728.394` rekaman; halaman 1 laporan tetap menjelaskan metode sampling deterministik (`crc32(ID) % 16 == 0`), replay `128` duplikat, serta keterbatasan cakupan (2023 hanya Jan–Mar; NHTSA hanya AL dan VA). |
| 49–50 | Judul dan diagram arsitektur sistem | Lulus — [architecture.dot](architecture.dot) dan Gambar 1 halaman 2 laporan akhir. |
| 51 | Sumber data pada diagram | Lulus — node Kaggle US Accidents CSV dan NHTSA Crash API JSON serta snapshot `codex/tubes-sources`. |
| 52 | Pipeline ETL pada diagram | Lulus — Airflow `tubes_etl_elt_production` → Data Lake ETL → Apache Beam DirectRunner + Pandas → `tubes_etl`. |
| 53 | Pipeline ELT pada diagram | Lulus — Airflow → Airbyte Cloud (`File HTTPS`) → `tubes_raw` → `dbt-postgres` (`tubes_staging` views → `publish_elt`) → `tubes_elt`. |
| 54 | Data lake pada diagram | Lulus — node Data Lake ETL (`runtime/production/etl/lake/`) dan layer raw `tubes_raw` JSONB di Supabase. |
| 55 | Data warehouse pada diagram | Lulus — schema `tubes_etl` dan `tubes_elt` di Supabase PostgreSQL (`fact_accident` + 3 dimensi + views). |
| 56 | Dashboard analitik pada diagram | Lulus — dua node Apache Superset (role *read-only* `tubes_dashboard`) membaca langsung `tubes_etl.dashboard_accidents` (ETL) dan `tubes_elt.dashboard_accidents` (ELT). |
| 57 | Alur data, peran tiap komponen, dan penyertaan di laporan | Lulus — panah berarah, label komponen, serta tabel tabel/grain pada Gambar 1 dan halaman 2 laporan. |

## Baris 58–108 | Bagian I – Pipeline ETL

| Baris | Butir | Status dan bukti |
|---|---|---|
| 58–61 | Pemisah, judul bagian, dan pengantar Extract | Dicatat; bukti tiap syarat extract ada pada baris 62–72. |
| 62 | Ekstraksi dari minimal dua sumber berbeda | Lulus — `extract_etl_source1()` dan `extract_etl_source2()` dipanggil oleh `ExtractSource` di `production/beam_etl.py` ([beam_etl.json](evidence/production/beam_etl.json)). |
| 63 | Menyimpan seluruh data mentah hasil ekstraksi ke direktori | Lulus — `runtime/production/etl/lake/` pada server menyimpan `us_accidents_sample.csv` dan `nhtsa_api_live.json` (SHA-256 identik dengan manifest). |
| 64–65 | Fungsi Python `extract_etl_source1()` | Lulus — didefinisikan di [sources.py](sources.py) dan dipanggil dari [production/beam_etl.py](production/beam_etl.py). |
| 66 | Fungsi Python `extract_etl_source2()` | Lulus — didefinisikan di [sources.py](sources.py) dan dipanggil dari [production/beam_etl.py](production/beam_etl.py). |
| 67 | Memastikan tidak ada cleaning/transformasi pada tahap extract | Lulus — penyalinan langsung byte-identik dengan verifikasi SHA-256 dan jumlah baris/kolom manifest (`sources.py`). |
| 68–69 | Log proses extract: nama sumber data | Lulus — `extract[].source` pada [beam_etl.json](evidence/production/beam_etl.json). |
| 70 | Log jumlah baris dan kolom | Lulus — `extract[].rows` (`296.927` & `8.798`), `columns` (`46` & `9`), dan daftar `fields` pada `beam_etl.json`. |
| 71 | Log ukuran file atau data | Lulus — `extract[].bytes` (`122.079.516` & `1.677.560` byte) pada `beam_etl.json`. |
| 72 | Log waktu eksekusi extract | Lulus — `extract[].seconds` (`4,042908 s` + `0,058426 s`) pada `beam_etl.json`. |
| 73–75 | Transformasi sebelum load (bobot tertinggi) | Lulus — transformasi dijalankan di `CleanAndJoin` (`etl.transform()`) sebelum `WritePostgres` (`load_etl()`) dipanggil. |
| 76–77 | Data Cleaning: hapus duplikat berdasarkan PK relevan | Lulus — `128` duplikat `ID` Kaggle dihapus dan `11` rekaman NHTSA dengan tanggal sentinel ditolak sebelum deduplikasi `(state_code, crash_year, case_id)` (`beam_etl.json`). |
| 78 | Tangani missing value sesuai tipe data | Lulus — imputasi median numerik (`6.729` suhu), cuaca kosong → `0 Unknown` (`6.785` baris), waktu akhir invalid/negatif diperbaiki ke `start_time`, dan baris tanpa PK/waktu/state/severity valid ditolak; diuji tepi via [test_cleaning.py](test_cleaning.py). |
| 79 | Standarkan format tanggal/waktu | Lulus — timestamp ISO `YYYY-MM-DD HH:MM:SS` (`TIMESTAMP WITHOUT TIME ZONE`) untuk Kaggle dan tahun UTC dari epoch ms `/Date(...)/` untuk NHTSA. |
| 80 | Deteksi dan tangani outlier dengan metode eksplisit | Lulus — batas pagar Tukey `Q1 − 1,5 × IQR` dan `Q3 + 1,5 × IQR` dicatat lengkap pada `beam_etl.json` (`30.554` jarak dan `1.642` suhu dibatasi). |
| 81–82 | Standardisasi nama kolom lowercase dan `snake_case` | Lulus — konversi eksplisit di `etl.py` dan DDL `production/warehouse.sql` menggunakan `lowercase_snake_case`. |
| 83 | Normalisasi minimal dua kolom numerik | Lulus — `distance_norm` dan `temperature_norm` memakai penskalaan min-max pasca-clipping (`[0, 1]`). |
| 84 | Encoding kolom kategorikal | Lulus — `Weather_Condition` dikodekan ke kunci integer `0`–`6` dengan tabel dimensi `dim_weather`. |
| 85 | Konsistensi tipe data setiap kolom | Lulus — DDL PostgreSQL bertipe ketat (`TEXT`, `DATE`, `INTEGER`, `TIMESTAMP`, `DOUBLE PRECISION`) + pemeriksaan tipe kolom aktual via `information_schema.columns` di `postgres.py`. |
| 86–87 | Data Enrichment: gabungkan data beberapa sumber (join/merge) | Lulus — *left join* fakta kecelakaan ke agregat fatal NHTSA berdasarkan `state_code` dan `crash_year` (`18.059` baris cocok). |
| 88 | Buat minimal lima fitur baru relevan | Lulus — `9` fitur turunan: `duration_min`, `crash_hour`, `is_weekend`, `rush_hour`, `distance_norm`, `temperature_norm`, `nhtsa_fatal_cases`, `nhtsa_fatalities`, dan `nhtsa_fatalities_per_case`. |
| 89–90 | Pemisah | Dicatat. |
| 91–92 | Validasi kualitas data minimal enam aturan | Lulus — `8` aturan validasi dijalankan di `production/postgres.py` (`validate`), `warehouse_integrity.sql`, dan `verify.py` ([postgres_verification.json](evidence/production/postgres_verification.json)). |
| 93 | Uniqueness check | Lulus — `count(*) = count(distinct accident_id)` (`296.799 = 296.799`). |
| 94 | Null check | Lulus — `15` kolom wajib non-null dan `3` kolom konteks NHTSA terisi atau kosong bersamaan. |
| 95 | Range check | Lulus — memeriksa rentang `severity`, `distance_mi`, `temperature_f`, `duration_min`, `distance_norm`, `temperature_norm`, serta constraint `CHECK` di DDL. |
| 96 | Datatype consistency | Lulus — `information_schema.columns` pada `tubes_etl.fact_accident` dan `tubes_elt.fact_accident` cocok tepat dengan 18 tipe expected PostgreSQL. |
| 97 | Referential integrity | Lulus — constraint `FOREIGN KEY` di PostgreSQL, `dim_date`/`dim_state`/`dim_weather` terverifikasi, dan jumlah baris `dashboard_accidents` = `fact_accident` (`296.799`). |
| 98 | Distribusi data | Lulus — 4 kelas `severity` terwakili, `49` negara bagian/DC (`>= 30`), `39` bulan (`>= 36`), dan `18.059` cakupan NHTSA (`0 < covered < total`). |
| 99 | Perbaiki aturan yang gagal dan jelaskan perbaikannya | Lulus — tahap transformasi menangani penolakan sentinel, deduplikasi, imputasi, perbaikan `end_time`, dan clipping; validasi akhir membatalkan hasil bila ada aturan gagal, dan skenario perbaikan tepi terverifikasi di [test_cleaning.py](test_cleaning.py). |
| 100–102 | Load hasil transformasi ke data warehouse (PostgreSQL/MySQL/SQLite) | Lulus — dimuat ke Supabase PostgreSQL schema `tubes_etl` via `COPY` (`27,041 s`, [beam_etl.json](evidence/production/beam_etl.json)). |
| 103 | Desain star schema atau snowflake schema | Lulus — star schema pada [production/warehouse.sql](production/warehouse.sql) (1 fakta + 3 dimensi + 1 tabel referensi). |
| 104 | Minimal satu tabel fakta | Lulus — `tubes_etl.fact_accident` (`296.799` baris × `18` kolom). |
| 105 | Minimal satu tabel dimensi | Lulus — `dim_date` (`1.129` baris), `dim_state` (`53` baris), `dim_weather` (`7` baris). |
| 106 | PK dan FK jelas dan terdokumentasi | Lulus — daftar constraint `PRIMARY KEY` dan `FOREIGN KEY` aktual dari `information_schema.table_constraints` tercatat di [postgres_verification.json](evidence/production/postgres_verification.json), [README.md](README.md), dan laporan halaman 2. |
| 107 | Menjalankan minimal delapan query SQL analitik | Lulus — seluruh `8` query di [analysis.sql](analysis.sql) dijalankan di `tubes_etl` dan `tubes_elt` dengan hasil identik ([postgres_verification.json](evidence/production/postgres_verification.json)). |
| 108 | Log proses Load (status dan waktu eksekusi) | Lulus — `load.status = "ok"` dan `load.seconds = 27,040738` pada [beam_etl.json](evidence/production/beam_etl.json), serta `airflow_tasks.json`. |

## Baris 109–121 | Bagian II – Pipeline ELT

| Baris | Butir | Status dan bukti |
|---|---|---|
| 109–111 | Judul ELT, Extract & Load, dan pengantar | Dicatat; bukti tiap syarat ELT ada pada baris 112–121. |
| 112 | Mengambil dataset mentah dari sumber yang sama tanpa preprocessing | Lulus — kedua koneksi Airbyte membaca snapshot tetap yang sama (`codex/tubes-sources`, CSV `reader_options={"dtype":"string","keep_default_na":false}`) tanpa preprocessing ([raw_verification.json](evidence/production/raw_verification.json)). |
| 113 | Memuat langsung ke data lake atau tabel raw di warehouse | Lulus — Airbyte memuat langsung ke `tubes_raw.tubes_raw_raw__stream_tubes_accidents` (`296.927` baris JSONB, `128` duplikat tetap utuh) dan `tubes_raw.tubes_raw_raw__stream_tubes_nhtsa` (`1` payload JSONB berisi `8.798` objek `Results`). |
| 114 | Mendokumentasikan metadata proses load (ukuran dan struktur data) | Lulus — [airbyte_jobs_observed.json](evidence/production/airbyte_jobs_observed.json) mencatat `jobId`, `duration`, `rowsSynced`, `bytesSynced` (`328.442.913` & `1.519.194` byte), serta [raw_verification.json](evidence/production/raw_verification.json) mencatat skema `information_schema.columns` dan verifikasi multiset 100% cocok. |
| 115–116 | Transformasi dilakukan setelah data berada di data warehouse | Lulus — task `elt_dbt_transform_and_test` baru dijalankan oleh Airflow setelah `elt_airbyte_to_supabase_raw` selesai memuat dan memverifikasi tabel raw `tubes_raw`. |
| 117 | Data cleaning dilakukan di dalam warehouse (SQL/Python) | Lulus — model dbt (`stg_tubes_accidents.sql`, `stg_tubes_nhtsa.sql`, `tubes_clean.sql`) mengekstrak JSONB, memvalidasi format timestamp/numerik, deduplikasi via `row_number()`, imputasi median & pembatasan IQR via `percentile_cont` di PostgreSQL. |
| 118 | Penggabungan data antar tabel dilakukan di sisi warehouse | Lulus — `stg_tubes_nhtsa.sql` membongkar array JSONB `Results` via `jsonb_array_elements` dan `tubes_clean.sql` menggabungkannya dengan fakta CSV serta `ref_state` di PostgreSQL. |
| 119 | Melakukan agregasi dan perhitungan metrik analitik | Lulus — `tubes_clean.sql` mengagregasi `nhtsa_fatal_cases`, `nhtsa_fatalities`, dan `nhtsa_fatalities_per_case` per negara bagian–tahun; `monthly_accident_metrics` dan `nhtsa_state_year_context` menyediakan view agregat di `tubes_elt`. |
| 120 | Feature engineering berbasis query atau transformasi warehouse | Lulus — `duration_min`, `distance_norm`, `temperature_norm`, `crash_hour`, `is_weekend`, `rush_hour`, dan metrik NHTSA dihitung seluruhnya dalam query SQL dbt (`tubes_clean.sql` & `publish_elt.sql`). |
| 121 | Pendekatan ELT berbeda dari ETL dan tidak sekadar menyalin hasil ETL | Lulus — Airbyte + dbt bekerja secara independen langsung dari JSONB mentah `tubes_raw` tanpa menyentuh `tubes_etl` atau kode Beam/Pandas; `compare_every_row_and_analytics` membuktikan 0 selisih pada `296.799` baris × `18` kolom, `3` dimensi, dan `8` query ([postgres_verification.json](evidence/production/postgres_verification.json)). |

## Baris 122–134 | Bagian III – Dashboard Analitik

| Baris | Butir | Status dan bukti |
|---|---|---|
| 122–123 | Membangun dashboard analitik dengan tools yang diizinkan | Lulus — Apache Superset `6.1.0`. |
| 124–126 | Power BI, Tableau, Looker Studio | Opsi lain (tidak dipilih untuk TuBes; Power BI digunakan pada tugas Minggu 10/11). |
| 127 | Apache Superset | Dipilih — panduan & konfigurasi di [dashboard/README.md](dashboard/README.md) dan [dashboard/provision.py](dashboard/provision.py). |
| 128 | Persetujuan dosen untuk tools lain | Tidak berlaku karena Apache Superset tercantum langsung pada soal. |
| 129–130 | Terhubung langsung dengan data warehouse | Lulus — dua dashboard Superset terhubung langsung ke view `tubes_etl.dashboard_accidents` (ETL) dan `tubes_elt.dashboard_accidents` (ELT) di Supabase PostgreSQL via role *read-only* `tubes_dashboard` (`default_transaction_read_only = on`, penolakan tulis pada kedua schema serta penolakan akses `tubes_raw`/`tubes_staging` dibuktikan di [dashboard_verification.json](evidence/production/dashboard_verification.json)). |
| 131 | Menampilkan Key Performance Indicators (KPI) | Lulus — 3 KPI identik pada dashboard ETL & ELT: Total kecelakaan (`296.799`), Rata-rata durasi (`636,8` menit / `636,767821`), dan Persentase tingkat 4 (`2,4%` / `2,386464%`). |
| 132 | Menyajikan analisis tren berbasis waktu | Lulus — grafik area tren kecelakaan bulanan (`39` bulan, Januari 2020–Maret 2023) pada kedua dashboard. |
| 133 | Menyajikan distribusi dan perbandingan data | Lulus — donat distribusi tingkat dampak (`1`–`4`) dan grafik batang perbandingan `10` negara bagian tertinggi (`CA` tertinggi `67.270`) pada kedua dashboard. |
| 134 | Memiliki filter interaktif untuk eksplorasi data | Lulus — 3 filter interaktif (`Tahun`, `Negara bagian`, `Tingkat dampak`) pada masing-masing dashboard. Uji kombinasi `2022 + CA + 4` menghasilkan `202` laporan (`1.041,7` menit, `100,0%` tingkat 4, `12` bulan); seluruh 6 visual sebelum dan sesudah filter pada kedua dashboard cocok 100% dengan kueri SQL langsung dan identik (`etl_equals_elt: true`) ([verification.json](dashboard/verification.json), [dashboard_etl.png](dashboard/dashboard_etl.png), [dashboard_etl_filtered.png](dashboard/dashboard_etl_filtered.png), [dashboard_elt.png](dashboard/dashboard_elt.png), [dashboard_elt_filtered.png](dashboard/dashboard_elt_filtered.png)). |
