import os
import io
import csv
import zipfile
import calendar
from collections import defaultdict
import requests
import psycopg2
from psycopg2.extras import execute_values
import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions

SNAPSHOT_YEAR = 2026
PER_STATE_LIMIT = 1000


def fetch_nhtsa_all_states_to_memory():
    """Extract 1: Menarik data NHTSA FARS merata dari seluruh negara bagian langsung ke RAM."""
    fars_url = f"https://static.nhtsa.gov/nhtsa/downloads/FARS/{SNAPSHOT_YEAR}/National/FARS{SNAPSHOT_YEAR}NationalCSV.zip"
    resp = requests.get(fars_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    resp.raise_for_status()

    records = []
    state_counts = defaultdict(int)

    with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
        accident_file = [n for n in z.namelist() if n.lower().endswith("accident.csv")][0]
        with z.open(accident_file) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"))
            for row in reader:
                state_key = str(row.get("STATE") or row.get("STATENAME") or "Unknown")
                if state_counts[state_key] < PER_STATE_LIMIT:
                    row["_source_year"] = SNAPSHOT_YEAR
                    records.append(row)
                    state_counts[state_key] += 1

    print(
        f"[EXTRACT NHTSA] Berhasil menarik {len(records)} baris tahun {SNAPSHOT_YEAR} "
        f"dari {len(state_counts)} negara bagian di RAM."
    )
    return records


def fetch_kaggle_lookup_to_memory():
    """Extract 2: Menarik referensi wilayah AS dari Kaggle API langsung ke RAM."""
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
    """Memastikan format tanggal valid (menangani kode 98/99 pada data FARS)."""
    yr = int(year_str)
    mo = int(month_raw) if str(month_raw).isdigit() and 1 <= int(month_raw) <= 12 else 1
    max_day = calendar.monthrange(yr, mo)[1]
    dy = int(day_raw) if str(day_raw).isdigit() and 1 <= int(day_raw) <= max_day else 1
    return f"{yr}-{str(mo).zfill(2)}-{str(dy).zfill(2)}"


class CleanAndEnrichDoFn(beam.DoFn):
    """Transform: Pembersihan, standardisasi ID lintas tahun, dan join NHTSA + Kaggle di RAM."""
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
                        state_name = EXCLUDED.state_name,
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
        raise ValueError("SUPABASE_DB_URI tidak ditemukan di .env")

    raw_crashes = fetch_nhtsa_all_states_to_memory()
    kaggle_lookups = fetch_kaggle_lookup_to_memory()
    options = PipelineOptions(["--runner=DirectRunner"])

    with beam.Pipeline(options=options) as p:
        (
            p
            | "ReadFromMemory" >> beam.Create(raw_crashes)
            | "CleanAndJoin" >> beam.ParDo(CleanAndEnrichDoFn(kaggle_lookups))
            | "BatchRecords" >> beam.BatchElements(min_batch_size=50, max_batch_size=300)
            | "LoadToSupabase" >> beam.ParDo(WriteToSupabaseDoFn(db_uri))
        )


if __name__ == "__main__":
    run_pipeline()
