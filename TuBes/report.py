"""Render the final report from the recorded benchmark and SQL results."""

import json
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output" / "pdf"
INK = colors.HexColor("#172839")
BLUE = colors.HexColor("#16476D")
MUTED = colors.HexColor("#405467")
PALE = colors.HexColor("#EFF4F9")
RULE = colors.HexColor("#CBD7E3")
WIDTH = A4[0] - 92
FONT_DIR = Path(reportlab.__file__).parent / "fonts"
for name, file in (("Vera", "Vera.ttf"), ("Vera-Bold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
pdfmetrics.registerFontFamily("Vera", normal="Vera", bold="Vera-Bold")
STYLES = {
    "title": ParagraphStyle("Title", fontName="Vera-Bold", fontSize=31, leading=35, textColor=INK, spaceAfter=16),
    "h1": ParagraphStyle("H1", fontName="Vera-Bold", fontSize=23, leading=28, textColor=INK, spaceAfter=13),
    "h2": ParagraphStyle("H2", fontName="Vera-Bold", fontSize=12, leading=15, textColor=BLUE,
                         spaceBefore=11, spaceAfter=5, keepWithNext=True),
    "body": ParagraphStyle("Body", fontName="Vera", fontSize=10.1, leading=14.5, textColor=INK, spaceAfter=8),
    "small": ParagraphStyle("Small", fontName="Vera", fontSize=8.6, leading=12, textColor=MUTED, spaceAfter=5),
    "cell": ParagraphStyle("Cell", fontName="Vera", fontSize=8.8, leading=12, textColor=INK),
    "th": ParagraphStyle("TH", fontName="Vera-Bold", fontSize=8.8, leading=12, textColor=colors.white),
    "metric": ParagraphStyle("Metric", fontName="Vera-Bold", fontSize=22, leading=27, textColor=BLUE, alignment=TA_CENTER),
    "label": ParagraphStyle("Label", fontName="Vera", fontSize=9, leading=12, textColor=MUTED, alignment=TA_CENTER),
}


def p(value, style="body"):
    return Paragraph(str(value), STYLES[style])


def number(value, decimals=0):
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def table(headers, entries, widths):
    rows = [[p(escape(str(cell)), "th") for cell in headers]]
    rows.extend([p(escape(str(cell)), "cell") for cell in entry] for entry in entries)
    result = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT", spaceAfter=10)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE),
    ]))
    return result


def figure(path, max_width, max_height):
    width, height = ImageReader(str(path)).getSize()
    scale = min(max_width / width, max_height / height)
    return Image(str(path), width * scale, height * scale)


