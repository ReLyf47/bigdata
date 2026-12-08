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
    dag_id="nhtsa_kaggle_classic_etl",
    default_args=default_args,
    description="Pipeline ETL Klasik NHTSA & Kaggle ke Supabase via Apache Beam",
    schedule_interval="0 2 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["etl", "nhtsa", "apache-beam", "supabase"],
) as dag:

    run_beam_etl = BashOperator(
        task_id="execute_apache_beam_etl",
        bash_command="python /opt/airflow/scripts/etl_nhtsa_beam.py",
    )

    run_beam_etl
