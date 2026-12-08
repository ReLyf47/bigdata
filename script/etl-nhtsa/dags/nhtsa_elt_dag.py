"""
Apache Airflow DAG: NHTSA & Kaggle ELT Pipeline (Minggu 11 — Kelompok 8).

Implements the Week 9 ELT architecture:
  1. Extract & Load (Airbyte Cloud -> Supabase schema `raw` JSONB)
  2. Raw Gate Verification (assert raw tables are populated before Transform)
  3. Transform In-Database (`dbt seed` & `dbt run` -> Supabase schema `analytics`)
  4. Quality & Isolation Audit (`dbt test` + row count comparison raw vs analytics)
"""

from datetime import datetime, timedelta
import os
import subprocess
import time
from urllib.parse import urlparse

import psycopg2
import requests
from airflow import DAG
from airflow.operators.python import PythonOperator

AIRBYTE_API_BASE = "https://api.airbyte.com/v1"
CONN_NHTSA_API_ID = "0a3a8e3f-cdb3-45e5-80f5-99b5dd95d7a0"
CONN_KAGGLE_ACCIDENTS_ID = "924677f4-76ad-470a-a551-90f0baa2ceb7"
DBT_BIN = "/home/airflow/dbt-venv/bin/dbt"
DBT_PROJECT_DIR = "/opt/airflow/dbt"

default_args = {
    "owner": "kelompok8_bigdata",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=3),
}


