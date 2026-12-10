"""Shared PostgreSQL contracts for the two isolated TuBes warehouse schemas."""

import csv
import io
import os
from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {"tubes_etl", "tubes_elt"}


def connect():
    dsn = os.environ.get("TUBES_POSTGRES_DSN") or os.environ.get("SUPABASE_DB_URI")
    if not dsn:
        raise RuntimeError("Isi TUBES_POSTGRES_DSN atau SUPABASE_DB_URI")
    return psycopg2.connect(dsn, connect_timeout=20, application_name="tubes_pipeline")


def initialize(conn, schema):
    if schema not in SCHEMAS:
        raise ValueError("Skema warehouse TuBes tidak dikenal")
    with conn.cursor() as cur:
        cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
        cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))
        cur.execute((ROOT / "production/warehouse.sql").read_text())
        with (ROOT / "reference/nhtsa_states.csv").open() as stream:
            execute_values(cur, """INSERT INTO ref_state VALUES %s
                ON CONFLICT (state_code) DO UPDATE SET state_name=EXCLUDED.state_name,state_id=EXCLUDED.state_id""",
                [(r["State"], r["NHTSA_State_Name"], int(r["NHTSA_State_ID"])) for r in csv.DictReader(stream)])


def validate(conn, schema):
    if schema not in SCHEMAS:
        raise ValueError(schema)
    with conn.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = 0")
        cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))
        cur.execute("""SELECT count(*),count(distinct accident_id),count(distinct state_code),
           count(distinct date_trunc('month',start_time)),count(distinct severity),
           count(*) FILTER (WHERE nhtsa_fatal_cases IS NOT NULL),
           count(*) FILTER (WHERE severity NOT BETWEEN 1 AND 4 OR distance_mi < 0
             OR temperature_f NOT BETWEEN -100 AND 150 OR duration_min < 0
             OR distance_norm NOT BETWEEN 0 AND 1 OR temperature_norm NOT BETWEEN 0 AND 1),
           count(*) FILTER (WHERE abs(duration_min-extract(epoch from (end_time-start_time))/60)>0.000001)
           FROM fact_accident""")
        total, unique, states, months, severities, covered, invalid, features = cur.fetchone()
        cur.execute("SELECT count(*) FROM dashboard_accidents")
        joined = cur.fetchone()[0]
        cur.execute("""SELECT column_name,data_type FROM information_schema.columns
            WHERE table_schema=%s AND table_name='fact_accident' ORDER BY ordinal_position""", (schema,))
        actual_types = cur.fetchall()
        columns = len(actual_types)
        expected_types = ["text", "date", "text", "integer",
                          "timestamp without time zone", "timestamp without time zone", "integer",
                          *(["double precision"] * 5), *(["integer"] * 5), "double precision"]
        cur.execute("""SELECT count(*) FROM fact_accident WHERE
            accident_id IS NULL OR date_key IS NULL OR state_code IS NULL OR weather_key IS NULL
            OR start_time IS NULL OR end_time IS NULL OR severity IS NULL OR distance_mi IS NULL
            OR temperature_f IS NULL OR duration_min IS NULL OR distance_norm IS NULL
            OR temperature_norm IS NULL OR crash_hour IS NULL OR is_weekend IS NULL OR rush_hour IS NULL""")
        missing_required = cur.fetchone()[0]
        checks = dict(minimum_size=total >= 200000 and columns >= 12, uniqueness=total == unique,
                      null_check=missing_required == 0, range_check=invalid == 0,
                      datatype_consistency=[kind for _, kind in actual_types] == expected_types,
                      referential_integrity=total == joined,
                      distribution=states >= 30 and months >= 36 and severities == 4 and 0 < covered < total,
                      derived_features=features == 0)
        # PostgreSQL NOT NULL, typed columns, CHECK and foreign keys enforce load-time contracts.
        if not all(checks.values()):
            raise ValueError(f"Warehouse quality failed: {checks}")
        return {"rows": total,"columns": columns,"states":states,"months":months,
                "nhtsa_covered_rows": covered,"checks":checks}


def load_etl(dimensions, facts, source_metadata):
    with closing(connect()) as conn, conn:
        initialize(conn, "tubes_etl")
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('tubes_etl'))")
            cur.execute("TRUNCATE fact_accident,dim_date,dim_state,dim_weather")
            for table, records in dimensions.items():
                execute_values(cur, sql.SQL("INSERT INTO {} VALUES %s").format(sql.Identifier(table)), records, page_size=1000)
            output = io.StringIO()
            facts.to_csv(output, index=False, header=False, na_rep="\\N")
            output.seek(0)
            cur.copy_expert("COPY fact_accident FROM STDIN WITH (FORMAT CSV, NULL '\\N')", output)
        return validate(conn, "tubes_etl")


if __name__ == "__main__":
    with closing(connect()) as conn, conn:
        initialize(conn, "tubes_elt")
        initialize(conn, "tubes_etl")
