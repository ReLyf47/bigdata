"""Checks outside the benchmark timer, including a full row-by-row comparison."""

import csv
import sqlite3
from itertools import zip_longest


FACT_TYPES = {
    "accident_id": "text", "date_key": "text", "state_code": "text", "weather_key": "integer",
    "start_time": "text", "end_time": "text", "severity": "integer", "distance_mi": "real",
    "temperature_f": "real", "duration_min": "real", "distance_norm": "real",
    "temperature_norm": "real", "crash_hour": "integer", "is_weekend": "integer",
    "rush_hour": "integer", "nhtsa_fatal_cases": "integer", "nhtsa_fatalities": "integer",
    "nhtsa_fatalities_per_case": "real",
}
OPTIONAL = {name for name in FACT_TYPES if name.startswith("nhtsa_")}


def rows(conn, query):
    cursor = conn.execute(query)
    headers = [column[0] for column in cursor.description]
    return [dict(zip(headers, row)) for row in cursor]


def validate_warehouse(conn):
    def count(where="1"):
        return conn.execute(f"SELECT count(*) FROM fact_accident WHERE {where}").fetchone()[0]

    total = count()
    required = set(FACT_TYPES) - OPTIONAL
    null_rows = count(" OR ".join(f"{name} IS NULL" for name in sorted(required)))
    partial_nhtsa = count("""(nhtsa_fatal_cases IS NULL) <> (nhtsa_fatalities IS NULL)
                          OR (nhtsa_fatal_cases IS NULL) <> (nhtsa_fatalities_per_case IS NULL)""")
    distinct = conn.execute("SELECT count(DISTINCT accident_id) FROM fact_accident").fetchone()[0]
    invalid_range = count("""severity NOT BETWEEN 1 AND 4 OR distance_mi < 0 OR duration_min < 0
        OR temperature_f NOT BETWEEN -100 AND 150 OR distance_norm NOT BETWEEN 0 AND 1
        OR temperature_norm NOT BETWEEN 0 AND 1 OR end_time < start_time
        OR crash_hour NOT BETWEEN 0 AND 23 OR is_weekend NOT IN (0, 1) OR rush_hour NOT IN (0, 1)
        OR (nhtsa_fatal_cases IS NOT NULL AND (nhtsa_fatal_cases <= 0 OR nhtsa_fatalities < nhtsa_fatal_cases
            OR abs(nhtsa_fatalities_per_case - 1.0 * nhtsa_fatalities / nhtsa_fatal_cases) > 1e-6))""")
    conditions = []
    for name, kind in FACT_TYPES.items():
        guard = f"{name} IS NOT NULL AND " if name in OPTIONAL else ""
        conditions.append(f"({guard}typeof({name}) <> '{kind}')")
    bad_type = count(" OR ".join(conditions))
    foreign_keys = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    joined = conn.execute("SELECT count(*) FROM dashboard_accidents").fetchone()[0]
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    severity = dict(conn.execute("SELECT severity, count(*) FROM fact_accident GROUP BY severity"))
    states, months = conn.execute("""SELECT count(DISTINCT state_code), count(DISTINCT substr(date_key, 1, 7))
                                     FROM fact_accident""").fetchone()
    context = count("nhtsa_fatal_cases IS NOT NULL")
    columns = len(list(conn.execute("PRAGMA table_info(fact_accident)")))
    invalid_features = conn.execute("""SELECT count(*) FROM dashboard_accidents
        WHERE date(start_time) IS NOT crash_date OR datetime(start_time) IS NOT start_time
           OR datetime(end_time) IS NOT end_time OR abs(duration_min - (unixepoch(end_time) - unixepoch(start_time)) / 60.0) > 1e-6
           OR crash_hour <> cast(strftime('%H', start_time) AS integer)
           OR weekday <> (cast(strftime('%w', crash_date) AS integer) + 6) % 7
           OR crash_year <> cast(strftime('%Y', crash_date) AS integer)
           OR crash_month <> cast(strftime('%m', crash_date) AS integer)
           OR is_weekend <> (weekday >= 5)
           OR rush_hour <> (weekday < 5 AND (crash_hour BETWEEN 7 AND 9 OR crash_hour BETWEEN 16 AND 18))""").fetchone()[0]
    checks = {
        "uniqueness": {"passed": total == distinct, "duplicate_pk_rows": total - distinct},
        "null_check": {"passed": null_rows == partial_nhtsa == 0, "required_null_rows": null_rows,
                       "partial_nhtsa_rows": partial_nhtsa, "nhtsa_uncovered_rows": total - context},
        "range_check": {"passed": invalid_range == 0, "invalid_rows": invalid_range},
        "datatype_consistency": {"passed": bad_type == 0, "invalid_rows": bad_type},
        "referential_integrity": {"passed": foreign_keys == 0 and joined == total and integrity == "ok",
                                  "fk_violations": foreign_keys, "joined_rows": joined, "sqlite": integrity},
        "distribution": {"passed": set(severity) == {1, 2, 3, 4} and max(severity.values()) < 0.99 * total
                         and states >= 30 and months >= 36 and 0 < context < total,
                         "severity_counts": severity, "states": states, "months": months,
                         "nhtsa_covered_rows": context},
        "minimum_size": {"passed": total >= 200_000 and columns >= 12, "rows": total, "columns": columns},
        "derived_features": {"passed": invalid_features == 0, "invalid_rows": invalid_features},
    }
    failures = [name for name, result in checks.items() if not result["passed"]]
    if failures:
        raise ValueError(f"Aturan validasi gagal: {failures}; {checks}")
    return checks


