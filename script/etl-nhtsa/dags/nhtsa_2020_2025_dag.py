from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="nhtsa_2020_2025_sequential_etl",
    default_args=default_args,
    description="Pipeline ETL Beruntun FARS 2020-2025 (300 baris/hari)",
    schedule_interval="30 2 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["etl", "nhtsa", "multi-year", "supabase"],
) as dag:

    run_sequential_etl = BashOperator(
        task_id="execute_beam_2020_2025",
        bash_command="python /opt/airflow/scripts/etl_nhtsa_2020_2025.py",
    )

    run_sequential_etl
