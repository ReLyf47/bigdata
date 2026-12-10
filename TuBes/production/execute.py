"""Execute dbt and compare both PostgreSQL outputs from the Airflow task."""

import argparse
import json
import os
import subprocess
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from psycopg2.extensions import parse_dsn

from production.postgres import connect, initialize, validate

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "runtime/production"


def dbt():
    started = perf_counter()
    with closing(connect()) as conn, conn:
        initialize(conn, "tubes_elt")
    config = parse_dsn(os.environ.get("TUBES_POSTGRES_DSN") or os.environ["SUPABASE_DB_URI"])
    env = os.environ.copy()
    for key, name in {"host": "DBT_PG_HOST", "port": "DBT_PG_PORT", "user": "DBT_PG_USER",
                      "password": "DBT_ENV_SECRET_PG_PASSWORD", "dbname": "DBT_PG_DB", "sslmode": "DBT_PG_SSLMODE"}.items():
        if key in config:
            env[name] = config[key]
    binary = os.environ.get("TUBES_DBT_BIN", "/home/airflow/dbt-venv/bin/dbt")
    project = ROOT / "production/dbt_tubes"
    step_seconds = {}
    for label, action in (("run", ["run"]), ("publish_elt", ["run-operation", "publish_elt"]), ("test", ["test"])):
        t0 = perf_counter()
        subprocess.run([binary, *action, "--project-dir", str(project), "--profiles-dir", str(project)], env=env, check=True)
        step_seconds[label] = round(perf_counter() - t0, 6)
    with closing(connect()) as conn, conn:
        result = validate(conn, "tubes_elt")
    result.update(seconds=round(perf_counter() - started, 6), step_seconds=step_seconds, status="ok")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "dbt_elt.json").write_text(json.dumps(result, indent=2))


