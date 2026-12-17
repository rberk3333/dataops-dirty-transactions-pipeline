"""Airflow DAG: sync the main-branch application on spark_client and run it."""
from datetime import datetime

from airflow import DAG
from airflow.providers.ssh.operators.ssh import SSHOperator

PROJECT_DIR = "/opt/dataops-dirty-transactions-pipeline"

with DAG(
    dag_id="dataops_dirty_transactions_pipeline",
    description="RustFS -> Pandas cleaning on spark_client -> PostgreSQL full load",
    start_date=datetime(2025, 1, 1),
    schedule=None,  # Triggered by GitHub Actions after a merge/push to main.
    catchup=False,
    tags=["dataops", "rustfs", "pandas", "postgresql", "github"],
) as dag:
    sync_and_run = SSHOperator(
        task_id="sync_main_and_run_pandas_pipeline",
        ssh_conn_id="spark_client_ssh",
        command=(
            "set -e; "
            f"cd {PROJECT_DIR}; "
            "git fetch origin main; "
            "git checkout main; "
            "git reset --hard origin/main; "
            "if [ ! -x .venv/bin/python ]; then "
            "python3 -m venv .venv; "
            "fi; "
            ".venv/bin/pip install -r requirements.txt; "
            ".venv/bin/python -m src.clean_transactions"
        ),
        cmd_timeout=1800,
        get_pty=True,
    )
