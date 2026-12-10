"""Manual ETL/ELT comparison using the existing Week 10/11 server services."""

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator


ROOT = Path(os.environ.get("TUBES_ROOT", "/opt/airflow/scripts/TuBes"))


def command(arguments):
    with subprocess.Popen(arguments, cwd=ROOT, env=os.environ.copy(),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as process:
        for line in process.stdout:
            print(line.rstrip(), flush=True)
        if process.wait():
            raise RuntimeError(f"Pipeline command failed with exit {process.returncode}")


def beam_etl():
    command([os.environ.get("TUBES_BEAM_PYTHON", "python"),
             "-m", "production.beam_etl"])


def elt_sync():
    command([os.environ.get("TUBES_PYTHON", "python"), "-m", "production.airbyte", "sync"])


def dbt_transform():
    command([os.environ.get("TUBES_PYTHON", "python"), "-m", "production.execute", "dbt"])


def compare_warehouses():
    command([os.environ.get("TUBES_PYTHON", "python"), "-m", "production.execute", "verify"])


with DAG("tubes_etl_elt_production", start_date=datetime(2026,12,8), schedule=None,
         catchup=False, max_active_runs=1, tags=["tubes", "beam", "airbyte", "dbt", "supabase"],
         default_args={"owner":"kelompok8", "retries":1,"retry_delay":timedelta(minutes=1)}) as dag:
    etl_task=PythonOperator(task_id="etl_beam_to_supabase",python_callable=beam_etl)
    raw_task=PythonOperator(task_id="elt_airbyte_to_supabase_raw",python_callable=elt_sync)
    dbt_task=PythonOperator(task_id="elt_dbt_transform_and_test",python_callable=dbt_transform)
    audit_task=PythonOperator(task_id="compare_every_row_and_analytics",python_callable=compare_warehouses)
    etl_task >> raw_task >> dbt_task >> audit_task
