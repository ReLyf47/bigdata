# Pemeriksaan instruksi per baris

Nomor mengikuti teks soal yang diberikan. **Lulus** menunjukkan implementasi atau pemeriksaan dengan bukti. Baris judul, pilihan lain, dan kondisi yang tidak muncul juga dipetakan.

## Baris 1–57 | Informasi, tujuan, dataset, dan arsitektur

| Baris | Butir | Status dan bukti |
|---|---|---|
| 1–3 | Judul, cakupan proyek, dan informasi umum | Dicatat di [laporan akhir](output/pdf/Laporan_Tugas_Besar_Kelompok_8.pdf). |
| 4 | Mata kuliah Big Data | Dicatat di halaman 1 laporan. |
| 5 | Bentuk Tugas Besar | Dicatat di halaman 1 laporan. |
| 6 | Individu atau maksimal 2 mahasiswa | Kelompok 8, dua nama dari dokumentasi Minggu 11. |
| 7 | Batas pengumpulan | Dicatat di halaman 1. Kamis, 31 Desember 2026 pukul 21.00 WIB. |
| 8–9 | Judul dan pengantar tujuan | Dicatat. Bukti tiap tujuan ada pada baris 10–16. |
| 10 | Arsitektur pengolahan data | Lulus — diagram halaman 2; pembentukan snapshot membaca 7.728.394 rekaman arsip secara streaming. |
| 11 | Implementasi ETL dan ELT | Lulus — `etl.py`, `elt.py`, `elt_transform.sql`; dua warehouse lokal hasil eksekusi. |
| 12 | Data multisumber dan multiformat | Lulus — CSV Kaggle dan JSON NHTSA, dengan metadata per sumber pada bukti. |
| 13 | Cleaning, standardisasi, enrichment, validasi | Lulus — bukti audit transformasi dan delapan pemeriksaan per pipeline. |
| 14 | Warehouse dan skema terdokumentasi | Lulus — `warehouse.sql`, kamus data pada README, dan halaman 2 laporan. |
| 15 | Dashboard interaktif tersambung ke warehouse | Lulus — Apache Superset, view `dashboard_accidents`, bukti di folder `dashboard/`. |
| 16 | Perbandingan berdasarkan eksperimen | Lulus — tiga putaran aktual, median per tahap dan pembandingan setiap baris pada `evidence/benchmark.json`. |
| 17–18 | Pilih satu studi kasus | Dipilih **Analitik Transportasi dan Mobilitas Perkotaan**. |
| 19–20 | E-commerce/retail dan perilaku platform | Opsi lain. |
| 21 | Transportasi dan mobilitas | Dipilih. Studi laporan kecelakaan lalu lintas di AS. |
| 22–30 | Opsi IoT, kesehatan, pendidikan, keuangan, energi, media sosial, manufaktur, pariwisata, pertanian | Opsi lain. |
| 31 | Konteks masalah dan tujuan analitik | Lulus — halaman 1 laporan menjelaskan tren, dampak gangguan lalu lintas, wilayah, dan konteks fatal. |
| 32–33 | Judul dan pengantar spesifikasi dataset | Dicatat. Bukti tiap syarat ada di baris 34–48. |
| 34 | Minimal 200.000 baris setelah preprocessing | Lulus — 296.799 baris per warehouse, `validation.minimum_size`. |
| 35 | Minimal 12 kolom | Lulus — fakta 18 kolom, `validation.minimum_size`. |
| 36 | Minimal dua sumber | Lulus — Kaggle US Accidents dan snapshot NHTSA Crash API. |
| 37 | Minimal dua format (opsional) | Terpenuhi — CSV dan JSON. |
| 38–39 | Kandungan dataset, kolom numerik | Lulus — `Severity`, `Distance(mi)` dan `Temperature(F)` pada CSV. |
| 40 | Kolom kategorikal | Lulus — `State` dan `Weather_Condition`. |
| 41 | Kolom tanggal/waktu | Lulus — `Start_Time`, `End_Time`, `CrashDate`. |
| 42 | Missing value | Lulus — data mentah memuat nilai kosong; audit mencatat imputasi dan kategori Unknown. |
| 43 | Data duplikat | Lulus — 128 baris sumber asli diputar ulang identik dan terdeteksi sebagai ID duplikat. |
| 44 | ID yang bisa menjadi PK/FK | Lulus — `ID` menjadi `fact_accident.accident_id` (PK), dengan 3 FK ke dimensi. |
| 45–48 | Augmentasi/generasi bila data awal kecil, beserta metode, alasan, dan bias | Tidak berlaku karena arsip awal 7.728.394 baris. Laporan tetap menjelaskan metode sampling, tujuan replay duplikat, dan keterbatasan cakupan. |
| 49–50 | Judul, diagram arsitektur sistem | Lulus — `architecture.dot` dan diagram halaman 2 laporan. |
| 51 | Sumber data pada diagram | Lulus — node Kaggle dan NHTSA Crash API. |
| 52 | Pipeline ETL pada diagram | Lulus — extract → lake → Pandas → SQLite. |
| 53 | Pipeline ELT pada diagram | Lulus — extract → lake → raw SQLite → SQL → star schema SQLite. |
| 54 | Data lake pada diagram | Lulus — direktori CSV dan JSON mentah per pipeline. |
| 55 | Data warehouse pada diagram | Lulus — SQLite untuk fakta dan dimensi pada kedua alur. |
| 56 | Dashboard pada diagram | Lulus — Apache Superset membaca view warehouse ELT. |
| 57 | Alur, peran, dan diagram pada laporan | Lulus — panah berarah, label per tahap, dan tabel grain pada halaman 2. |

