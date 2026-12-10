"""Render the final report from verified production server evidence and SQL results."""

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
PROD = ROOT / "evidence" / "production"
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
    "title": ParagraphStyle("Title", fontName="Vera-Bold", fontSize=30, leading=34, textColor=INK, spaceAfter=14),
    "h1": ParagraphStyle("H1", fontName="Vera-Bold", fontSize=22, leading=27, textColor=INK, spaceAfter=11),
    "h2": ParagraphStyle("H2", fontName="Vera-Bold", fontSize=11.5, leading=14.5, textColor=BLUE,
                         spaceBefore=10, spaceAfter=4, keepWithNext=True),
    "body": ParagraphStyle("Body", fontName="Vera", fontSize=9.8, leading=14.0, textColor=INK, spaceAfter=7),
    "small": ParagraphStyle("Small", fontName="Vera", fontSize=8.4, leading=11.6, textColor=MUTED, spaceAfter=5),
    "cell": ParagraphStyle("Cell", fontName="Vera", fontSize=8.4, leading=11.4, textColor=INK),
    "th": ParagraphStyle("TH", fontName="Vera-Bold", fontSize=8.5, leading=11.4, textColor=colors.white),
    "metric": ParagraphStyle("Metric", fontName="Vera-Bold", fontSize=22, leading=27, textColor=BLUE, alignment=TA_CENTER),
    "label": ParagraphStyle("Label", fontName="Vera", fontSize=9, leading=12, textColor=MUTED, alignment=TA_CENTER),
}


def p(value, style="body"):
    return Paragraph(str(value), STYLES[style])


def number(value, decimals=0):
    return f"{float(value):,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def parse_iso_duration(value):
    text = value.removeprefix("PT")
    minutes = 0.0
    if "M" in text:
        m_part, text = text.split("M", 1)
        minutes = float(m_part)
    seconds = float(text.removesuffix("S")) if text.endswith("S") and text[:-1] else 0.0
    return minutes * 60.0 + seconds


