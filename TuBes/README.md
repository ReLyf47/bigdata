# Tugas Besar Big Data | Kelompok 8

Pipeline ETL dan ELT untuk analitik laporan kecelakaan lalu lintas Amerika Serikat, Januari 2020–Maret 2023. Proyek ini melanjutkan ETL Python Minggu 10 dan transformasi dalam warehouse Minggu 11. Implementasi Tugas Besar memakai SQLite lokal agar kedua pipeline dan dashboard bisa diputar ulang memakai input yang sama.

- **Laporan akhir** — [Laporan Tugas Besar](output/pdf/Laporan_Tugas_Besar_Kelompok_8.pdf)
- **Pemeriksaan instruksi** — [Checklist sesuai nomor baris soal](CHECKLIST.md)
- **Bukti eksekusi** — [Benchmark dan audit kualitas](evidence/benchmark.json) serta [hasil delapan query](evidence/query_results.json)
- **Dashboard** — [Panduan Apache Superset](dashboard/README.md) dan [hasil uji enam visual dan tiga filter](dashboard/verification.json)

## Menjalankan dari root repositori

Butuh Python 3.12 beserta SQLite ≥ 3.37 dengan fungsi JSON dan arsip mentah berikut. Jika Git mengunduh pointer LFS, ambil `data/raw/us-accidents.zip` melalui Git LFS sebelum menjalankan.

```bash
uv venv TuBes/.venv --python 3.12
uv pip install --python TuBes/.venv/bin/python -r TuBes/requirements.txt
TuBes/.venv/bin/python TuBes/run.py --runs 3
```

Saat pertama berjalan, skrip membaca ZIP secara streaming dan membentuk `TuBes/runtime/source/`. CSV berisi rekaman Januari 2020–Maret 2023 yang memenuhi `crc32(ID) % 16 == 0`, dengan 46 kolom asli. Sebanyak 128 rekaman asli diputar ulang secara identik untuk menguji deduplikasi. Snapshot respons NHTSA disalin utuh. Tahap persiapan berada di luar pengukuran dan dapat diulang dengan `--prepare`. Tiap extract menyalin snapshot ke `runtime/lake/etl/` atau `runtime/lake/elt/`, mengumpulkan metadata, dan memverifikasi SHA-256.

Pipeline menghasilkan `TuBes/runtime/etl.sqlite` dan `TuBes/runtime/elt.sqlite`. Masing-masing putaran memakai database baru. Putaran kedua membalik urutan eksekusi. Waktu yang dicatat mencakup extract, transform, dan load. Persiapan snapshot, validasi pasca-load, pembandingan, serta query eksplorasi di luar timer. Gunakan `--runs 1 --evidence TuBes/runtime/quick-check` untuk satu putaran tanpa mengganti bukti yang disertakan. Bukti resmi dicatat di `evidence/` dan sumber data serta database hasil berada di `runtime/`.

Uji kasus tepi dapat diulang dengan `TuBes/.venv/bin/python TuBes/test_cleaning.py -v`. Uji ini mencakup tanggal tidak valid, nilai kosong, waktu akhir negatif, outlier, duplikat pada kedua sumber, dan konteks NHTSA yang tidak tersedia.

Diagram dapat dirender ulang dengan Graphviz. PDF laporan dibangun dari bukti eksekusi yang disertakan.

```bash
dot -Tpng -Gdpi=185 TuBes/architecture.dot -o TuBes/output/pdf/architecture.png
TuBes/.venv/bin/python TuBes/report.py
```

## Cara membaca warehouse

`fact_accident` mempunyai grain satu ID laporan kecelakaan Kaggle. `warehouse.sql` menetapkan PK, FK, tipe, rentang valid, dan indeks. Kedua warehouse memiliki skema analitik yang sama.

| Tabel | PK | Isi |
|---|---|---|
| `fact_accident` | `accident_id` | Waktu, severity, jarak dan suhu hasil pembersihan, fitur, serta konteks NHTSA. FK `date_key`, `state_code`, `weather_key` menuju dimensi. |
| `dim_date` | `date_key` | Tanggal ISO, tahun, bulan, hari dalam minggu (`0` = Senin). |
| `dim_state` | `state_code` | Kode USPS dan nama negara bagian. Referensi Week 11 `ref_state` mengaitkan USPS ke FIPS dari NHTSA. |
| `dim_weather` | `weather_key` | Kode cuaca `0`–`6` untuk Unknown, Clear, Cloudy, Rain, Snow, Fog, Other. |

| Kolom fakta | Makna |
|---|---|
| `accident_id`, `date_key`, `state_code`, `weather_key` | Kunci laporan, tanggal, negara bagian dan grup cuaca. |
| `start_time`, `end_time` | Waktu lokal dari Kaggle, format ISO sampai detik. |
| `severity` | Skala 1–4 untuk tingkat dampak gangguan lalu lintas pada Kaggle. |
| `distance_mi`, `temperature_f` | Jarak dampak dalam mil dan suhu Fahrenheit, setelah imputasi dan pembatasan IQR. |
| `duration_min`, `crash_hour`, `is_weekend`, `rush_hour` | Selisih menit, jam mulai, indikator Sabtu/Minggu, dan indikator hari kerja jam 07–09 atau 16–18. |
| `distance_norm`, `temperature_norm` | Normalisasi min-max pada nilai hasil pembersihan. |
| `nhtsa_fatal_cases`, `nhtsa_fatalities`, `nhtsa_fatalities_per_case` | Jumlah kasus, korban meninggal dan rasio korban per kasus pada snapshot per negara bagian dan tahun. Ketiganya `NULL` saat konteks tidak tersedia. |

`dashboard_accidents` menyajikan fakta dan atribut dimensi untuk Superset. Gunakan `nhtsa_state_year_context` untuk menjumlahkan kasus fatal lintas negara bagian atau tahun karena angka tersebut berulang pada fakta Kaggle. `monthly_accident_metrics` menyediakan agregat bulanan. Tahun 2023 hanya mencakup tiga bulan. Cakupan NHTSA terbatas pada Alabama dan Virginia, dan join menggunakan negara bagian dan tahun, bukan ID insiden.

Sumber publik dan definisi data tersedia di [US Accidents – Kaggle](https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents), [NHTSA Crash API](https://crashviewer.nhtsa.dot.gov/crashviewer/CrashAPI/), dan [NHTSA FARS](https://www.nhtsa.gov/crash-data-systems/fatality-analysis-reporting-system).