def page_frame(canvas, doc):
    canvas.saveState()
    page_width, page_height = A4
    canvas.setStrokeColor(RULE)
    canvas.line(46, 42, page_width - 46, 42)
    canvas.setFont("Vera", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(46, 28, "BIG DATA  /  GANJIL 2026-2027  /  KELOMPOK 8")
    canvas.drawRightString(page_width - 46, 28, str(doc.page))
    canvas.setFillColor(BLUE)
    canvas.rect(46, page_height - 45, 34, 3, fill=1, stroke=0)
    canvas.restoreState()


def build():
    benchmark = json.loads((ROOT / "evidence/benchmark.json").read_text(encoding="utf-8"))
    results = json.loads((ROOT / "evidence/query_results.json").read_text(encoding="utf-8"))["elt"]
    runs = benchmark["runs"]
    audit = runs["etl"][-1]["transform"]
    total = audit["kaggle_kept_rows"]
    raw_csv, raw_json = benchmark["input_snapshot"]["sample"]["sources"]
    archive_total = sum(benchmark["input_snapshot"]["archive"]["rows_by_year"].values())
    overview = results["01 KPI keseluruhan"][0]
    months = results["03 Tren bulanan"]
    states = results["05 Perbandingan 10 state dengan volume tertinggi"]
    peak = max(months, key=lambda row: row["accidents"])
    highest = states[0]
    featured = Table([
        [p(number(total), "metric"), p("18", "metric"), p("49", "metric")],
        [p("laporan unik", "label"), p("kolom fakta", "label"), p("negara bagian / DC", "label")],
    ], colWidths=[WIDTH / 3] * 3, spaceAfter=15)
    featured.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE),
                                   ("TOPPADDING", (0, 0), (-1, 0), 10),
                                   ("BOTTOMPADDING", (0, -1), (-1, -1), 10)]))
    story = [
        p("TUGAS BESAR BIG DATA  /  KELOMPOK 8", "small"), Spacer(1, 8),
        p("Analitik kecelakaan<br/>lalu lintas AS", "title"),
        p("Pipeline ETL, ELT, dan dashboard Apache Superset<br/>Januari 2020 - Maret 2023"), Spacer(1, 6),
        p("<b>Alif Akbar Arraiyan</b> (101032330121)<br/><b>Farid Yusron Syabani</b> (101032300192)"),
        p("Mata kuliah Big Data, semester ganjil 2026-2027. Batas pengumpulan Kamis, 31 Desember 2026 pukul 21.00 WIB.", "small"),
        Spacer(1, 10), featured,
        p("Konteks dan tujuan analitik", "h2"),
        p("Studi transportasi dan mobilitas ini mengukur volume laporan, pola waktu, tingkat gangguan lalu lintas, dan perbedaan wilayah pada sumber Kaggle. Data NHTSA memberi konteks jumlah kasus fatal per negara bagian dan tahun yang tercakup. Dua pipeline menguji apakah transformasi sebelum dan sesudah load menghasilkan keluaran analitik yang sama."),
        p("Sumber dan cakupan", "h2"),
        table(["Sumber", "Input eksperimen", "Peran"], [
            ("Kaggle US Accidents", f"{number(raw_csv['rows'])} baris × {raw_csv['columns']} kolom CSV", "Laporan kejadian, waktu, lokasi, dampak dan cuaca."),
            ("NHTSA Crash API / FARS", f"{number(raw_json['rows'])} objek × {raw_json['columns']} atribut JSON", "Snapshot kasus fatal Alabama dan Virginia tahun 2020-2024."),
        ], [135, 155, WIDTH - 290]),
        p(f"Persiapan di luar benchmark memindai {number(archive_total)} rekaman arsip. Rekaman periode kajian dipilih dengan <b>crc32(ID) % 16 = 0</b> agar sampel stabil dan cukup untuk pengujian lokal. Sebanyak 128 rekaman asli diulang utuh untuk menguji deduplikasi. Nilai dari kedua sumber dipertahankan pada snapshot yang diekstrak."),
        p("Keterbatasan", "h2"),
        p("Volume menggambarkan laporan pada sampel dan dipengaruhi cakupan sumber, pemilihan periode, dan pelaporan wilayah. Tahun 2023 hanya mencakup Januari-Maret. Ukuran severity 1-4 menggambarkan dampak lalu lintas, sementara hitungan korban berasal dari snapshot fatal NHTSA. Konteks NHTSA bergrain tahunan, termasuk untuk 2023."),
        PageBreak(),
        p("Arsitektur dan warehouse", "h1"),
        p("Alur ETL mengikuti transformasi Python Minggu 10. Alur ELT menerapkan prinsip raw-then-transform Minggu 11 memakai SQL SQLite. SHA-256 memastikan kedua lake menerima salinan input yang sama."),
        figure(OUT / "architecture.png", WIDTH, 402), Spacer(1, 7),
        p("Gambar 1. Arus data dari dua sumber mentah ke fakta, dimensi, verifikasi dan dashboard.", "small"),
        table(["Tabel", "Grain / primary key", "Hubungan"], [
            ("fact_accident", "Satu laporan Kaggle / accident_id", "FK date_key, state_code, weather_key."),
            ("dim_date", "Satu tanggal / date_key", "Tanggal ISO dengan tahun, bulan dan hari."),
            ("dim_state", "Satu wilayah / state_code", "Kode USPS dan nama. Referensi Week 11 memetakan FIPS."),
            ("dim_weather", "Satu grup cuaca / weather_key", "Tujuh kode dari Unknown sampai Other."),
        ], [116, 160, WIDTH - 276]),
        p("Warehouse ELT menyimpan 46 kolom raw CSV sebagai teks dan dokumen JSON utuh. View dashboard menggabungkan fakta dengan ketiga dimensi. View bulanan mengagregasi volume, severity 4 dan durasi.", "small"),
        PageBreak(),
        p("Transformasi dan kualitas data", "h1"),
        p("ETL memakai Pandas untuk parsing, deduplikasi, merge, kuartil dan fitur. ELT membaca raw SQL, memakai fungsi JSON, window function, kuartil yang diinterpolasi dan join dalam SQLite. Keduanya memilih rekaman valid pertama per ID Kaggle dan per kombinasi FIPS, tahun UTC dan St_Case untuk NHTSA."),
        table(["Aturan pembersihan", "Tindakan", "Rekaman terdampak"], [
            ("ID Kaggle berulang", "Simpan rekaman valid pertama per ID.", number(audit["kaggle_duplicate_ids"])),
            ("Atribut wajib NHTSA invalid", "Tolak tanggal sentinel tahun 0001.", number(audit["nhtsa_invalid_required"])),
            ("Waktu akhir invalid/negatif", "Ganti dengan waktu awal sehingga durasi 0.", number(audit["end_time_repaired_rows"])),
            ("Suhu kosong/invalid", "Imputasi median dari suhu valid.", number(audit["temperature_imputed_rows"])),
            ("Jarak kosong/invalid", "Imputasi median dari jarak valid.", number(audit["distance_imputed_rows"])),
            ("Cuaca kosong", "Kode 0 (Unknown) pada dimensi cuaca.", number(audit["weather_unknown_rows"])),
            ("Outlier jarak dan suhu", "Batasi ke pagar Tukey Q1 - 1,5 IQR / Q3 + 1,5 IQR.",
             f"{number(audit['distance_iqr_clipped_rows'])} jarak dan {number(audit['temperature_iqr_clipped_rows'])} suhu"),
        ], [146, 235, WIDTH - 381]),
        p("Tipe, encoding, dan fitur", "h2"),
        p("Kolom distandarkan ke lowercase snake_case dan SQLite STRICT menegakkan tipe. Waktu lokal Kaggle disimpan sampai detik. Cuaca dipetakan ke tujuh kode. Jarak dan suhu dinormalisasi min-max setelah clipping. Fitur lain mencakup durasi menit, jam mulai, akhir pekan dan jam sibuk. Join ke NHTSA menambahkan tiga metrik konteks. Nilai konteks kosong saat kombinasi negara bagian-tahun tidak tercakup."),
        p("Validasi pasca-load", "h2"),
        p("Kedua warehouse lulus pemeriksaan duplikasi PK, nilai kosong, rentang, tipe, FK dan integritas SQLite, serta distribusi. Dua pemeriksaan tambahan memverifikasi ukuran dan hasil fitur waktu. Matriks per kolom membandingkan seluruh fakta berdasarkan PK dengan toleransi 0,000001 untuk bilangan real."),
        PageBreak(),
        p("Eksperimen ETL dan ELT", "h1"),
        p(f"Tiga putaran database baru pada lingkungan yang sama (Python {benchmark['environment']['python']}, Pandas {benchmark['environment']['pandas']}, SQLite {benchmark['environment']['sqlite']}). Putaran kedua membalik urutan pipeline. Jam monotonic mengukur hanya extract, transform dan load. Pemeriksaan raw, validasi, perbandingan baris dan query eksplorasi berada di luar timer. Cache OS tidak dikosongkan."),
        table(["Putaran", "ETL (detik)", "ELT (detik)", "Urutan"], [
            (index + 1, number(etl["seconds"]["total"], 3), number(elt["seconds"]["total"], 3),
             "ETL lalu ELT" if etl["benchmark_order"] == 1 else "ELT lalu ETL")
            for index, (etl, elt) in enumerate(zip(runs["etl"], runs["elt"]))
        ], [100, 101, 101, WIDTH - 302]),
        table(["Median waktu per tahap", "ETL (detik)", "ELT (detik)"], [
            (phase.capitalize(), *(number(benchmark["median_seconds"][mode][phase], 3) for mode in ("etl", "elt")))
            for phase in ("extract", "transform", "load", "total")
        ], [220, 138, WIDTH - 358]),
    ]
    elapsed = benchmark["median_seconds"]
    faster = min(elapsed, key=lambda mode: elapsed[mode]["total"])
    slower = max(elapsed, key=lambda mode: elapsed[mode]["total"])
    multiple = elapsed[slower]["total"] / elapsed[faster]["total"]
    sizes = {mode: number(runs[mode][-1]["database_bytes"] / 1024 ** 2, 1) for mode in runs}
    story.extend([
        p("Pembacaan hasil", "h2"),
        p(f"Pada pengujian lokal ini, waktu median {slower.upper()} sebesar {number(multiple, 2)} kali waktu {faster.upper()}. Ukuran SQLite setelah run terakhir adalah {sizes['etl']} MiB untuk ETL dan {sizes['elt']} MiB untuk ELT. ETL menyimpan hasil bersih. ELT menyimpan data raw lengkap bersama hasil bersih, sehingga data mentah dapat ditransformasi ulang dari warehouse."),
        p(f"Tiap putaran mencocokkan {number(total)} PK, seluruh 18 kolom fakta, dan tiga dimensi. Beban yang sama menghasilkan delapan keluaran query yang identik pada kedua warehouse. Audit ELT juga membandingkan {number(raw_csv['rows'])} baris mentah dengan seluruh 46 nilai per baris, serta payload JSON byte demi byte."),
        p("Hasil waktu berlaku untuk snapshot, perangkat dan konfigurasi SQLite ini. Ukuran input raw, alokasi sumber daya dan kemampuan warehouse menjalankan query paralel dapat mengubah perbandingan."),
        PageBreak(),
        p("Dashboard dan temuan analitik", "h1"),
        p(f"Sampel berisi {number(overview['severity_4'])} laporan severity 4 ({number(overview['severity_4_pct'], 2)}%) dengan durasi rata-rata {number(overview['avg_duration_min'], 2)} menit untuk seluruh laporan. Bulan dengan volume tertinggi adalah {peak['crash_month']} ({number(peak['accidents'])} laporan), dan {highest['state_name']} memiliki volume wilayah tertinggi ({number(highest['accidents'])})."),
        p(f"Konteks NHTSA cocok pada {number(audit['nhtsa_matched_rows'])} laporan ({number(overview['nhtsa_join_coverage_pct'], 2)}%). Gunakan view konteks per negara bagian-tahun untuk agregasi NHTSA karena nilainya berulang pada fakta. Perbandingan cuaca menggambarkan distribusi laporan dan durasi pada sampel."),
        p("Superset membaca view <b>dashboard_accidents</b> langsung dari SQLite dalam mode read-only. Enam visual memuat tiga KPI, tren bulanan, distribusi tingkat dampak dan peringkat sepuluh negara bagian. Filter tahun, negara bagian dan severity memperbarui keenam visual."),
    ])
    screenshot = ROOT / "dashboard" / "dashboard.png"
    if screenshot.is_file():
        story.extend([figure(screenshot, WIDTH, 340), Spacer(1, 5),
                      p("Gambar 2. Dashboard Superset pada warehouse ELT hasil eksekusi.", "small")])
    dashboard_evidence = ROOT / "dashboard" / "verification.json"
    if dashboard_evidence.is_file():
        filtered = json.loads(dashboard_evidence.read_text(encoding="utf-8"))["filtered"]
        count = number(filtered["kpi"]["jumlah"])
        story.append(p(f"Uji filter tahun 2022, California, dan severity 4 menghasilkan {count} laporan. Keenam visual sebelum dan sesudah filter cocok dengan kueri SQL langsung.", "small"))
    story.extend([
        p("Jejak bukti dan rujukan", "h2"),
        p("Benchmark, audit dan keluaran delapan query ada pada <b>evidence/</b>. Checklist memetakan baris 1-134 instruksi ke kode, bukti dan laporan. Panduan dashboard dan langkah reproduksi ada di README proyek.", "small"),
        p('<link href="https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents" color="#16476D">US Accidents, Sobhan Moosavi (Kaggle)</link> · '
          '<link href="https://crashviewer.nhtsa.dot.gov/crashviewer/CrashAPI/" color="#16476D">NHTSA Crash API</link> · '
          '<link href="https://www.nhtsa.gov/crash-data-systems/fatality-analysis-reporting-system" color="#16476D">NHTSA FARS</link> · '
          '<link href="https://superset.apache.org/" color="#16476D">Apache Superset</link>', "small"),
    ])
    doc = SimpleDocTemplate(str(OUT / "Laporan_Tugas_Besar_Kelompok_8.pdf"), pagesize=A4,
                            title="Analitik Kecelakaan Lalu Lintas AS | Tugas Besar Big Data",
                            author="Kelompok 8", leftMargin=46, rightMargin=46, topMargin=61, bottomMargin=55)
    doc.build(story, onFirstPage=page_frame, onLaterPages=page_frame)


if __name__ == "__main__":
    build()
