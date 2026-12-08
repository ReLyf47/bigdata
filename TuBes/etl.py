"""Transform both raw sources in Python before loading the SQLite star schema."""

import json
from pathlib import Path

import numpy as np
import pandas as pd


STATE_REFERENCE = Path(__file__).resolve().parent / "reference" / "nhtsa_states.csv"
SOURCE_COLUMNS = (
    "ID", "State", "Severity", "Start_Time", "End_Time", "Distance(mi)",
    "Temperature(F)", "Weather_Condition",
)
FACT_COLUMNS = (
    "accident_id", "date_key", "state_code", "weather_key", "start_time", "end_time",
    "severity", "distance_mi", "temperature_f", "duration_min", "distance_norm",
    "temperature_norm", "crash_hour", "is_weekend", "rush_hour", "nhtsa_fatal_cases",
    "nhtsa_fatalities", "nhtsa_fatalities_per_case",
)
WEATHER_GROUPS = tuple(enumerate(("Unknown", "Clear", "Cloudy", "Rain", "Snow", "Fog", "Other")))
WEATHER_RULES = (
    (4, "snow|sleet|ice|wintry"),
    (3, "rain|drizzle|thunder"),
    (5, "fog|mist|haze|smoke"),
    (2, "cloud|overcast"),
    (1, "fair|clear"),
)
WALL_TIME_PATTERN = r"[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?"


def parse_wall_time(values):
    values = values.str.strip()
    valid = values.str.fullmatch(WALL_TIME_PATTERN, na=False)
    seconds = values.where(valid).str.slice(0, 19).str.replace("T", " ", regex=False)
    return pd.to_datetime(seconds, format="%Y-%m-%d %H:%M:%S", errors="coerce")


def clean_numeric(values, minimum, maximum):
    numbers = pd.to_numeric(values, errors="coerce").astype("float64")
    valid = numbers.where(np.isfinite(numbers) & numbers.between(minimum, maximum))
    observed = valid.dropna()
    q1, median, q3 = observed.quantile([0.25, 0.50, 0.75]).fillna(0.0).tolist()
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    filled = valid.fillna(median)
    clipped = filled.clip(lower, upper)
    minimum_observed, maximum_observed = clipped.min(), clipped.max()
    normalized = (clipped - minimum_observed) / (maximum_observed - minimum_observed or 1.0)
    audit = {
        "imputed_rows": int(valid.isna().sum()),
        "clipped_rows": int((clipped != filled).sum()),
        "q1": float(q1),
        "median": float(median),
        "q3": float(q3),
        "lower_fence": float(lower),
        "upper_fence": float(upper),
    }
    return clipped, normalized, audit


def encode_weather(values):
    values = values.str.strip().str.lower()
    missing = values.isna() | values.isin(("", "unknown"))
    categories = [values.str.contains(pattern, regex=True, na=False).to_numpy(dtype=bool)
                  for _, pattern in WEATHER_RULES]
    return np.select([missing.to_numpy(dtype=bool), *categories],
                     [0, *[key for key, _ in WEATHER_RULES]], default=6)


def nhtsa_context(json_path, state_reference):
    with open(json_path, encoding="utf-8") as file:
        records = json.load(file)["Results"]
    cases = pd.DataFrame.from_records(records, columns=["State", "St_Case", "CrashDate", "Fatals"])
    state_codes = state_reference.set_index("NHTSA_State_ID")["State"]
    cases["state_code"] = pd.to_numeric(cases["State"], errors="coerce").map(state_codes)
    milliseconds = cases["CrashDate"].astype("string").str.extract(
        r"^/Date\((-?[0-9]+)(?:[+-][0-9]{4})?\)/$", expand=False
    )
    dates = pd.to_datetime(pd.to_numeric(milliseconds, errors="coerce"), unit="ms", utc=True,
                           errors="coerce")
    cases["crash_year"] = dates.dt.year
    case_ids = pd.to_numeric(cases["St_Case"], errors="coerce")
    fatalities = pd.to_numeric(cases["Fatals"], errors="coerce")
    valid = (cases["state_code"].notna() & cases["crash_year"].between(2016, 2100)
             & case_ids.gt(0) & case_ids.mod(1).eq(0)
             & fatalities.ge(1) & fatalities.mod(1).eq(0))
    cases["case_id"] = case_ids
    cases["fatalities"] = fatalities
    unique = cases.loc[valid].drop_duplicates(["state_code", "crash_year", "case_id"])
    context = unique.groupby(["state_code", "crash_year"], as_index=False).agg(
        nhtsa_fatal_cases=("case_id", "size"), nhtsa_fatalities=("fatalities", "sum")
    )
    context["nhtsa_fatalities_per_case"] = context["nhtsa_fatalities"] / context["nhtsa_fatal_cases"]
    audit = {
        "nhtsa_raw_rows": len(cases),
        "nhtsa_invalid_required": int((~valid).sum()),
        "nhtsa_duplicate_keys": int(valid.sum()) - len(unique),
        "nhtsa_valid_rows": len(unique),
    }
    return context, audit


