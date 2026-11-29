#!/usr/bin/env python3
"""
generate_elt_docs.py - Generate Dokumentasi_ELT.docx and Dokumentasi_ELT.pdf
for Big Data Week 11 Assignment (Kelompok 8) using live Airbyte, Supabase, dbt,
and Apache Airflow verification results and screenshots.
"""

from pathlib import Path
import time

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image as PILImage

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TASK_DIR = PROJECT_ROOT / "tugas" / "minggu11" / "Tugas_Minggu11_Kelompok8"
DOC_DIR = TASK_DIR / "Documentation"
SC_DIR = TASK_DIR / "Screenshots"
DOCX_PATH = DOC_DIR / "Dokumentasi_ELT.docx"
PDF_PATH = DOC_DIR / "Dokumentasi_ELT.pdf"


def set_cell_bg(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, border_color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def add_heading_1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(13.5)
    r.font.color.rgb = RGBColor(30, 58, 138)
    return p


def add_heading_2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(15, 118, 110)
    return p


def add_body(doc, text, bold_prefix=None, space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(10)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.font.color.rgb = RGBColor(30, 41, 59)
    return p


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(10)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.font.color.rgb = RGBColor(30, 41, 59)
    return p


def add_styled_table(doc, headers, rows, col_widths):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for idx, h in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.width = Inches(col_widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_bg(cell, "1E3A8A")
        set_cell_margins(cell, 90, 90, 100, 100)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Calibri"
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row_vals in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        trPr_r = row._tr.get_or_add_trPr()
        trPr_r.append(OxmlElement("w:cantSplit"))
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            cell.width = Inches(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_bg(cell, bg)
            set_cell_margins(cell, 70, 70, 100, 100)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            r = p.add_run(str(val))
            r.font.name = "Calibri"
            r.font.size = Pt(8.8)
            if c_idx == 0:
                r.bold = True
            if str(val) == "Berhasil" or str(val) == "PASS" or str(val) == "SUCCESS":
                r.bold = True
                r.font.color.rgb = RGBColor(21, 128, 61)
            else:
                r.font.color.rgb = RGBColor(30, 41, 59)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc, img_name, caption, max_width_in=6.5, max_height_in=4.2):
    img_path = SC_DIR / img_name
    if not img_path.exists():
        raise FileNotFoundError(f"Missing screenshot: {img_path}")
    with PILImage.open(img_path) as im:
        w_px, h_px = im.size
    aspect = w_px / h_px
    width = min(max_width_in, max_height_in * aspect)

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.name = "Calibri"
    rc.font.size = Pt(8.8)
    rc.font.color.rgb = RGBColor(71, 85, 105)


def build_docx():
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    doc = docx.Document()

    for section in doc.sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)
        section.different_first_page_header_footer = True

        hdr = section.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hdr.add_run("Tugas Minggu 11 — Implementasi ELT Pipeline | Kelompok 8 (Big Data)")
        hr.font.name = "Calibri"
        hr.font.size = Pt(8.5)
        hr.font.color.rgb = RGBColor(100, 116, 139)

        ftr = section.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fr = ftr.add_run("Program Studi S1 Sains Data — Fakultas Informatika, Telkom University")
        fr.font.name = "Calibri"
        fr.font.size = Pt(8.5)
        fr.font.color.rgb = RGBColor(100, 116, 139)

    # Title block
    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_before = Pt(4)
    pt.paragraph_format.space_after = Pt(2)
    rt = pt.add_run("DOKUMENTASI IMPLEMENTASI ELT PIPELINE")
    rt.bold = True
    rt.font.name = "Calibri"
    rt.font.size = Pt(18)
    rt.font.color.rgb = RGBColor(15, 23, 42)

    ps = doc.add_paragraph()
    ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ps.paragraph_format.space_before = Pt(0)
    ps.paragraph_format.space_after = Pt(10)
    rs = ps.add_run(
        "Tugas Minggu 11 — Mata Kuliah Big Data\n"
        "Studi Kasus: Analisis Kecelakaan Lalu Lintas Amerika Serikat (2020–2024)\n"
        "Implementasi Live: Apache Airflow 2.10.2 → Airbyte Cloud → Supabase PostgreSQL (raw JSONB) → dbt-postgres → Skema analytics → Power BI"
    )
    rs.font.name = "Calibri"
    rs.font.size = Pt(9.8)
    rs.font.color.rgb = RGBColor(71, 85, 105)

    # Summary metadata table
    add_styled_table(
        doc,
        ["Komponen / Identitas", "Detail Implementasi Aktual"],
        [
            ["Kelompok & Anggota", "Kelompok 8 — Alif Akbar Arraiyan (101032330121) & Farid Yusron Syabani (101032300192)"],
            ["Arsitektur Acuan (Minggu 9)", "Apache Airflow (Orkestrator) → Airbyte (Extract & Load raw JSONB) → Supabase PostgreSQL (skema raw → dbt → skema analytics) → Power BI"],
            ["Orkestrator Live", "Apache Airflow 2.10.2 (Docker Compose @ 100.110.57.7:8080), DAG: nhtsa_elt_airbyte_dbt_pipeline"],
            ["Extract & Load Tool", "Airbyte Cloud (Workspace faridys74@gmail.com, File HTTPS + Postgres Destination v3.0.26)"],
            ["Target Storage Live", "Supabase Cloud PostgreSQL — Project oijoxqstduwxbjlwcjqt (aws-1-ap-southeast-2.pooler.supabase.com:5432, DB size 315 MB)"],
            ["Transform In-Database", "dbt 1.13.0-b1 / dbt-postgres 1.11.0 (Proyek dbt_nhtsa di /opt/airflow/dbt: seed + staging views + analytics tables + 23 tests)"],
            ["Status Eksekusi End-to-End", "BERHASIL (Run ID: manual__2026-11-28T15:22:31.326207+00:00, 5/5 tasks SUCCESS dalam 00:04:00, 23/23 dbt tests PASS)"],
        ],
        [2.1, 4.77],
    )

    # 1. Studi Kasus & Dataset
    add_heading_1(doc, "1. Informasi Studi Kasus dan Dataset")
    add_body(
        doc,
        "Studi kasus Kelompok 8 mengolah data kecelakaan lalu lintas Amerika Serikat periode 2020–2024 untuk analisis tingkat keparahan (Severity), sebaran wilayah dan negara bagian berisiko tinggi, serta pengaruh kondisi cuaca dan durasi insiden pada dashboard Power BI. Melanjutkan pendekatan ETL klasik pada Minggu 10 (Apache Airflow + Apache Beam memproses di RAM sebelum masuk ke public.nhtsa_crash_analytics), tugas Minggu 11 mengimplementasikan rancangan ELT Minggu 9 secara penuh: seluruh data mentah dimuat terlebih dahulu apa adanya sebagai JSONB ke skema raw di Supabase PostgreSQL melalui Airbyte Cloud, lalu dibersihkan dan ditransformasikan langsung di dalam mesin PostgreSQL Supabase oleh dbt-postgres untuk menghasilkan skema terpisah analytics.",
    )
    add_styled_table(
        doc,
        ["No", "Sumber Data", "Lokasi & Format", "Karakteristik Mentah & Jumlah"],
        [
            ["1", "Dataset Kaggle US Accidents (2020–2024)", "US_Accidents_Cleaned_NHTSA_2020-2024.csv (CSV UTF-8 via GitHub raw HTTPS)", "266.656 baris × 21 kolom; waktu berformat teks string; 81 variasi Weather_Condition termasuk 187 baris 'N/A Precipitation'; belum ada kolom turunan BI."],
            ["2", "NHTSA Crash API (GetCaseList)", "data/raw/nhtsa_api_live.json (JSON, states=1,51, 2020–2026)", "1 objek JSON berisi array Results sebanyak 8.798 kasus fatal; tanggal Microsoft epoch '/Date(ms+0000)/' dengan 11 sentinel tahun 0001, 8 baris Persons=0, 8.798 CountyName berakhiran FIPS."],
            ["3", "Referensi NHTSA GetStates", "dbt seed: seeds/nhtsa_states.csv (CSV 53 entitas)", "53 baris referensi otoritatif state AS (State, NHTSA_State_ID, NHTSA_State_Name, NHTSA_Region) yang dimuat ke raw.nhtsa_states."],
        ],
        [0.35, 1.5, 2.2, 2.82],
    )

    # 2. Implementasi Extract
    add_heading_1(doc, "2. Implementasi Tahap Extract (Airbyte Cloud & Seed)")
    add_body(
        doc,
        "Tahap Extract menarik seluruh sumber data tanpa melakukan cleaning, filtering, deduplikasi, maupun transformasi tipe data. Karena endpoint langsung crashviewer.nhtsa.dot.gov mengembalikan HTTP 403 ke klien otomatis dan menu Connector Builder pada workspace Airbyte trial dibatasi HTTP 403, ekstraksi di Airbyte Cloud dijalankan menggunakan konektor bawaan File (CSV, JSON, Excel, Feather, Parquet) dengan penyedia penyimpanan HTTPS: Public Web:",
    )
    add_bullet(doc, "Source 1 — NHTSA Crash API Raw JSON (ID fc85ea0c-0a00-4e44-b6db-8fdb66e7fca3): ", "menarik file JSON mentah data/raw/nhtsa_api_live.json (format json) sebagai payload utuh berisi key Count=8798 dan array Results sepanjang 8.798 objek kasus fatal.")
    add_bullet(doc, "Source 2 — Kaggle US Accidents 2020-2024 Raw (ID af3aba5a-35cb-4489-bf1a-655f066eb019): ", "menarik file CSV US_Accidents_Cleaned_NHTSA_2020-2024.csv sebanyak 266.656 baris × 21 kolom tanpa perubahan struktur ataupun isi.")
    add_bullet(doc, "Source 3 — NHTSA States Seed (seeds/nhtsa_states.csv): ", "53 entitas state referensi dari GetStates yang dimuat ke raw.nhtsa_states via dbt seed.")
    add_figure(doc, "01_extract_airbyte_sources.png", "Gambar 1. Dua Source aktif di Airbyte Cloud (NHTSA Crash API Raw JSON dan Kaggle US Accidents 2020-2024 Raw) dengan status sync berhasil.")

    # 3. Implementasi Load
    add_heading_1(doc, "3. Implementasi Tahap Load (Raw Data ke Supabase Skema raw)")
    add_body(
        doc,
        "Destination Supabase PostgreSQL Raw (ID 9eabb36c-621e-4869-b8af-0210113087b0, konektor Postgres v3.0.26) dihubungkan ke Supabase Session Pooler IPv4 aws-1-ap-southeast-2.pooler.supabase.com:5432 dengan user postgres.oijoxqstduwxbjlwcjqt, SSL Mode require, Default Schema = raw, Airbyte Internal Schema Name = raw, dan opsi Disable Final Tables diaktifkan. Konfigurasi ini membuat Airbyte menulis langsung tabel JSONB mentah ke skema raw tanpa normalisasi atau pembersihan apa pun.",
    )
    add_styled_table(
        doc,
        ["Tabel di Skema `raw`", "Connection / Job ID", "Struktur Kolom", "Jumlah & Bukti Pembacaan Ulang"],
        [
            ["raw.raw_raw__stream_accidents_raw", "924677f4-... (Job 117831568)", "_airbyte_raw_id, _airbyte_extracted_at, _airbyte_meta (jsonb), _airbyte_generation_id, _airbyte_loaded_at, _airbyte_data (jsonb)", "266.656 baris JSONB terverifikasi; 81 variasi Weather_Condition termasuk 187 'N/A Precipitation' tetap utuh."],
            ["raw.raw_raw__stream_nhtsa_api_cases_raw", "0a3a8e3f-... (Job 117831569)", "6 kolom Airbyte v2 dengan payload JSONB utuh {'Count': 8798, 'Results': [...]}", "1 payload JSONB berisi 8.798 elemen Results; 11 tanggal sentinel '/Date(-62135596800000+0000)/' terbukti masih utuh."],
            ["raw.nhtsa_states", "dbt seed (2.44s)", "State, NHTSA_State_ID, NHTSA_State_Name, NHTSA_Region", "53 entitas state referensi berhasil dimuat dan dibaca ulang."],
        ],
        [2.05, 1.45, 1.75, 1.62],
    )
    add_figure(doc, "02_airbyte_connections_sync.png", "Gambar 2. Dua Connection Airbyte Cloud berstatus Healthy dan Succeeded sync menuju Supabase PostgreSQL Raw.")
    add_figure(doc, "03_supabase_raw_schema.png", "Gambar 3. Bukti raw data tersimpan di Supabase Table Editor skema raw (raw.raw_raw__stream_accidents_raw, 266.656 baris kolom _airbyte_data JSONB).")

    # 4. Implementasi Transform
    add_heading_1(doc, "4. Implementasi Tahap Transform (In-Database SQL oleh dbt-postgres)")
    add_body(
        doc,
        "Seluruh inspeksi, pembersihan, dan transformasi data dijalankan di dalam mesin PostgreSQL 17 Supabase menggunakan proyek dbt (Source_Code/dbt_nhtsa) yang dieksekusi oleh /home/airflow/dbt-venv/bin/dbt dari container Airflow. Model staging dimaterialisasi sebagai VIEW pada skema staging (0 MB tambahan) agar ekstraksi JSONB langsung membaca tabel raw.*, kemudian model mart dimaterialisasi sebagai BASE TABLE pada skema terpisah analytics.",
    )
    add_styled_table(
        doc,
        ["Tabel Sumber (raw)", "Permasalahan Raw Data", "Teknik SQL / dbt & Alasan Pemilihan"],
        [
            ["raw_raw__stream_accidents_raw", "Data terbungkus payload JSONB Airbyte (_airbyte_data) & timestamp masih berupa string teks", "Operator JSONB ->> + NULLIF(TRIM(...), '')::TIMESTAMP di staging.stg_accidents untuk mengekstrak 21 atribut dengan tipe SQL tepat."],
            ["raw_raw__stream_accidents_raw", "Weather_Condition terpecah menjadi 81 label (termasuk 187 'N/A Precipitation')", "Regex PostgreSQL (~) & CASE WHEN untuk standardisasi ke 7 Weather_Group + encoding numerik Weather_Code (0..6) guna agregasi BI."],
            ["raw_raw__stream_accidents_raw", "Belum memiliki fitur waktu/durasi turunan & perlu jaminan integritas domain", "Derivasi Accident_Date, Month, Is_Weekend (EXTRACT ISODOW), Duration_Category, dedup ROW_NUMBER(), filter rentang fisik, dan INNER JOIN raw.nhtsa_states."],
            ["raw_raw__stream_nhtsa_api_cases_raw", "Seluruh 8.798 kasus berada dalam nested JSON array _airbyte_data->'Results'", "LATERAL jsonb_array_elements(_airbyte_data->'Results') WITH ORDINALITY di staging.stg_nhtsa_api_cases untuk unnest in-database tanpa Python."],
            ["raw_raw__stream_nhtsa_api_cases_raw", "Format tanggal Microsoft epoch '/Date(ms+0000)/' & 11 tanggal sentinel tahun 0001", "SUBSTRING regex + TIMESTAMP 'epoch' + interval detik, lalu filter EXTRACT(YEAR FROM Crash_Date) BETWEEN 2020 AND 2026 (membuang 11 baris invalid)."],
            ["raw_raw__stream_nhtsa_api_cases_raw", "8 baris memiliki metrik tidak logis (Persons=0 saat Fatals=1) & 8.798 CountyName berakhiran FIPS", "Filter Fatals>=1 AND Persons>=1 AND TotalVehicles>=1 AND Peds>=0 (membuang 8 baris), REGEXP_REPLACE + INITCAP bersihkan FIPS, dedup (state_id, St_Case, Crash_Date), dan LEFT JOIN risk tier dari analytics.accidents."],
        ],
        [1.75, 2.15, 2.97],
    )
    add_figure(doc, "04_airflow_dbt_transform.png", "Gambar 4. Log task dbt_seed_and_run pada Airflow menunjukkan dbt seed (raw.nhtsa_states) dan dbt run (4 model PASS dalam 46.88s).")
    add_figure(doc, "06_supabase_analytics_schema.png", "Gambar 5. Hasil transformasi di Supabase Table Editor skema analytics (analytics.accidents: 266.656 baris × 27 kolom, terpisah dari skema raw).")

    # 5. Integrasi ELT Pipeline
    add_heading_1(doc, "5. Integrasi ELT Pipeline & Koneksi Power BI")
    add_body(
        doc,
        "Seluruh komponen diintegrasikan ke dalam DAG Apache Airflow nhtsa_elt_airbyte_dbt_pipeline (file dags/nhtsa_elt_dag.py di server 100.110.57.7:8080) dengan urutan eksekusi ketat: [trigger_airbyte_nhtsa_api, trigger_airbyte_kaggle_accidents] >> verify_raw_layer_in_supabase >> dbt_seed_and_run >> dbt_test_and_audit. Task verify_raw_layer_in_supabase menjadi gerbang wajib untuk memastikan skema raw sudah terisi lengkap sebelum dbt dijalankan. Untuk lapisan visualisasi, query Power BI pada Source_Code/powerbi_analytics_query.pq diarahkan secara eksklusif membaca tabel matang pada skema analytics (analytics.accidents dan analytics.nhtsa_api_cases) melalui Session Pooler aws-1-ap-southeast-2.pooler.supabase.com:5432.",
    )
    add_figure(doc, "09_diagram_implementation.png", "Gambar 6. Diagram alur implementasi ELT Pipeline aktual Kelompok 8 (menggambarkan komponen live yang dijalankan).")
    add_figure(doc, "08_airflow_elt_dag_end_to_end.png", "Gambar 7. Eksekusi end-to-end DAG nhtsa_elt_airbyte_dbt_pipeline di Apache Airflow UI (5/5 tasks hijau SUCCESS dalam 00:04:00).")

    # 6. Testing & Validation
    add_heading_1(doc, "6. Testing dan Validation")
    add_body(
        doc,
        "Pengujian dilakukan secara otomatis pada Airflow (dbt_test_and_audit yang menjalankan 23 data tests dbt dalam 35.51s dengan status PASS=23 WARN=0 ERROR=0) serta diverifikasi langsung melalui SQL Editor di Supabase PostgreSQL:",
    )
    add_styled_table(
        doc,
        ["Tahapan", "Aspek yang Diuji", "Hasil yang Diharapkan", "Hasil Aktual (Live)", "Status"],
        [
            ["Extract", "Ekstraksi NHTSA API & Kaggle CSV", "8.798 item JSON + 266.656 baris CSV tanpa cleaning", "Airbyte Sources tervalidasi; 8.798 item & 266.656 baris", "Berhasil"],
            ["Load", "Sync Airbyte Cloud ke Supabase raw", "Job Airbyte succeeded & kolom _airbyte_data JSONB terisi", "Job 117831569 & 117831568 succeeded; 266.656 + 1 payload", "Berhasil"],
            ["Load", "Pembacaan ulang raw & data kotor", "11 sentinel tahun 0001 tetap utuh di skema raw", "Query SQL raw menemukan tepat 11 sentinel '-62135596800000'", "Berhasil"],
            ["Transform", "dbt seed & dbt run (staging + marts)", "raw.nhtsa_states (53), staging views (2), analytics tables (2)", "dbt seed PASS=1 (2.44s); dbt run PASS=4 (46.88s)", "Berhasil"],
            ["Transform", "Kualitas analytics.accidents & API", "0 null kunci, 7 grup cuaca, 0 tanggal <2020, 23 dbt tests lulus", "dbt test PASS=23/23 (35.51s); checksum 576.217 & 2.269.732.984", "Berhasil"],
            ["Transform", "Isolasi & retensi skema raw", "Tabel raw tetap utuh terpisah dari skema analytics", "raw 266.656 & 8.798 items utuh; DB total 315 MB (<500 MB)", "Berhasil"],
            ["End-to-End", "Eksekusi DAG Airflow E -> L -> T", "Seluruh 5 task DAG berjalan berurutan tanpa error", "Run manual__2026-11-28T15:22:31 SUCCESS dalam 00:04:00", "Berhasil"],
        ],
        [0.85, 1.5, 1.75, 2.02, 0.75],
    )
    add_styled_table(
        doc,
        ["Tahapan Pipeline", "Jumlah Baris / Item", "Keterangan & Penjelasan Selisih"],
        [
            ["Setelah Extract (Kaggle CSV)", "266.656 baris", "Data mentah awal (21 kolom) ditarik Airbyte tanpa modifikasi."],
            ["Setelah Extract (NHTSA Crash API)", "8.798 item JSON", "Payload mentah array Results dari data/raw/nhtsa_api_live.json."],
            ["Setelah Load Raw (raw.raw_raw__stream_accidents_raw)", "266.656 baris", "Tersimpan utuh dalam kolom _airbyte_data JSONB di Supabase."],
            ["Setelah Load Raw (raw.raw_raw__stream_nhtsa_api_cases_raw)", "1 payload (8.798 item)", "Payload JSONB utuh termasuk 19 entri kotor (11 sentinel + 8 Persons=0)."],
            ["Setelah Load Seed (raw.nhtsa_states)", "53 entitas", "Referensi otoritatif NHTSA GetStates dimuat oleh dbt seed."],
            ["Setelah Transform (analytics.accidents)", "266.656 baris × 27 col", "0 baris terbuang; seluruh baris lolos validasi rentang + JOIN state; 81→7 grup cuaca; checksum Severity = 576.217."],
            ["Setelah Transform (analytics.nhtsa_api_cases)", "8.779 baris × 12 col", "Selisih 19 baris tersaring di dbt SQL: 11 tanggal sentinel tahun 0001 dan 8 baris Persons=0; checksum St_Case = 2.269.732.984."],
            ["Retensi Raw Pasca-Transform (skema raw)", "266.656 / 8.798 item", "100% data mentah tetap dipertahankan & terpisah dari skema analytics."],
        ],
        [2.25, 1.35, 3.27],
    )
    add_figure(doc, "05_airflow_dbt_test_audit.png", "Gambar 8. Log task dbt_test_and_audit menunjukkan 23/23 dbt test PASS dan audit isolasi raw vs analytics.")
    add_figure(doc, "07_supabase_sql_audit.png", "Gambar 9. Verifikasi SQL langsung di Supabase SQL Editor mengonfirmasi jumlah baris skema raw dan skema analytics.")

    # 7. Analisis & Kesimpulan
    add_heading_1(doc, "7. Analisis, Perbandingan ETL vs ELT, dan Kesimpulan")
    add_body(
        doc,
        "Perbandingan Implementasi Minggu 10 (ETL) vs Minggu 11 (ELT): ",
        bold_prefix="1) ",
    )
    add_body(
        doc,
        "Pada Minggu 10, Apache Beam mengekstrak data ke memori lokal (RAM), melakukan cleaning/JOIN sebelum menyentuh database, lalu menulis langsung ke public.nhtsa_crash_analytics sehingga jejak data mentah tidak tersimpan di Supabase. Sebaliknya pada Minggu 11, Airbyte Cloud memuat seluruh payload mentah apa adanya (JSONB) ke skema raw terlebih dahulu, kemudian dbt mengirimkan kueri SQL ke mesin PostgreSQL Supabase untuk membentuk skema analytics. Hasil transformasi terbukti identik persis dengan verifikasi lokal (checksum 576.217 dan 2.269.732.984), sementara 19 baris API kotor tetap terdokumentasi utuh di skema raw.",
        space_after=6,
    )
    add_body(
        doc,
        "Kendala Selama Pengerjaan & Penanganannya: ",
        bold_prefix="2) ",
    )
    add_bullet(doc, "Kapasitas RAM Server (2,8 GiB available di 100.110.57.7): ", "Menjalankan Airbyte self-hosted berbasis Kubernetes/abctl di server 7,7 GiB berisiko OOM, sehingga Airbyte Cloud dipakai untuk Extract & Load tanpa membebani RAM server, sementara Apache Airflow 2.10.2 dan dbt-postgres tetap berjalan ringan di server via NetBird.")
    add_bullet(doc, "Konflik Dependensi & Akses NHTSA/Airbyte Trial: ", "Endpoint live NHTSA mengembalikan HTTP 403 dan Airbyte Connector Builder pada akun trial membatasi HTTP 403; solusinya memakai konektor bawaan Airbyte File (HTTPS) terhadap file mentah di repositori dan memisahkan dbt-postgres ke virtualenv terisolasi /home/airflow/dbt-venv di Dockerfile.")
    add_body(
        doc,
        "Seluruh tahapan ELT Pipeline (Extract → Load Raw → Raw Gate → Transform In-DB dbt → Testing & Audit) telah berjalan otomatis dan terverifikasi secara nyata di Airbyte Cloud, Supabase PostgreSQL, dan Apache Airflow dalam waktu 4 menit 0 detik dengan 23/23 pengujian kualitas data lulus.",
        bold_prefix="Kesimpulan: ",
    )

    # Lampiran
    add_heading_1(doc, "Lampiran — Daftar Artefak & Screenshot Pengumpulan")
    add_styled_table(
        doc,
        ["Path Artefak", "Keterangan Isi"],
        [
            ["Source_Code/dbt_nhtsa/", "Proyek dbt-postgres lengkap (dbt_project.yml, profiles.yml, seed, staging, marts, tests)"],
            ["Source_Code/airflow_dags/nhtsa_elt_dag.py", "DAG Airflow nhtsa_elt_airbyte_dbt_pipeline yang berjalan di 100.110.57.7:8080"],
            ["Source_Code/server_infra/", "Dockerfile (/home/airflow/dbt-venv) & docker-compose.yaml server Airflow+dbt"],
            ["Source_Code/ELT_Pipeline.ipynb & postgres_elt_transform.sql", "Notebook verifikasi reproduktif lokal (SQLite) & referensi SQL PostgreSQL"],
            ["Source_Code/powerbi_analytics_query.pq", "Kueri Power BI Power Query M ke skema analytics Supabase"],
            ["Dataset/", "raw_dataset.csv, raw_nhtsa_api_cases.csv, transformed_dataset.csv, nhtsa_api_cases.csv, supabase_local.db"],
            ["Documentation/", "Dokumentasi_ELT.pdf, Dokumentasi_ELT.docx, elt_metrics.json"],
            ["Screenshots/", "8 screenshot live asli (Airbyte, Supabase raw/analytics/SQL, Airflow Graph & dbt logs) + 09_diagram_implementation.png + pipeline_log.txt"],
        ],
        [2.75, 4.12],
    )

    doc.save(str(DOCX_PATH))
    print(f"[+] Saved DOCX: {DOCX_PATH} ({DOCX_PATH.stat().st_size:,} bytes)")


def convert_docx_to_pdf():
    import win32com.client

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(str(DOCX_PATH.resolve()), ReadOnly=True)
        # 17 = wdFormatPDF
        doc.SaveAs2(str(PDF_PATH.resolve()), FileFormat=17)
        doc.Close(False)
    finally:
        word.Quit()
    time.sleep(0.5)
    print(f"[+] Saved PDF:  {PDF_PATH} ({PDF_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_docx()
    convert_docx_to_pdf()
