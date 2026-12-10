# Dashboard Apache Superset (ETL dan ELT)

Implementasi dashboard membangun **dua dashboard Apache Superset terpisah** yang masing-masing terhubung langsung secara **read-only** ke warehouse ETL dan ELT pada Supabase PostgreSQL proyek `tubes-bigdata-k8` (`rzixiqphbzelsomjtwld`):

1. **Dashboard ETL — `Kecelakaan Lalu Lintas AS — ETL`** (`/superset/dashboard/tubes-mobilitas-etl/`): membaca langsung `tubes_etl.dashboard_accidents` melalui koneksi `TuBes · Warehouse ETL` (`dataset`: `dashboard_accidents_etl`).
2. **Dashboard ELT — `Kecelakaan Lalu Lintas AS — ELT`** (`/superset/dashboard/tubes-mobilitas-elt/`): membaca langsung `tubes_elt.dashboard_accidents` melalui koneksi `TuBes · Warehouse ELT` (`dataset`: `dashboard_accidents_elt`).

Keduanya memakai role terisolasi `tubes_dashboard` (`default_transaction_read_only = on`, hak `SELECT` terbatas pada `tubes_etl.dashboard_accidents` dan `tubes_elt.dashboard_accidents`, dan ditolak pada operasi tulis/DDL maupun schema `tubes_raw` dan `tubes_staging`).

Masing-masing dashboard menyajikan tiga KPI (`Total kecelakaan`, `Rata-rata durasi (menit)`, `Persentase tingkat 4`), tren kecelakaan bulanan (`39` bulan), distribusi tingkat dampak (`1`–`4`), dan perbandingan `10` negara bagian dengan jumlah kecelakaan tertinggi, lengkap dengan tiga filter interaktif (**Tahun**, **Negara bagian**, **Tingkat dampak**).

> **Mode offline SQLite tetap dipertahankan:** Untuk menguji ulang demo lokal SQLite pada kedua warehouse (`runtime/etl.sqlite` dan `runtime/elt.sqlite`), tetapkan `export TUBES_DASHBOARD_BACKEND=sqlite` sebelum `provision`.

## Menjalankan pada Warehouse PostgreSQL (Supabase)

Dari direktori `TuBes/dashboard` setelah `production/dashboard_role.py` membuat `TuBes/runtime/dashboard_connection.json`:

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
export TUBES_DASHBOARD_BACKEND=postgres
export TUBES_DASHBOARD_PG_DSN="$(python -c 'import json; print(json.load(open("../runtime/dashboard_connection.json"))["dsn"])')"
bash superset.sh provision   # atau `bash superset.sh init` untuk runtime baru
bash superset.sh serve
```

Buka kedua dashboard dengan login akun lokal (`tubes`, atau atur sandi via `bash superset.sh reset-password --username tubes`):
- **Dashboard ETL:** [Kecelakaan Lalu Lintas AS — ETL](http://127.0.0.1:8088/superset/dashboard/tubes-mobilitas-etl/)
- **Dashboard ELT:** [Kecelakaan Lalu Lintas AS — ELT](http://127.0.0.1:8088/superset/dashboard/tubes-mobilitas-elt/)

## Hasil Verifikasi Produksi (ETL & ELT)

Pengujian end-to-end dengan Apache Superset `6.1.0` + Chromium headless ([verification.json](verification.json) dan [dashboard_verification.json](../evidence/production/dashboard_verification.json)):

- **Enforcement Read-Only:** `SHOW default_transaction_read_only` bernilai `on`; percobaan `CREATE TABLE` pada `tubes_etl` dan `tubes_elt` ditolak dengan `ReadOnlySqlTransaction: cannot execute CREATE TABLE in a read-only transaction`; pembacaan `tubes_raw` maupun `tubes_staging` ditolak dengan `InsufficientPrivilege`.
- **Kesetaraan Dashboard ETL dan ELT (`etl_equals_elt: true`):**
  - **Baseline (tanpa filter):** pada kedua dashboard, `6/6` visual merespons HTTP `200` dengan `0` error browser; query Superset membaca `tubes_etl.dashboard_accidents` (ETL) dan `tubes_elt.dashboard_accidents` (ELT); menampilkan `296.799` kecelakaan, rata-rata durasi `636,8` menit (`636,767821`), persentase tingkat 4 `2,4%` (`2,386464%`), `39` bulan, distribusi tingkat `1`–`4`, dan `10` negara bagian teratas (`CA` tertinggi `67.270`).
  - **Filter interaktif (`crash_year = 2022`, `state_code = 'CA'`, `severity = 4`):** setelah menekan **Apply filters** pada kedua dashboard, `6/6` visual merespons HTTP `200` dan menampilkan `202` kecelakaan, rata-rata durasi `1.041,7` menit (`1041,679538`), `100,0%` tingkat 4, `12` bulan di tahun 2022, dan `CA: 202`. Seluruh angka pada dashboard ETL maupun ELT cocok 100% terhadap kueri PostgreSQL langsung dan identik satu sama lain.

- **Tangkapan layar ETL:** [Baseline ETL](dashboard_etl.png) · [Filter ETL](dashboard_etl_filtered.png)
- **Tangkapan layar ELT:** [Baseline ELT](dashboard_elt.png) · [Filter ELT](dashboard_elt_filtered.png)

```sql
SELECT COUNT(*), AVG(duration_min), AVG(CASE WHEN severity = 4 THEN 1.0 ELSE 0.0 END)
FROM tubes_etl.dashboard_accidents  -- atau tubes_elt.dashboard_accidents
WHERE crash_year = 2022 AND state_code = 'CA' AND severity = 4;
```

Rujukan [instalasi Apache Superset dari PyPI](https://superset.apache.org/docs/installation/pypi/) dan [konfigurasi Apache Superset](https://superset.apache.org/docs/configuration/configuring-superset/).
