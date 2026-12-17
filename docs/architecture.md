# Architecture and deployment notes

## Data flow

1. The source CSV is uploaded to RustFS using the S3-compatible API.
2. Airflow discovers the DAG from the GitHub `main` branch through GitDagBundle.
3. A GitHub Actions workflow calls the Airflow REST API after a push to `main`.
4. Airflow executes an SSHOperator against the `spark_client` container.
5. The remote command synchronizes the checked-out repository with `origin/main`.
6. Pandas reads the raw object from RustFS, applies deterministic quality rules, and full-loads PostgreSQL.

## Separation of responsibilities

- GitHub Actions: CI checks and event-based Airflow trigger.
- GitDagBundle: DAG source distribution to Airflow.
- Airflow: orchestration and CD execution.
- SSHOperator: remote execution on `spark_client`.
- Pandas: data quality transformations.
- RustFS: bronze/raw object storage.
- PostgreSQL: cleaned data serving layer.

## Network requirements

Airflow must resolve and reach the SSH endpoint for `spark_client`. The `spark_client` container must reach RustFS, PostgreSQL, and GitHub. PostgreSQL and RustFS hostnames must be valid from the `spark_client` network namespace.
