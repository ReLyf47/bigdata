# Dashboard Apache Superset

Dashboard **Kecelakaan Lalu Lintas AS** menyajikan tiga KPI, tren bulanan, distribusi tingkat dampak, dan perbandingan 10 negara bagian berdasarkan jumlah kecelakaan. Filter Tahun, Negara bagian, dan Tingkat dampak berlaku pada keenam visual. Tingkat dampak 1–4 mengikuti skala gangguan lalu lintas di US Accidents.

Superset menjalankan query langsung pada view `dashboard_accidents` di `../runtime/elt.sqlite`. Koneksi SQLite menggunakan `mode=ro`. Superset menyimpan konfigurasi visual serta akun lokal di `dashboard/runtime/superset.sqlite`.

## Menjalankan

Dari direktori `TuBes/dashboard`, jalankan perintah berikut setelah pipeline membuat warehouse ELT. Gunakan Python 3.11 melalui `uv`.

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
bash superset.sh init
bash superset.sh serve
```

Isi kredensial admin lokal saat perintah `init` memintanya. Masuk dengan kredensial tersebut dan buka [Kecelakaan Lalu Lintas AS](http://127.0.0.1:8088/superset/dashboard/tubes-mobilitas/). Pilih nilai pada satu atau lebih filter dan klik **Apply filters**.

`init` dijalankan sekali untuk runtime baru. Workspace pengujian sudah memiliki akun lokal `tubes`. Untuk menetapkan kata sandi sendiri pada workspace tersebut, jalankan `bash superset.sh reset-password --username tubes`, lalu `bash superset.sh serve` jika server belum berjalan.

Perintah `bash superset.sh provision` menerapkan ulang definisi dashboard dan dataset pada runtime yang sudah diinisialisasi. `SUPERSET_PORT=8089 bash superset.sh serve` mengubah port bila diperlukan. Server demo mendengarkan pada `127.0.0.1`.

## Mengulang pemeriksaan

Saat semua filter kosong, KPI jumlah kecelakaan menampilkan **296.799** baris. Setelah memilih tahun **2022**, negara bagian **CA**, dan tingkat dampak **4**, tekan **Apply filters**. Dashboard menampilkan **202** kecelakaan dan **100,0%** tingkat dampak 4. Hasil dan cakupan verifikasi tersedia di [verification.json](verification.json).

[Tangkapan layar dashboard](dashboard.png) · [Tangkapan layar setelah filter diterapkan](dashboard_filtered.png)

```sql
SELECT COUNT(*), AVG(duration_min), AVG(severity = 4)
FROM dashboard_accidents
WHERE crash_year = 2022 AND state_code = 'CA' AND severity = 4;
```

Rujukan [instalasi Apache Superset dari PyPI](https://superset.apache.org/docs/installation/pypi/) dan [konfigurasi Apache Superset](https://superset.apache.org/docs/configuration/configuring-superset/).
