# DataOps – Dirty Store Transactions Pipeline

An end-to-end DataOps pipeline that ingests a dirty CSV file from RustFS (S3-compatible object storage), cleans it with Pandas on `spark_client`, and performs a full load into PostgreSQL.

## Architecture

```text
GitHub (dev -> Pull Request -> main)
                  |
          GitHub Actions (CI)
          - install dependencies
          - run unit tests
                  |
       GitHub Actions (main push)
          - trigger Airflow REST API
                  |
     Airflow 3 + GitDagBundle (main)
                  |
             SSHOperator
                  |
        spark_client container
        - git sync from main
        - run Pandas application
                  |
       RustFS: dataops-bronze
       raw/dirty_store_transactions.csv
                  |
           Pandas cleaning
                  |
       PostgreSQL: traindb
       public.clean_data_transactions
```

## Repository structure

```text
.
├── .github/workflows/
│   ├── ci.yml
│   └── trigger-airflow.yml
├── dags/
│   └── dataops_pipeline.py
├── docs/
│   └── architecture.md
├── scripts/
│   └── upload_to_rustfs.py
├── src/
│   ├── __init__.py
│   ├── clean_transactions.py
│   └── config.py
├── tests/
│   └── test_clean_transactions.py
├── .env.example
├── .gitignore
└── requirements.txt
```

## 1. Prerequisites

- GitHub repository with `dev` and `main` branches.
- Airflow 3.x configured with a Git DAG bundle that tracks this repository's `main` branch.
- An SSH connection in Airflow named `spark_client_ssh`.
- A `spark_client` container with Git, Python, and SSH server access.
- RustFS S3 API endpoint and credentials.
- PostgreSQL database `traindb`, schema `public`.

> The repository intentionally contains no passwords, tokens, or environment-specific IP addresses. Configure them in the relevant container environment and GitHub Actions secrets.

## 2. RustFS configuration

Create a `.env` file from `.env.example` for local upload/testing. Set the real RustFS endpoint and credentials.

Upload the source CSV:

```bash
python -m pip install -r requirements.txt
python scripts/upload_to_rustfs.py
```

The expected object is:

```text
s3://dataops-bronze/raw/dirty_store_transactions.csv
```

The upload script creates the bucket if it does not already exist.

## 3. Configure `spark_client`

Clone the repository once inside the `spark_client` container (bootstrap only; application files are thereafter updated from Git automatically):

```bash
git clone -b main https://github.com/<GITHUB_OWNER>/<REPOSITORY>.git /opt/dataops-dirty-transactions-pipeline
cd /opt/dataops-dirty-transactions-pipeline
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

For a private repository, configure a deploy key or another non-interactive Git authentication method on `spark_client`. Do not put a token in the DAG or repository.

Provide the following environment variables to the `spark_client` process/container:

- `RUSTFS_ENDPOINT_URL`
- `RUSTFS_ACCESS_KEY`
- `RUSTFS_SECRET_KEY`
- `RUSTFS_BUCKET` (default: `dataops-bronze`)
- `RUSTFS_OBJECT_KEY` (default: `raw/dirty_store_transactions.csv`)
- `POSTGRES_HOST`
- `POSTGRES_PORT` (default: `5432`)
- `POSTGRES_DB` (default: `traindb`)
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_SCHEMA` (default: `public`)
- `POSTGRES_TABLE` (default: `clean_data_transactions`)

Important: `POSTGRES_HOST` must be reachable from inside `spark_client`. Do not automatically use `localhost` unless PostgreSQL runs in the same container.

## 4. Configure Airflow

### SSH connection

Create an Airflow connection with:

- Connection ID: `spark_client_ssh`
- Connection type: SSH
- Host: the SSH-reachable hostname of `spark_client`
- Login and authentication: a dedicated SSH user/key

The DAG uses `SSHOperator` to connect to `spark_client`, synchronize the working tree with `origin/main`, and execute the Pandas application there.

### GitDagBundle