## Baris 58–108 | Pipeline ETL

| Baris | Butir | Status dan bukti |
|---|---|---|
| 58–61 | Pemisah, judul bagian, dan pengantar extract | Dicatat. Bukti extract ada di baris 62–72. |
| 62 | Extract dari dua sumber | Lulus — kedua file pada `runs.etl[].extract`. |
| 63 | Simpan data mentah hasil extract di direktori | Lulus — `runtime/lake/etl/` berisi CSV dan JSON. |
| 64–65 | Fungsi `extract_etl_source1()` | Lulus — didefinisikan di `sources.py` dan dipanggil oleh `run.py`. |
| 66 | Fungsi `extract_etl_source2()` | Lulus — didefinisikan di `sources.py` dan dipanggil oleh `run.py`. |
| 67 | Extract tanpa cleaning/transformasi | Lulus — penyalinan file dan SHA-256 yang sama dengan manifest input. |
| 68–69 | Log extract dan nama sumber | Lulus — `extract[].source` pada bukti setiap putaran. |
| 70 | Log jumlah baris dan kolom | Lulus — `extract[].rows`, `extract[].columns`, `extract[].fields`. |
| 71 | Log ukuran sumber | Lulus — `extract[].bytes`. |
| 72 | Log waktu extract | Lulus — `extract[].seconds`. |
| 73–75 | Transform sebelum load dan pengantar tahap | Lulus — `etl.transform()` membentuk fakta di Python sebelum warehouse dibuat dan `etl.load()` dipanggil. |
| 76–77 | Cleaning dan hapus duplikat PK | Lulus — Kaggle berdasarkan ID dan NHTSA berdasarkan FIPS–tahun UTC–`St_Case`, dengan jumlah penghapusan dicatat. |
| 78 | Tangani missing value sesuai tipe | Lulus — median numerik, cuaca Unknown, waktu akhir diperbaiki ke waktu awal bila invalid, tolakan untuk kunci/waktu awal/severity invalid. Uji tepi ada di `test_cleaning.py`. |
| 79 | Standarkan tanggal/waktu | Lulus — ISO sampai detik untuk Kaggle dan tahun UTC dari epoch milidetik untuk NHTSA. |
| 80 | Deteksi dan tangani outlier | Lulus — batas Tukey 1,5 × IQR; kuartil dan jumlah nilai yang dibatasi dicatat. |
| 81–82 | Standardisasi nama lowercase dan snake_case | Lulus — konversi eksplisit di Pandas; kolom warehouse memakai lowercase snake_case. |
| 83 | Normalisasi minimal dua kolom | Lulus — `distance_norm` dan `temperature_norm` memakai min-max. |
| 84 | Encoding kategori | Lulus — kategori cuaca dikodekan 0–6 dengan kamus `dim_weather`. |
| 85 | Konsistensi tipe | Lulus — konversi numerik dan tanggal, SQLite `STRICT`, serta pemeriksaan `typeof`. |
| 86–87 | Enrichment melalui join multisumber | Lulus — left join sampel Kaggle ke agregat NHTSA berdasarkan negara bagian dan tahun. |
| 88 | Minimal lima fitur | Lulus — durasi, jam mulai, akhir pekan, jam sibuk, dua nilai normalisasi, dan tiga metrik konteks NHTSA. |
| 89–90 | Pemisah | Dicatat. |
| 91–92 | Validasi kualitas, minimal enam aturan | Lulus — delapan aturan pada `verify.py`, diperiksa di kedua warehouse pada setiap putaran. |
| 93 | Uniqueness check | Lulus — `count(*) = count(DISTINCT accident_id)`. |
| 94 | Null check | Lulus — 15 kolom wajib terisi, tiga kolom konteks NHTSA terisi atau kosong bersama. |
| 95 | Range check | Lulus — severity, jarak, suhu, durasi, normalisasi, indikator dan rasio. |
| 96 | Datatype consistency | Lulus — tipe runtime SQLite diperiksa per kolom. |
| 97 | Referential integrity | Lulus — `PRAGMA foreign_key_check`, `PRAGMA integrity_check`, jumlah baris setelah join dimensi. |
| 98 | Distribusi data | Lulus — empat kelas severity, batas kelas dominan, cakupan wilayah dan bulan, serta cakupan join NHTSA. |
| 99 | Perbaiki kegagalan dan jelaskan | Lulus — `transform` mencatat rekaman yang ditolak, deduplikasi, imputasi, perbaikan waktu, dan clipping. Validasi akhir menghentikan penulisan hasil bila aturan gagal. |
| 100–102 | Load hasil transformasi ke warehouse yang memenuhi minimum | Lulus — SQLite `runtime/etl.sqlite`. |
| 103 | Star/snowflake schema | Lulus — satu fakta dan tiga dimensi, `warehouse.sql`. |
| 104 | Minimal satu tabel fakta | Lulus — `fact_accident`. |
| 105 | Minimal satu tabel dimensi | Lulus — `dim_date`, `dim_state`, `dim_weather`. |
| 106 | PK dan FK terdokumentasi | Lulus — DDL, README dan laporan halaman 2. |
| 107 | Jalankan minimal delapan query SQL | Lulus — `analysis.sql` dieksekusi pada kedua warehouse; keluaran di `evidence/query_results.json`. |
| 108 | Log status dan waktu load | Lulus — `runs.etl[].load.status` dan `load.seconds`. |