def verify_raw(conn, csv_path, json_path):
    with csv_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        stored = conn.execute("SELECT * FROM raw_accidents ORDER BY raw_row")
        if [col[0] for col in stored.description] != ["raw_row", *header]:
            raise ValueError("Skema CSV raw berbeda dari header snapshot")
        checked = 0
        for checked, (source, raw) in enumerate(zip_longest(reader, stored), start=1):
            if source is None or raw != (checked, *source):
                raise ValueError(f"CSV raw berbeda pada rekaman {checked}")
    documents = conn.execute("SELECT payload FROM raw_nhtsa").fetchall()
    if len(documents) != 1 or documents[0][0].encode("utf-8") != json_path.read_bytes():
        raise ValueError("Payload JSON raw berubah saat load")
    return {"csv_rows_compared": checked, "csv_columns_compared": len(header), "json_byte_exact": True}


def compare(etl_path, elt_path):
    with sqlite3.connect(etl_path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        conn.execute("ATTACH DATABASE ? AS elt", (elt_path.resolve().as_uri() + "?mode=ro",))
        for table in ("dim_date", "dim_state", "dim_weather"):
            for left, right in (("main", "elt"), ("elt", "main")):
                mismatch = conn.execute(f"SELECT * FROM {left}.{table} EXCEPT SELECT * FROM {right}.{table}").fetchone()
                if mismatch:
                    raise ValueError(f"Dimensi berbeda pada {table}: {mismatch}")
        counts = [conn.execute(f"SELECT count(*) FROM {schema}.fact_accident").fetchone()[0]
                  for schema in ("main", "elt")]
        differences = {}
        max_delta = {}
        for name, kind in FACT_TYPES.items():
            left, right = f"a.{name}", f"b.{name}"
            if kind == "real":
                delta = f"abs({left} - {right})"
                differences[name] = f"sum(({left} IS NULL) <> ({right} IS NULL) OR coalesce({delta} > 1e-6, 0))"
                max_delta[name] = f"max({delta})"
            else:
                differences[name] = f"sum({left} IS NOT {right})"
        results = conn.execute(f"""SELECT count(*), {', '.join(differences.values())}, {', '.join(max_delta.values())}
            FROM main.fact_accident a JOIN elt.fact_accident b USING (accident_id)""").fetchone()
        joined = results[0]
        mismatch_by_column = dict(zip(differences, results[1:1 + len(differences)]))
        delta_by_column = dict(zip(max_delta, results[1 + len(differences):]))
        if counts != [joined, joined] or any(mismatch_by_column.values()):
            raise ValueError(f"ETL dan ELT berbeda, baris cocok {joined}/{counts}: {mismatch_by_column}")
        return {"passed": True, "rows_matched": joined, "dimensions_matched": 3,
                "numeric_tolerance": 1e-6, "mismatches_by_column": mismatch_by_column,
                "max_absolute_delta_by_real_column": delta_by_column}