Configure Airflow's Git DAG bundle to use this repository and the `main` branch. The DAG bundle must point to the `dags/` directory in this repository. The exact configuration mechanism depends on the Airflow deployment; follow the GitDagBundle configuration supported by the installed Airflow version.

The GitHub Actions workflow triggers the DAG through Airflow's REST API after a push to `main`. GitDagBundle makes the DAG source available to Airflow; the REST API trigger starts the run.

## 5. GitHub Actions secrets

Add these repository secrets under **Settings → Secrets and variables → Actions**:

- `AIRFLOW_API_URL`: Airflow API base URL, e.g. `https://airflow.example.com`
- `AIRFLOW_USERNAME`: Airflow API username
- `AIRFLOW_PASSWORD`: Airflow API password

The `trigger-airflow.yml` workflow runs only after changes are pushed/merged to `main`.

## 6. Development and Pull Request workflow

```bash
git clone https://github.com/<GITHUB_OWNER>/<REPOSITORY>.git
cd <REPOSITORY>
git checkout -b dev
# make changes
git add .
git commit -m "Build DataOps transactions pipeline"
git push -u origin dev
```

Open a Pull Request from `dev` to `main`. Review and approve the PR before merging. CI runs the unit tests on pull requests. A successful merge to `main` triggers Airflow.

## 7. Run the application manually for a smoke test

From the repository root on `spark_client`:

```bash
. .venv/bin/activate
python -m src.clean_transactions
```

The application reads the object from RustFS and replaces the target table using a full load (`if_exists="replace"`).

## 8. Data quality rules

The Pandas application applies these rules:

1. Normalize column names to lowercase snake_case.
2. Trim whitespace and remove surrounding noise from text fields.
3. Clean store locations while retaining meaningful letters and spaces.
4. Remove non-alphanumeric noise from product identifiers.
5. Parse currency fields by removing `$` and converting to numeric values.
6. Parse transaction dates; rows with invalid required dates or missing required identifiers are excluded.
7. Remove exact duplicate records.
8. Impute missing numeric values with the column median.
9. Fill missing categorical values with `Unknown`.
10. Write the cleaned result to PostgreSQL.

The cleaning function is separated from I/O so it can be unit tested independently.

## 9. Target table

- Database: `traindb`
- Schema: `public`
- Table: `clean_data_transactions`

The application creates/replaces the table during each run. This is intentional because the assignment allows a full load.

## 10. Security notes

- Never commit `.env`, passwords, access keys, private keys, or GitHub tokens.
- Use GitHub Actions secrets for Airflow API credentials.
- Use a dedicated least-privilege PostgreSQL user.
- Use a dedicated SSH key/user for Airflow-to-`spark_client` access.
- For a private GitHub repository, use a deploy key or credential helper on `spark_client`.

## Troubleshooting

- **SSH connection fails:** verify the Airflow connection ID, SSH port, username, key, and container network.
- **Git pull fails:** verify `spark_client` can reach GitHub and has read access to the repository.
- **RustFS connection fails:** verify endpoint URL, bucket, access key, secret key, and S3 API compatibility.
- **PostgreSQL connection fails:** verify `POSTGRES_HOST` from inside `spark_client`, credentials, database, and network.
- **DAG not visible:** verify the GitDagBundle repository URL, `main` branch, and DAG directory.
- **Main push does not trigger a run:** verify GitHub Actions secrets and Airflow API access.

## Assignment checklist

- [ ] Upload CSV to `dataops-bronze/raw/dirty_store_transactions.csv`
- [ ] Create GitHub repository and `dev` branch
- [ ] Configure GitDagBundle to read `main`
- [ ] Configure Airflow SSH connection `spark_client_ssh`
- [ ] Bootstrap repository clone and dependencies in `spark_client`
- [ ] Configure RustFS and PostgreSQL environment variables
- [ ] Verify cleaning and PostgreSQL full load
- [ ] Open and approve PR from `dev` to `main`
- [ ] Verify GitHub Actions triggers the Airflow DAG after merge