## Baris 109–121 | Pipeline ELT

| Baris | Butir | Status dan bukti |
|---|---|---|
| 109–111 | Judul ELT, ekstraksi/load, dan pengantar | Dicatat. Bukti ada di baris 112–121. |
| 112 | Input sama tanpa preprocessing di extract | Lulus — SHA-256 lake ETL dan ELT cocok dengan input yang sama pada setiap putaran. |
| 113 | Load langsung ke lake atau raw warehouse | Lulus — kedua CSV/JSON ke lake dan `raw_accidents` serta `raw_nhtsa`; raw selesai di-commit sebelum SQL transform. |
| 114 | Metadata load, ukuran, dan struktur | Lulus — `runs.elt[].load` memuat tabel, format, ukuran byte, nama dan jumlah kolom, serta rekaman fisik/logis. |
| 115–116 | Transform setelah berada di warehouse | Lulus — transaksi transformasi dibuka setelah transaksi raw load selesai. |
| 117 | Cleaning di dalam warehouse | Lulus — SQL memvalidasi format, casting, deduplikasi dengan window function, imputasi dan clipping. |
| 118 | Join antartabel di warehouse | Lulus — SQL mengembangkan JSON raw dan menggabungkan konteks agregat per negara bagian–tahun. |
| 119 | Agregasi dan metrik analitik | Lulus — jumlah kasus, korban, rasio dan view agregat bulanan dihitung dalam SQL. |
| 120 | Feature engineering berbasis query | Lulus — waktu, durasi, normalisasi dan metrik konteks dibentuk oleh `elt_transform.sql`. |
| 121 | Pendekatan ELT independen | Lulus — Python ELT hanya mengangkut data dan menjalankan SQL. SQL menghasilkan fakta langsung dari tabel raw, dan pembandingan dijalankan per baris. |

## Baris 122–134 | Dashboard

| Baris | Butir | Status dan bukti |
|---|---|---|
| 122–123 | Dashboard analitik dengan salah satu alat yang diizinkan | Lulus — Apache Superset. |
| 124–126 | Power BI, Tableau, Looker Studio | Opsi lain. |
| 127 | Apache Superset | Dipilih dan dilengkapi [panduan dashboard](dashboard/README.md). |
| 128 | Persetujuan untuk alat lain | Tidak berlaku karena Superset tercantum pada soal. |
| 129–130 | Koneksi langsung ke warehouse | Lulus — dataset fisik Superset pada `dashboard_accidents` di `runtime/elt.sqlite`. Uji tulis ditolak SQLite. |
| 131 | KPI | Lulus — jumlah laporan, persentase severity 4, dan rata-rata durasi. |
| 132 | Tren waktu | Lulus — jumlah laporan per bulan. |
| 133 | Distribusi dan perbandingan | Lulus — distribusi severity dan perbandingan sepuluh negara bagian. |
| 134 | Filter interaktif | Lulus — filter 2022 + CA + severity 4 menghasilkan 202 laporan. Keenam visual sebelum dan sesudah filter cocok dengan SQL langsung pada [bukti verifikasi](dashboard/verification.json). |