def _get_airbyte_token() -> str:
    """Authenticate against Airbyte Cloud API v1 using Application credentials."""
    client_id = os.getenv("AIRBYTE_CLIENT_ID")
    client_secret = os.getenv("AIRBYTE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise ValueError(
            "AIRBYTE_CLIENT_ID dan AIRBYTE_CLIENT_SECRET wajib diset di ~/etl-nhtsa/.env"
        )
    resp = requests.post(
        f"{AIRBYTE_API_BASE}/applications/token",
        headers={"accept": "application/json", "content-type": "application/json"},
        json={
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise RuntimeError(f"Airbyte token response missing access_token: {resp.text}")
    return token


def _trigger_and_wait_airbyte_sync(connection_id: str, label: str, **context) -> None:
    """Trigger an Airbyte Cloud connection sync and poll until completion."""
    conf = (context.get("dag_run") and context["dag_run"].conf) or {}
    if conf.get("skip_airbyte_sync"):
        print(f"[SKIP] skip_airbyte_sync=True; memakai data raw terakhir untuk {label}")
        return

    token = _get_airbyte_token()
    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    print(f"[AIRBYTE] Memicu sync untuk {label} (connection_id={connection_id}) ...")
    start_resp = requests.post(
        f"{AIRBYTE_API_BASE}/jobs",
        headers=headers,
        json={"connectionId": connection_id, "jobType": "sync"},
        timeout=30,
    )
    start_resp.raise_for_status()
    payload = start_resp.json()
    job_id = payload.get("jobId") or (payload.get("job") or {}).get("id")
    if not job_id:
        raise RuntimeError(f"Gagal membaca jobId dari respons Airbyte: {payload}")
    print(f"[AIRBYTE] Sync dimulai | job_id={job_id}")

    deadline = time.time() + 1200  # max 20 menit
    while time.time() < deadline:
        poll_resp = requests.get(
            f"{AIRBYTE_API_BASE}/jobs/{job_id}",
            headers={"accept": "application/json", "Authorization": f"Bearer {token}"},
            timeout=30,
        )
        poll_resp.raise_for_status()
        job_data = poll_resp.json()
        status = (job_data.get("status") or (job_data.get("job") or {}).get("status") or "").lower()
        print(f"[AIRBYTE] job_id={job_id} | status={status}")
        if status == "succeeded":
            print(f"[AIRBYTE] Sync {label} SUCCEEDED!")
            return
        if status in {"failed", "cancelled", "incomplete"}:
            raise RuntimeError(f"Airbyte sync {label} gagal dengan status={status}: {job_data}")
        time.sleep(15)

    raise TimeoutError(f"Airbyte sync {label} melebihi batas waktu 20 menit (job_id={job_id})")


def _verify_raw_layer_in_supabase() -> None:
    """Gate invariant: pastikan skema `raw` di Supabase terisi sebelum tahap dbt Transform."""
    db_uri = os.getenv("SUPABASE_DB_URI")
    if not db_uri:
        raise ValueError("SUPABASE_DB_URI tidak ditemukan di environment (.env)")

    conn = psycopg2.connect(db_uri)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM raw.raw_raw__stream_accidents_raw;")
            acc_raw = cur.fetchone()[0]
            cur.execute(
                "SELECT COUNT(*), COALESCE(SUM(jsonb_array_length(_airbyte_data->'Results')), 0) "
                "FROM raw.raw_raw__stream_nhtsa_api_cases_raw;"
            )
            api_rows, api_items = cur.fetchone()
    finally:
        conn.close()

    print(
        f"[RAW GATE] raw.raw_raw__stream_accidents_raw={acc_raw:,} rows | "
        f"raw.raw_raw__stream_nhtsa_api_cases_raw={api_rows} payload ({api_items:,} items)"
    )
    if acc_raw < 266656 or api_items < 8798:
        raise AssertionError(
            f"Raw data belum lengkap sebelum transform: acc_raw={acc_raw}, api_items={api_items}"
        )


def _dbt_env_from_supabase_uri() -> dict:
    """Parse SUPABASE_DB_URI into DBT_PG_* environment variables without printing secrets."""
    db_uri = os.getenv("SUPABASE_DB_URI")
    if not db_uri:
        raise ValueError("SUPABASE_DB_URI tidak ditemukan di environment (.env)")
    parsed = urlparse(db_uri)
    env = os.environ.copy()
    env["DBT_PG_HOST"] = parsed.hostname or ""
    env["DBT_PG_PORT"] = str(parsed.port or 5432)
    env["DBT_PG_USER"] = parsed.username or ""
    env["DBT_PG_PASSWORD"] = parsed.password or ""
    env["DBT_PG_DB"] = (parsed.path or "/postgres").lstrip("/") or "postgres"
    env["DBT_TARGET_PATH"] = "/tmp/dbt_target"
    env["DBT_LOG_PATH"] = "/tmp/dbt_logs"
    return env


def _run_dbt_command(subcommands: list[str]) -> None:
    """Execute a dbt CLI command inside the isolated /opt/dbt-venv environment."""
    env = _dbt_env_from_supabase_uri()
    cmd = [DBT_BIN, *subcommands, "--project-dir", DBT_PROJECT_DIR, "--profiles-dir", DBT_PROJECT_DIR]
    print(f"[DBT] Menjalankan: {' '.join(cmd)}")
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
    if proc.stdout:
        print(proc.stdout)
    if proc.stderr:
        print(proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(f"dbt command gagal (exit={proc.returncode})")


def _dbt_seed_and_run() -> None:
    """Run dbt seed (raw reference) followed by dbt run (in-DB transform -> analytics)."""
    _run_dbt_command(["seed"])
    _run_dbt_command(["run"])


def _dbt_test_and_audit() -> None:
    """Run dbt test and audit row counts across raw vs analytics schemas in Supabase."""
    _run_dbt_command(["test"])

    db_uri = os.getenv("SUPABASE_DB_URI")
    conn = psycopg2.connect(db_uri)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM raw.raw_raw__stream_accidents_raw;")
            r_acc = cur.fetchone()[0]
            cur.execute(
                "SELECT SUM(jsonb_array_length(_airbyte_data->'Results')) "
                "FROM raw.raw_raw__stream_nhtsa_api_cases_raw;"
            )
            r_api = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM analytics.accidents;")
            a_acc = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM analytics.nhtsa_api_cases;")
            a_api = cur.fetchone()[0]
    finally:
        conn.close()

    print(
        f"[AUDIT] raw.accidents={r_acc:,} (utuh) -> analytics.accidents={a_acc:,} | "
        f"raw.nhtsa_api_cases={r_api:,} items (utuh) -> analytics.nhtsa_api_cases={a_api:,}"
    )


with DAG(
    dag_id="nhtsa_elt_airbyte_dbt_pipeline",
    default_args=default_args,
    description="ELT Pipeline Minggu 11: Airbyte Cloud (raw JSONB) -> dbt (analytics) di Supabase",
    schedule_interval="0 3 * * *",
    start_date=datetime(2026, 11, 28),
    catchup=False,
    tags=["elt", "airbyte", "dbt", "supabase", "minggu11"],
) as dag:
    t_airbyte_api = PythonOperator(
        task_id="trigger_airbyte_nhtsa_api",
        python_callable=_trigger_and_wait_airbyte_sync,
        op_kwargs={"connection_id": CONN_NHTSA_API_ID, "label": "NHTSA Crash API Raw JSON"},
    )

    t_airbyte_kaggle = PythonOperator(
        task_id="trigger_airbyte_kaggle_accidents",
        python_callable=_trigger_and_wait_airbyte_sync,
        op_kwargs={"connection_id": CONN_KAGGLE_ACCIDENTS_ID, "label": "Kaggle US Accidents Raw"},
    )

    t_verify_raw = PythonOperator(
        task_id="verify_raw_layer_in_supabase",
        python_callable=_verify_raw_layer_in_supabase,
    )

    t_dbt_run = PythonOperator(
        task_id="dbt_seed_and_run",
        python_callable=_dbt_seed_and_run,
    )

    t_dbt_test = PythonOperator(
        task_id="dbt_test_and_audit",
        python_callable=_dbt_test_and_audit,
    )

    [t_airbyte_api, t_airbyte_kaggle] >> t_verify_raw >> t_dbt_run >> t_dbt_test