def table(headers, entries, widths):
    rows = [[p(escape(str(cell)), "th") for cell in headers]]
    rows.extend([p(escape(str(cell)), "cell") for cell in entry] for entry in entries)
    result = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT", spaceAfter=9)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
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
    manifest = json.loads((ROOT / "runtime/source/manifest.json").read_text(encoding="utf-8"))
    status = json.loads((PROD / "status.json").read_text(encoding="utf-8"))
    airflow_tasks = {row["task_id"]: row for row in json.loads((PROD / "airflow_tasks.json").read_text(encoding="utf-8"))}
    beam = json.loads((PROD / "beam_etl.json").read_text(encoding="utf-8"))
    airbyte_jobs = json.loads((PROD / "airbyte_jobs_observed.json").read_text(encoding="utf-8"))
    raw_ver = json.loads((PROD / "raw_verification.json").read_text(encoding="utf-8"))
    dbt_elt = json.loads((PROD / "dbt_elt.json").read_text(encoding="utf-8"))
    pg_ver = json.loads((PROD / "postgres_verification.json").read_text(encoding="utf-8"))
    dash_ver = json.loads((PROD / "dashboard_verification.json").read_text(encoding="utf-8"))
    benchmark = json.loads((ROOT / "evidence/benchmark.json").read_text(encoding="utf-8"))

    audit = beam["transform"]
    total = audit["kaggle_kept_rows"]
    raw_csv, raw_json = manifest["sample"]["sources"]
    archive_total = sum(manifest["archive"]["rows_by_year"].values())

    results = pg_ver["queries"]["tubes_elt"]
    overview = results["01 KPI keseluruhan"][0]
    months = results["03 Tren bulanan"]
    states = results["05 Perbandingan 10 state dengan volume tertinggi"]
    peak = max(months, key=lambda row: row["accidents"])
    highest = states[0]

    # Production timing breakdown with explicit boundaries
    etl_extract_s = sum(item["seconds"] for item in beam["extract"])
    etl_transform_s = beam["transform"]["seconds"]
    etl_load_s = beam["load"]["seconds"]
    etl_core_s = etl_extract_s + etl_transform_s + etl_load_s
    etl_task_s = airflow_tasks["etl_beam_to_supabase"]["duration_seconds"]

    elt_extract_load_s = sum(parse_iso_duration(j["duration"]) for j in airbyte_jobs)
    elt_transform_s = dbt_elt["step_seconds"]["run"] + dbt_elt["step_seconds"]["publish_elt"]
    elt_test_s = dbt_elt["step_seconds"]["test"]
    elt_core_s = elt_extract_load_s + elt_transform_s
    elt_full_s = elt_extract_load_s + dbt_elt["seconds"]
    audit_task_s = airflow_tasks["compare_every_row_and_analytics"]["duration_seconds"]

    sizes = pg_ver["database_sizes"]["schemas"]
    etl_mb = sizes["tubes_etl"]["bytes"] / 1024 ** 2
    raw_mb = sizes["tubes_raw"]["bytes"] / 1024 ** 2
    elt_mb = sizes["tubes_elt"]["bytes"] / 1024 ** 2
    total_db_mb = pg_ver["database_sizes"]["database_bytes"] / 1024 ** 2

    dims = pg_ver["dimensions_checked"]
    max_delta_str = f"{max(pg_ver['max_abs_delta_by_real_column'].values()):.2e}"

    featured = Table([
        [p(number(total), "metric"), p("18", "metric"), p(str(pg_ver["quality"]["tubes_elt"]["states"]), "metric")],
        [p("laporan unik", "label"), p("kolom fakta", "label"), p("negara bagian / DC", "label")],
    ], colWidths=[WIDTH / 3] * 3, spaceAfter=14)
    featured.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE),
                                   ("TOPPADDING", (0, 0), (-1, 0), 10),
                                   ("BOTTOMPADDING", (0, -1), (-1, -1), 10)]))

    story = [
        p("TUGAS BESAR BIG DATA  /  KELOMPOK 8", "small"), Spacer(1, 6),
        p("Analitik kecelakaan<br/>lalu lintas AS", "title"),
        p("Pipeline ETL &amp; ELT Produksi (Airflow, Beam, Airbyte, dbt, Supabase) dan Apache Superset<br/>Januari 2020 - Maret 2023"),
        Spacer(1, 5),
        p("<b>Alif Akbar Arraiyan</b> (101032330121)<br/><b>Farid Yusron Syabani</b> (101032300192)"),
        p("Mata kuliah Big Data, semester ganjil 2026-2027. Batas pengumpulan Kamis, 31 Desember 2026 pukul 21.00 WIB.", "small"),
        Spacer(1, 8), featured,
        p("Konteks dan tujuan analitik", "h2"),
        p("Studi kasus <b>Analitik Transportasi dan Mobilitas Perkotaan</b> ini mengukur volume laporan, pola waktu, tingkat dampak gangguan lalu lintas, dan perbandingan antarnegara bagian pada dataset Kaggle US Accidents. Data NHTSA Crash API / FARS menambahkan konteks jumlah kasus dan korban fatal per negara bagian dan tahun. Dua pipeline terpisah di server (ETL Beam dan ELT Airbyte+dbt) dijalankan pada snapshot yang sama untuk membuktikan kesetaraan keluaran analitik dan membandingkan performa eksekusi nyata."),
        p("Sumber data dan cakupan", "h2"),
        table(["Sumber", "Input eksperimen", "Peran"], [
            ("Kaggle US Accidents", f"{number(raw_csv['rows'])} baris × {raw_csv['columns']} kolom CSV", "Laporan kejadian, waktu, lokasi, tingkat dampak, jarak, suhu, dan cuaca."),
            ("NHTSA Crash API / FARS", f"{number(raw_json['rows'])} objek × {raw_json['columns']} atribut JSON", "Snapshot kasus fatal untuk Alabama dan Virginia tahun 2020-2024."),
        ], [135, 160, WIDTH - 295]),
        p(f"Persiapan di luar timer memindai {number(archive_total)} rekaman arsip asli secara streaming dan memilih tahun 2020-2023 dengan <b>crc32(ID) % 16 = 0</b>. Sebanyak {number(manifest['sample']['replayed_original_rows'])} rekaman asli diputar ulang utuh ke CSV untuk menguji deduplikasi. Nilai kosong dan duplikat dipertahankan persis pada snapshot yang dibekukan."),
        p("Keterbatasan", "h2"),
        p("Volume laporan mencerminkan sampel deterministik dan dipengaruhi cakupan pelaporan wilayah. Tahun 2023 hanya mencakup Januari-Maret (3 bulan). Nilai severity 1-4 pada Kaggle menunjukkan tingkat gangguan lalu lintas, sedangkan hitungan korban fatal berasal dari snapshot NHTSA bergrain tahunan dan hanya mencakup Alabama dan Virginia."),
        PageBreak(),

        p("Arsitektur dan skema warehouse", "h1"),
        p(f"Orkestrasi server berjalan pada <b>Apache Airflow</b> (DAG <font name='Vera-Bold'>tubes_etl_elt_production</font>, run <font name='Vera-Bold'>{status['run_id']}</font>) menuju <b>Supabase PostgreSQL 17.12</b> (proyek <font name='Vera-Bold'>{status['supabase_project_ref']}</font>, region ap-southeast-2). Alur ETL memakai <b>Apache Beam DirectRunner + Pandas</b> ke schema <font name='Vera-Bold'>tubes_etl</font>, sedangkan alur ELT memakai <b>Airbyte Cloud</b> ke schema raw <font name='Vera-Bold'>tubes_raw</font> lalu <b>dbt-postgres</b> (view <font name='Vera-Bold'>tubes_staging</font> -&gt; <font name='Vera-Bold'>tubes_elt</font>). Dua dashboard Superset membaca langsung masing-masing warehouse."),
        figure(OUT / "architecture.png", WIDTH, 325), Spacer(1, 4),
        p("Gambar 1. Arsitektur server produksi dari dua sumber ke Airflow, Beam ETL, Airbyte+dbt ELT, audit per baris, serta dua dashboard Superset.", "small"),
        table(["Tabel / View", "Grain / Primary Key", "Baris & Hubungan Star Schema"], [
            ("fact_accident", "1 laporan Kaggle / accident_id", f"{number(total)} baris × 18 kolom; FK date_key, state_code, weather_key."),
            ("dim_date", "1 tanggal / date_key", f"{number(dims['dim_date']['elt_rows'])} tanggal ISO (tahun, bulan, hari 0=Senin)."),
            ("dim_state", "1 wilayah / state_code", f"{number(dims['dim_state']['elt_rows'])} entitas USPS; ref_state memetakan kode FIPS NHTSA."),
            ("dim_weather", "1 grup cuaca / weather_key", f"{number(dims['dim_weather']['elt_rows'])} kategori standar (0 Unknown s.d. 6 Other)."),
            ("dashboard_accidents", "View analitik Superset", "Join fact_accident + 3 dimensi pada tubes_etl dan tubes_elt."),
        ], [116, 152, WIDTH - 268]),
        p(f"Pemeriksaan <i>information_schema.table_constraints</i> mengonfirmasi seluruh {len(pg_ver['constraints'])} constraint PRIMARY KEY dan FOREIGN KEY aktif pada schema <b>tubes_etl</b> dan <b>tubes_elt</b>.", "small"),
        PageBreak(),

        p("Transformasi, validasi raw, dan mutu data", "h1"),
        p("ETL mentransformasi data di Python/Pandas sebelum memuat ke <b>tubes_etl</b>. ELT terlebih dahulu memuat data mentah tanpa preprocessing via Airbyte ke <b>tubes_raw</b>, lalu <b>dbt</b> mengeksekusi cleaning, parsing JSONB (<i>jsonb_array_elements</i>), deduplikasi (<i>row_number()</i>), imputasi median &amp; kuartil kontinu (<i>percentile_cont</i>), pembatasan Tukey, encoding, dan agregasi sepenuhnya di dalam PostgreSQL."),
        table(["Aturan pembersihan & fitur", "Tindakan pada ETL (Beam) & ELT (dbt SQL)", "Rekaman terdampak"], [
            ("ID Kaggle duplikat", "Simpan rekaman valid pertama per accident_id.", number(audit["kaggle_duplicate_ids"])),
            ("Atribut wajib NHTSA invalid", "Tolak tanggal sentinel tahun 0001 sebelum agregasi.", number(audit["nhtsa_invalid_required"])),
            ("Waktu akhir invalid/negatif", "Perbaiki ke start_time sehingga duration_min = 0.", number(audit["end_time_repaired_rows"])),
            ("Suhu kosong / invalid", "Imputasi median suhu valid (63,0 F).", number(audit["temperature_imputed_rows"])),
            ("Jarak kosong / invalid", "Imputasi median jarak valid (0,142 mil).", number(audit["distance_imputed_rows"])),
            ("Cuaca kosong / Unknown", "Petakan ke kode 0 (Unknown) di dim_weather.", number(audit["weather_unknown_rows"])),
            ("Outlier jarak & suhu", "Batasi ke pagar Tukey Q1 - 1,5 IQR / Q3 + 1,5 IQR.",
             f"{number(audit['distance_iqr_clipped_rows'])} jarak & {number(audit['temperature_iqr_clipped_rows'])} suhu"),
            ("Enrichment & 9 fitur baru", "Normalisasi min-max, waktu/jam sibuk, join NHTSA.", f"{number(audit['nhtsa_matched_rows'])} cocok NHTSA"),
        ], [136, 224, WIDTH - 360]),
        p("Verifikasi lapisan raw dan audit delapan aturan mutu", "h2"),
        p(f"Audit <b>raw_verification.json</b> memverifikasi <i>information_schema.columns</i> pada <b>tubes_raw</b> (tabel <i>tubes_raw_raw__stream_tubes_accidents</i> dan <i>tubes_raw_raw__stream_tubes_nhtsa</i>). Seluruh {number(raw_ver['csv']['db_rows'])} baris × {raw_ver['csv']['columns']} kolom CSV mentah cocok 100% secara multiset (termasuk {raw_ver['csv']['duplicate_rows_preserved']} baris duplikat, {number(raw_ver['csv']['db_empty_temperature'])} suhu kosong, dan {number(raw_ver['csv']['db_empty_weather'])} cuaca kosong tanpa konversi 'NaN'), dan payload JSON NHTSA cocok persis untuk seluruh {number(raw_ver['json']['db_results_count'])} objek <i>Results</i>."),
        p(f"Kedua warehouse lulus seluruh <b>8 pemeriksaan kualitas</b> (ukuran minimum, uniqueness PK, null check 15 kolom wajib + kelengkapan konteks NHTSA, range check, konsistensi tipe <i>information_schema</i>, referential integrity, distribusi 4 severity / 49 state / 39 bulan, dan konsistensi fitur turunan) serta uji <i>dbt test warehouse_integrity</i>. Audit <b>compare_every_row_and_analytics</b> ({number(audit_task_s, 2)} dtk) mencatat <b>{pg_ver['different_rows']} selisih</b> dari {number(pg_ver['rows_matched'])} baris × 18 kolom (delta float maksimum {max_delta_str}), 0 selisih pada 3 dimensi, dan keluaran identik pada 8 query analitik."),
        PageBreak(),

        p("Analisis komparatif ETL dan ELT (Server Produksi)", "h1"),
        p(f"Pengukuran dilakukan pada eksekusi nyata DAG <font name='Vera-Bold'>tubes_etl_elt_production</font> (run <font name='Vera-Bold'>{status['run_id']}</font>) dengan batas pengukuran yang jelas: tahap <b>ETL</b> diukur per fase di <font name='Vera-Bold'>beam_etl.json</font> (startup container/Beam menjadi selisih hingga total task Airflow {number(etl_task_s, 2)} dtk), sedangkan <b>ELT</b> memisahkan durasi ingest Airbyte Cloud ke <font name='Vera-Bold'>tubes_raw</font> ({number(elt_extract_load_s, 1)} dtk untuk 2 job) dan transformasi SQL dbt (<font name='Vera-Bold'>dbt run</font> + <font name='Vera-Bold'>publish_elt</font> = {number(elt_transform_s, 2)} dtk) dari gerbang uji kualitas (<font name='Vera-Bold'>dbt test</font> + validasi = {number(dbt_elt['seconds'] - elt_transform_s, 2)} dtk)."),
        table(["Komponen / Metrik Eksperimen", "ETL (Beam -> tubes_etl)", "ELT (Airbyte + dbt -> tubes_elt)"], [
            ("Extract (salin snapshot / sumber Airbyte)", f"{number(etl_extract_s, 3)} dtk (ke lake lokal container)", "Tergabung di job sinkronisasi Airbyte Cloud"),
            ("Load mentah ke warehouse (Airbyte Cloud)", "Tidak ada (langsung transformasi sebelum load)",
             f"{number(elt_extract_load_s, 1)} dtk (CSV 245,0 dtk + JSON 107,0 dtk)"),
            ("Transformasi & pembuatan fitur", f"{number(etl_transform_s, 3)} dtk (Pandas dalam Beam)",
             f"{number(elt_transform_s, 3)} dtk (dbt run {number(dbt_elt['step_seconds']['run'], 1)} + publish {number(dbt_elt['step_seconds']['publish_elt'], 1)})"),
            ("Load akhir / validasi warehouse", f"{number(etl_load_s, 3)} dtk (COPY PostgreSQL + validasi)",
             f"{number(dbt_elt['step_seconds']['test'], 3)} dtk (dbt test) + validasi akhir"),
            ("Total waktu inti Extract-Transform-Load", f"{number(etl_core_s, 3)} dtk (task Airflow {number(etl_task_s, 3)} dtk)",
             f"{number(elt_core_s, 3)} dtk (dengan dbt test: {number(elt_full_s, 3)} dtk)"),
            ("Jejak penyimpanan di Supabase (PostgreSQL)", f"{number(etl_mb, 1)} MiB (hanya schema bersih)",
             f"{number(raw_mb + elt_mb, 1)} MiB (tubes_raw {number(raw_mb, 1)} + tubes_elt {number(elt_mb, 1)})"),
        ], [182, 160, WIDTH - 342]),
        p("Pembacaan hasil eksperimen dan baseline lokal", "h2"),
        p(f"Pada arsitektur server cloud ini, pipeline ELT membutuhkan waktu inti sekitar <b>{number(elt_core_s / etl_core_s, 1)} kali</b> lebih lama daripada ETL ({number(elt_core_s, 1)} dtk vs {number(etl_core_s, 1)} dtk) karena dua faktor nyata: (1) transportasi managed <b>Airbyte Cloud</b> menyerialisasi dan mengirim 296.927 objek JSONB melintasi jaringan publik ke Sydney ({number(raw_mb, 1)} MiB di disk), dan (2) transformasi <b>dbt</b> memproses parsing JSONB, window function, serta <i>percentile_cont</i> pada instance Nano Supabase sebelum mengisi tabel fakta. Sebagai kompensasi, ELT menyimpan rekaman mentah 46 kolom lengkap di <b>tubes_raw</b> sehingga transformasi ulang dapat dilakukan tanpa membaca ulang sumber eksternal, dan mematerialisasi <b>tubes_staging</b> sebagai <i>view</i> menghemat ruang disk agar total database tetap <b>{number(total_db_mb, 1)} MiB</b>."),
        p(f"Sebagai pembanding single-host, baseline lokal SQLite 3 putaran pada <i>evidence/benchmark.json</i> mencatat waktu median <b>{number(benchmark['median_seconds']['etl']['total'], 3)} detik</b> (ETL) dan <b>{number(benchmark['median_seconds']['elt']['total'], 3)} detik</b> (ELT) tanpa latensi jaringan atau serangkaian API cloud, membuktikan bahwa biaya I/O serialisasi JSONB pada database jarak jauh menjadi pembeda utama performa produksi."),
        PageBreak(),

        p("Dashboard ETL dan temuan utama", "h1"),
        p(f"Seluruh {number(overview['accidents'])} laporan unik mencatat <b>{number(overview['severity_4'])} kejadian severity 4</b> ({number(overview['severity_4_pct'], 2)}%) dengan rata-rata durasi gangguan <b>{number(overview['avg_duration_min'], 2)} menit</b>. Puncak volume bulanan terjadi pada <b>{peak['crash_month']}</b> ({number(peak['accidents'])} laporan), sedangkan <b>{highest['state_name']} ({highest['state_code']})</b> tertinggi ({number(highest['accidents'])} laporan). Konteks fatal NHTSA cocok pada {number(audit['nhtsa_matched_rows'])} laporan ({number(overview['nhtsa_join_coverage_pct'], 2)}%)."),
        p(f"<b>Apache Superset {dash_ver['alat'].split()[2]}</b> menyediakan dua dashboard terpisah memakai role read-only <b>{dash_ver['role']}</b> (<i>default_transaction_read_only = on</i>; menulis maupun membaca <i>tubes_raw</i>/<i>tubes_staging</i> ditolak PostgreSQL). <b>Dashboard ETL</b> (<font name='Vera-Bold'>tubes-mobilitas-etl</font>) membaca langsung <font name='Vera-Bold'>tubes_etl.dashboard_accidents</font>."),
    ]
    etl_base = ROOT / "dashboard" / "dashboard_etl.png"
    etl_filt = ROOT / "dashboard" / "dashboard_etl_filtered.png"
    if etl_base.is_file():
        story.extend([figure(etl_base, WIDTH, 222), Spacer(1, 2),
                      p("Gambar 2. Dashboard Superset ETL (tubes_etl.dashboard_accidents) kondisi baseline: 296.799 kecelakaan, 636,8 mnt, 2,4% tingkat 4.", "small")])
    if etl_filt.is_file():
        story.extend([figure(etl_filt, WIDTH, 222), Spacer(1, 2),
                      p("Gambar 3. Dashboard Superset ETL setelah filter (Tahun=2022, State=CA, Tingkat=4): 202 kecelakaan, 1.041,7 mnt, 100,0% tingkat 4.", "small")])

    story.append(PageBreak())
    filtered_kpi = dash_ver["filtered"]["kpi"]
    story.extend([
        p("Dashboard ELT, kesetaraan visual, dan jejak bukti", "h1"),
        p("<b>Dashboard ELT</b> (<font name='Vera-Bold'>tubes-mobilitas-elt</font>) terhubung langsung ke <font name='Vera-Bold'>tubes_elt.dashboard_accidents</font> hasil transformasi dbt PostgreSQL. Pengujian otomatis memverifikasi seluruh enam visual pada kedua dashboard merespons HTTP 200 tanpa error browser, cocok 100% terhadap kueri PostgreSQL masing-masing, serta menghasilkan angka identik antara ETL dan ELT (<b>etl_equals_elt = true</b>) sebelum maupun sesudah filter interaktif."),
    ])
    elt_base = ROOT / "dashboard" / "dashboard_elt.png"
    elt_filt = ROOT / "dashboard" / "dashboard_elt_filtered.png"
    if elt_base.is_file():
        story.extend([figure(elt_base, WIDTH, 212), Spacer(1, 2),
                      p("Gambar 4. Dashboard Superset ELT (tubes_elt.dashboard_accidents) kondisi baseline: hasil identik dengan Dashboard ETL.", "small")])
    if elt_filt.is_file():
        story.extend([figure(elt_filt, WIDTH, 212), Spacer(1, 2),
                      p(f"Gambar 5. Dashboard Superset ELT setelah filter (2022, CA, tingkat 4): {number(filtered_kpi['jumlah'])} laporan, {number(filtered_kpi['durasi_rerata_menit'], 2)} mnt, {number(filtered_kpi['persentase_tingkat_4'], 1)}% tingkat 4 ({dash_ver['filtered']['jumlah_bulan']} bulan).", "small")])

    story.extend([
        p("Jejak bukti dan rujukan", "h2"),
        p("Bukti produksi tersedia di <b>evidence/production/</b> (termasuk <b>dashboard_verification.json</b> untuk ETL &amp; ELT), pemetaan baris 1-134 di <b>CHECKLIST.md</b>, serta panduan di <b>README.md</b>, <b>production/README.md</b>, dan <b>dashboard/README.md</b>.", "small"),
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