def verify():
    with closing(connect()) as conn, conn:
        quality = {schema: validate(conn, schema) for schema in ("tubes_etl", "tubes_elt")}
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout = 0")
            cur.execute("""SELECT column_name, data_type FROM information_schema.columns
                WHERE table_schema = 'tubes_etl' AND table_name = 'fact_accident' ORDER BY ordinal_position""")
            columns = cur.fetchall()
            mismatch_exprs = []
            real_columns = []
            max_delta_exprs = []
            for name, kind in columns:
                if kind == "double precision":
                    cond = f"((a.{name} IS NULL) <> (b.{name} IS NULL) OR coalesce(abs(a.{name} - b.{name}) > 0.000001, false))"
                    real_columns.append(name)
                    max_delta_exprs.append(f"coalesce(max(abs(a.{name} - b.{name})), 0.0)")
                else:
                    cond = f"a.{name} IS DISTINCT FROM b.{name}"
                mismatch_exprs.append(f"count(*) FILTER (WHERE {cond})")
            col_names = [name for name, _ in columns]
            cur.execute(
                f"""SELECT count(*),
                           count(*) FILTER (WHERE a.accident_id IS NULL OR b.accident_id IS NULL),
                           {', '.join(mismatch_exprs)},
                           {', '.join(max_delta_exprs)}
                    FROM tubes_etl.fact_accident a
                    FULL JOIN tubes_elt.fact_accident b USING (accident_id)"""
            )
            row = cur.fetchone()
            rows_joined = row[0]
            missing_id_rows = row[1]
            mismatches_by_column = dict(zip(col_names, row[2:2 + len(col_names)]))
            max_abs_delta = dict(zip(real_columns, row[2 + len(col_names):]))
            differences = missing_id_rows + sum(mismatches_by_column.values())
            if differences:
                raise ValueError(f"ETL/ELT berbeda ({differences} selisih): missing_id={missing_id_rows}, cols={mismatches_by_column}")

            dimensions_checked = {}
            for name in ("dim_state", "dim_date", "dim_weather"):
                cur.execute(f"""(SELECT * FROM tubes_etl.{name} EXCEPT SELECT * FROM tubes_elt.{name})
                    UNION ALL (SELECT * FROM tubes_elt.{name} EXCEPT SELECT * FROM tubes_etl.{name})""")
                diff_sample = cur.fetchone()
                if diff_sample:
                    raise ValueError(f"ETL/ELT berbeda pada {name}: {diff_sample}")
                cur.execute(f"SELECT count(*) FROM tubes_etl.{name}")
                etl_cnt = cur.fetchone()[0]
                cur.execute(f"SELECT count(*) FROM tubes_elt.{name}")
                elt_cnt = cur.fetchone()[0]
                dimensions_checked[name] = {"etl_rows": etl_cnt, "elt_rows": elt_cnt, "differences": 0}

            cur.execute("""
                SELECT tc.table_schema, tc.table_name, tc.constraint_name, tc.constraint_type,
                       string_agg(kcu.column_name, ', ' ORDER BY kcu.ordinal_position) AS columns
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_schema = kcu.constraint_schema
                 AND tc.constraint_name = kcu.constraint_name
                WHERE tc.table_schema IN ('tubes_etl', 'tubes_elt')
                  AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY')
                GROUP BY tc.table_schema, tc.table_name, tc.constraint_name, tc.constraint_type
                ORDER BY tc.table_schema, tc.table_name, tc.constraint_type, tc.constraint_name
            """)
            constraints = [
                {"schema": r[0], "table": r[1], "constraint": r[2], "type": r[3], "columns": r[4]}
                for r in cur.fetchall()
            ]

            cur.execute("SELECT pg_database_size(current_database()), pg_size_pretty(pg_database_size(current_database()))")
            db_bytes, db_pretty = cur.fetchone()
            cur.execute("""
                SELECT n.nspname, sum(pg_total_relation_size(c.oid))::bigint AS bytes,
                       pg_size_pretty(sum(pg_total_relation_size(c.oid))::bigint) AS pretty
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname IN ('tubes_raw', 'tubes_staging', 'tubes_etl', 'tubes_elt')
                  AND c.relkind IN ('r', 'p')
                GROUP BY n.nspname
                ORDER BY n.nspname
            """)
            schema_sizes = {r[0]: {"bytes": int(r[1]), "pretty": r[2]} for r in cur.fetchall()}

            raw_statements = (ROOT / "analysis.sql").read_text().strip().rstrip(";").split(";\n")
            outputs = {}
            for schema in ("tubes_etl", "tubes_elt"):
                cur.execute(f"SET LOCAL search_path TO {schema}, public")
                outputs[schema] = {}
                for raw_stmt in raw_statements:
                    title = raw_stmt.strip().splitlines()[0].removeprefix("-- ")
                    statement = (raw_stmt.replace("sum(severity = 4)", "sum((severity = 4)::integer)")
                                 .replace("avg(severity = 4)", "avg((severity = 4)::integer)")
                                 .replace("avg(nhtsa_fatal_cases IS NOT NULL)", "avg((nhtsa_fatal_cases IS NOT NULL)::integer)")
                                 .replace("round(avg(duration_min), 2)", "round(avg(duration_min)::numeric, 2)")
                                 .replace("round(avg_duration_min, 2)", "round(avg_duration_min::numeric, 2)")
                                 .replace("round(nhtsa_fatalities_per_case, 4)", "round(nhtsa_fatalities_per_case::numeric, 4)"))
                    cur.execute(statement)
                    outputs[schema][title] = [dict(zip([c[0] for c in cur.description], r)) for r in cur.fetchall()]
            if outputs["tubes_etl"] != outputs["tubes_elt"]:
                raise ValueError("Hasil query analitik ETL dan ELT berbeda")
    result = {
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "warehouse": "PostgreSQL",
        "quality": quality,
        "rows_matched": rows_joined,
        "different_rows": differences,
        "numeric_tolerance": 1e-6,
        "mismatches_by_column": mismatches_by_column,
        "max_abs_delta_by_real_column": max_abs_delta,
        "dimensions_checked": dimensions_checked,
        "constraints": constraints,
        "database_sizes": {"database_bytes": int(db_bytes), "database_pretty": db_pretty, "schemas": schema_sizes},
        "queries": outputs,
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "postgres_verification.json").write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps({"rows_matched": rows_joined, "different_rows": differences, "quality": quality}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("dbt", "verify"))
    args = parser.parse_args()
    {"dbt": dbt, "verify": verify}[args.action]()
