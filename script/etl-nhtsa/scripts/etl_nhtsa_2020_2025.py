import os
import io
import csv
import zipfile
import calendar
import requests
import psycopg2
from psycopg2.extras import execute_values
import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions

TARGET_YEARS = list(range(2020, 2026))
BATCH_SIZE = 20000


def get_row_counts_by_year(db_uri):
    """Mengecek jumlah baris per tahun yang sudah tersimpan di Supabase."""
    conn = psycopg2.connect(db_uri)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT EXTRACT(YEAR FROM crash_date)::INT AS yr, COUNT(*)
                FROM public.nhtsa_crash_analytics
                GROUP BY yr;
            """)
            return {row[0]: row[1] for row in cur.fetchall()}
    finally:
        conn.close()


def fetch_nhtsa_sequential_years(db_uri):
    """
    Extract Sequential Incremental:
    Menarik 300 baris dari tahun aktif (mulai 2020). Jika data tahun tersebut
    sudah habis, otomatis lanjut ke tahun berikutnya hingga 2025 selesai.
    """
    existing_counts = get_row_counts_by_year(db_uri)

    for year in TARGET_YEARS:
        offset = existing_counts.get(year, 0)
        fars_url = f"https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/FARS{year}NationalCSV.zip"

        try:
            head_resp = requests.head(
                fars_url,
                headers={"User-Agent": "Mozilla/5.0"},
                allow_redirects=True,
                timeout=15
            )
            if head_resp.status_code != 200:
                print(f"[SKIP] Arsip FARS tahun {year} belum tersedia di server NHTSA (HTTP {head_resp.status_code}).")
                continue

            print(f"[CHECKING] Memeriksa FARS {year} mulai dari baris ke-{offset}...")
            resp = requests.get(fars_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
            resp.raise_for_status()

            year_records = []
            with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
                accident_file = [n for n in z.namelist() if n.lower().endswith("accident.csv")][0]
                with z.open(accident_file) as f:
                    reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"))
                    for i, row in enumerate(reader):
                        if i < offset:
                            continue
                        if i >= offset + BATCH_SIZE:
                            break
                        row["_source_year"] = year
                        year_records.append(row)

            if year_records:
                print(
                    f"[EXTRACT] Tahun {year}: menarik {len(year_records)} baris baru "
                    f"(baris ke-{offset + 1} s.d. {offset + len(year_records)})."
                )
                return year_records
            else:
                print(f"[DONE YEAR] Data FARS tahun {year} sudah habis ({offset} baris). Lanjut ke tahun berikutnya...")

        except Exception as e:
            print(f"[EXTRACT ERROR] Gagal memproses tahun {year}: {e}")
            raise

    print("[COMPLETED] Seluruh data dari tahun 2020 hingga 2025 telah selesai dimuat ke Supabase.")
    return []


def fetch_kaggle_lookup_to_memory():
    """
    Extract 2 (Kaggle API In-Memory):
    Mengunduh dataset referensi wilayah AS dari Kaggle langsung ke RAM
    dan mengubahnya menjadi dictionary lookup untuk proses join di Apache Beam.
    """
    username = os.getenv("KAGGLE_USERNAME")
    key = os.getenv("KAGGLE_KEY")
    dataset_slug = os.getenv("KAGGLE_DATASET", "omer2040/usa-states-to-region")

    weather_lookup = {
        "1": "Clear / Normal",
        "2": "Rain",
        "3": "Snow / Sleet",
        "4": "Fog / Smoke",
        "5": "Blowing Sand / Soil / Dirt",
        "6": "Severe Crosswinds",
        "7": "Blowing Snow",
        "8": "Other",
        "10": "Cloudy"
    }
    state_region_lookup = {}

    if not username or not key or "username_kaggle" in username:
        print("[KAGGLE WARN] Kredensial Kaggle di .env belum diisi, melewati pengayaan wilayah.")
        return {"weather": weather_lookup, "region": state_region_lookup}

    kaggle_url = f"https://www.kaggle.com/api/v1/datasets/download/{dataset_slug}"
    resp = requests.get(kaggle_url, auth=(username, key), timeout=30)
    resp.raise_for_status()


    with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
        csv_files = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if csv_files:
            with z.open(csv_files[0]) as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))
                for row in reader:
                    st = (row.get("State") or row.get("state") or "").strip().lower()
                    reg = (row.get("Region") or row.get("region") or "").strip()
                    if st and reg:
                        state_region_lookup[st] = reg

    print(f"[EXTRACT KAGGLE] Berhasil memuat {len(state_region_lookup)} referensi wilayah dari Kaggle di RAM.")
    return {"weather": weather_lookup, "region": state_region_lookup}

def sanitize_crash_date(year_str, month_raw, day_raw):
    """Memastikan format tanggal selalu valid (menangani kode 98/99 'Unknown' pada data FARS)."""
    yr = int(year_str)
    mo = int(month_raw) if str(month_raw).isdigit() and 1 <= int(month_raw) <= 12 else 1
    max_day = calendar.monthrange(yr, mo)[1]
    dy = int(day_raw) if str(day_raw).isdigit() and 1 <= int(day_raw) <= max_day else 1
    return f"{yr}-{str(mo).zfill(2)}-{str(dy).zfill(2)}"


class CleanAndEnrichDoFn(beam.DoFn):
    """Transform: Pembersihan, pembuatan Primary Key unik, dan join NHTSA + Kaggle di RAM."""
    def __init__(self, kaggle_lookups):
        self.weather_lookup = kaggle_lookups.get("weather", {})
        self.region_lookup = kaggle_lookups.get("region", {})

    def process(self, record):
        raw_case = str(record.get("ST_CASE") or "").strip()
        if not raw_case:
            return

        year = str(record.get("YEAR") or record.get("_source_year")).strip()
        unique_case_id = f"{year}-{raw_case}"
        crash_date = sanitize_crash_date(year, record.get("MONTH"), record.get("DAY"))

        raw_state = str(record.get("STATENAME") or record.get("STATE") or "Unknown").strip()
        region = self.region_lookup.get(raw_state.lower())
        enriched_state = f"{raw_state} ({region})" if region else raw_state

        county_name = str(record.get("COUNTYNAME") or record.get("COUNTY") or "Unknown").strip()
        total_vehicles = int(record.get("VE_TOTAL") or 0)
        total_fatalities = int(record.get("FATALS") or 0)

        weather_code = str(record.get("WEATHER") or "1").strip()
        weather_desc = self.weather_lookup.get(weather_code, "Other / Unknown")

        yield (
            unique_case_id,
            crash_date,
            enriched_state,
            county_name,
            total_vehicles,
            total_fatalities,
            weather_desc
        )


class WriteToSupabaseDoFn(beam.DoFn):
    """Load: Memuat batch data bersih ke PostgreSQL Supabase."""
    def __init__(self, db_uri):
        self.db_uri = db_uri

    def process(self, batch):
        if not batch:
            return
        conn = psycopg2.connect(self.db_uri)
        try:
            with conn.cursor() as cur:
                query = """
                    INSERT INTO public.nhtsa_crash_analytics (
                        case_id, crash_date, state_name, county_name,
                        total_vehicles, total_fatalities, weather_category
                    ) VALUES %s
                    ON CONFLICT (case_id) DO UPDATE SET
                        total_vehicles = EXCLUDED.total_vehicles,
                        total_fatalities = EXCLUDED.total_fatalities,
                        weather_category = EXCLUDED.weather_category,
                        updated_at = CURRENT_TIMESTAMP;
                """
                execute_values(cur, query, batch)
            conn.commit()
            print(f"[LOAD] Berhasil menyimpan {len(batch)} baris ke Supabase.")
        finally:
            conn.close()


def run_pipeline():
    db_uri = os.getenv("SUPABASE_DB_URI")
    if not db_uri:
        raise ValueError("SUPABASE_DB_URI tidak ditemukan di environment (.env).")

    raw_crashes = fetch_nhtsa_sequential_years(db_uri)
    if not raw_crashes:
        return

    weather_lookup = fetch_kaggle_lookup_to_memory()
    options = PipelineOptions(["--runner=DirectRunner"])

    with beam.Pipeline(options=options) as p:
        (
            p
            | "ReadFromMemory" >> beam.Create(raw_crashes)
            | "CleanAndJoin" >> beam.ParDo(CleanAndEnrichDoFn(weather_lookup))
            | "BatchRecords" >> beam.BatchElements(min_batch_size=50, max_batch_size=300)
            | "LoadToSupabase" >> beam.ParDo(WriteToSupabaseDoFn(db_uri))
        )


if __name__ == "__main__":
    run_pipeline()