def transform(csv_path, json_path):
    state_reference = pd.read_csv(STATE_REFERENCE)
    crashes = pd.read_csv(csv_path, usecols=SOURCE_COLUMNS, dtype="string", keep_default_na=False)
    raw_rows = len(crashes)
    crashes.columns = (crashes.columns.str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True)
                       .str.strip("_"))
    crashes = crashes.rename(columns={"id": "accident_id", "state": "state_code"})
    crashes["accident_id"] = crashes["accident_id"].str.strip()
    crashes["state_code"] = crashes["state_code"].str.strip().str.upper()
    crashes["start_time"] = parse_wall_time(crashes["start_time"])
    crashes["severity"] = pd.to_numeric(crashes["severity"], errors="coerce")
    valid = (crashes["accident_id"].ne("") & crashes["start_time"].notna()
             & crashes["state_code"].isin(state_reference["State"])
             & crashes["severity"].isin((1, 2, 3, 4)))
    crashes = crashes.loc[valid].drop_duplicates("accident_id")
    if crashes.empty:
        raise ValueError("No Kaggle accident record has a valid ID, start time, state, and severity.")
    crashes["severity"] = crashes["severity"].astype("int64")

    start = crashes["start_time"]
    end = parse_wall_time(crashes["end_time"])
    repair_end = end.isna() | end.lt(start)
    end = end.mask(repair_end, start)
    crashes["duration_min"] = (end - start).dt.total_seconds() / 60.0
    crashes["start_time"] = start.dt.strftime("%Y-%m-%d %H:%M:%S")
    crashes["end_time"] = end.dt.strftime("%Y-%m-%d %H:%M:%S")
    crashes["date_key"] = start.dt.strftime("%Y-%m-%d")
    crashes["crash_year"] = start.dt.year.astype("int64")
    crashes["crash_hour"] = start.dt.hour.astype("int64")
    crashes["is_weekend"] = start.dt.weekday.ge(5).astype("int64")
    rush_hour = crashes["crash_hour"].between(7, 9) | crashes["crash_hour"].between(16, 18)
    crashes["rush_hour"] = (crashes["is_weekend"].eq(0) & rush_hour).astype("int64")
    crashes["weather_key"] = encode_weather(crashes["weather_condition"])
    crashes = crashes.drop(columns="weather_condition")

    distance, distance_norm, distance_audit = clean_numeric(crashes["distance_mi"], 0, np.inf)
    temperature, temperature_norm, temperature_audit = clean_numeric(crashes["temperature_f"], -100, 150)
    crashes["distance_mi"], crashes["distance_norm"] = distance, distance_norm
    crashes["temperature_f"], crashes["temperature_norm"] = temperature, temperature_norm

    context, audit = nhtsa_context(json_path, state_reference)
    crashes = crashes.merge(context, on=["state_code", "crash_year"], how="left", validate="many_to_one")
    has_context = crashes["nhtsa_fatal_cases"].notna()
    for column in ["nhtsa_fatal_cases", "nhtsa_fatalities"]:
        crashes[column] = crashes[column].astype("Int64").astype(object).where(has_context, None)
    rate = crashes["nhtsa_fatalities_per_case"]
    crashes["nhtsa_fatalities_per_case"] = rate.astype(object).where(has_context, None)

    dates = start.dt.normalize().drop_duplicates().sort_values()
    dates_iso = dates.dt.strftime("%Y-%m-%d")
    dimensions = {
        "dim_state": list(state_reference[["State", "NHTSA_State_Name"]].itertuples(index=False, name=None)),
        "dim_date": list(zip(dates_iso, dates_iso, dates.dt.year, dates.dt.month, dates.dt.weekday)),
        "dim_weather": WEATHER_GROUPS,
    }
    audit.update({
        "kaggle_raw_rows": raw_rows,
        "kaggle_invalid_required": int((~valid).sum()),
        "kaggle_duplicate_ids": int(valid.sum()) - len(crashes),
        "kaggle_kept_rows": len(crashes),
        "end_time_repaired_rows": int(repair_end.sum()),
        "weather_unknown_rows": int(crashes["weather_key"].eq(0).sum()),
        "nhtsa_matched_rows": int(has_context.sum()),
        "distance_imputed_rows": distance_audit["imputed_rows"],
        "temperature_imputed_rows": temperature_audit["imputed_rows"],
        "distance_iqr_clipped_rows": distance_audit["clipped_rows"],
        "temperature_iqr_clipped_rows": temperature_audit["clipped_rows"],
        "distance_iqr": distance_audit,
        "temperature_iqr": temperature_audit,
    })
    return dimensions, crashes.loc[:, list(FACT_COLUMNS)], audit


def load(conn, dimensions, facts):
    conn.executemany("INSERT INTO dim_state (state_code, state_name) VALUES (?, ?)", dimensions["dim_state"])
    conn.executemany(
        "INSERT INTO dim_date (date_key, crash_date, crash_year, crash_month, weekday) VALUES (?, ?, ?, ?, ?)",
        dimensions["dim_date"],
    )
    conn.executemany("INSERT INTO dim_weather (weather_key, weather_group) VALUES (?, ?)",
                     dimensions["dim_weather"])
    columns = ", ".join(FACT_COLUMNS)
    placeholders = ", ".join("?" for _ in FACT_COLUMNS)
    conn.executemany(f"INSERT INTO fact_accident ({columns}) VALUES ({placeholders})",
                     facts.itertuples(index=False, name=None))
