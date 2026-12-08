FROM apache/airflow:2.10.2

USER airflow
RUN pip install --no-cache-dir \
    apache-beam==2.59.0 \
    requests \
    psycopg2-binary \
 && python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir dbt-postgres
