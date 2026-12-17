"""Read dirty transactions from RustFS, clean with Pandas, and full-load PostgreSQL."""
import logging
import re
from io import BytesIO

import boto3
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
    "store_id", "store_location", "product_category", "product_id",
    "mrp", "cp", "discount", "sp", "date",
]
CURRENCY_COLUMNS = ["mrp", "cp", "discount", "sp"]
REQUIRED_COLUMNS = ["store_id", "product_id", "date"]


def normalize_column_name(name: str) -> str:
    name = str(name).strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", name).strip("_")


def clean_text(value):
    if pd.isna(value):
        return value
    value = str(value).strip()
    value = re.sub(r"\s+", " ", value)
    return value if value else pd.NA


def clean_store_location(value):
    """Remove punctuation noise but preserve letters and spaces."""
    value = clean_text(value)
    if pd.isna(value):
        return value
    value = re.sub(r"[^A-Za-z\s]", "", value)
    return re.sub(r"\s+", " ", value).strip().title() or pd.NA


def clean_product_id(value):
    """Keep alphanumeric identifier characters; remove stray punctuation."""
    value = clean_text(value)
    if pd.isna(value):
        return value
    return re.sub(r"[^A-Za-z0-9]", "", value).upper() or pd.NA


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Return a cleaned DataFrame without performing external I/O."""
    result = df.copy()
    result.columns = [normalize_column_name(c) for c in result.columns]

    missing_columns = sorted(set(EXPECTED_COLUMNS) - set(result.columns))
    if missing_columns:
        raise ValueError(f"Input is missing expected columns: {missing_columns}")

    for column in ["store_id", "product_category"]:
        result[column] = result[column].map(clean_text)
        result[column] = result[column].astype("string").str.upper()

    result["store_location"] = result["store_location"].map(clean_store_location)
    result["product_id"] = result["product_id"].map(clean_product_id)

    for column in CURRENCY_COLUMNS:
        result[column] = (
            result[column]
            .astype("string")
            .str.replace("$", "", regex=False)
            .str.replace(",", "", regex=False)
            .str.strip()
        )
        result[column] = pd.to_numeric(result[column], errors="coerce")

    result["date"] = pd.to_datetime(result["date"], errors="coerce").dt.date

    # Required identifiers and date cannot be reliably imputed.
    result = result.dropna(subset=REQUIRED_COLUMNS)

    # Remove exact duplicate rows after normalization.
    result = result.drop_duplicates().reset_index(drop=True)

    # Numeric missing values are imputed with median; all-null columns remain null.
    for column in CURRENCY_COLUMNS:
        if result[column].notna().any():
            result[column] = result[column].fillna(result[column].median())

    # Categorical missing values receive an explicit placeholder.
    for column in ["store_location", "product_category"]:
        result[column] = result[column].fillna("UNKNOWN")

    # Keep a stable, documented output column order.
    return result[EXPECTED_COLUMNS]


def read_from_rustfs() -> pd.DataFrame:
    from src.config import (
        RUSTFS_ENDPOINT_URL, RUSTFS_ACCESS_KEY, RUSTFS_SECRET_KEY,
        RUSTFS_BUCKET, RUSTFS_OBJECT_KEY,
    )
    s3 = boto3.client(
        "s3",
        endpoint_url=RUSTFS_ENDPOINT_URL,
        aws_access_key_id=RUSTFS_ACCESS_KEY,
        aws_secret_access_key=RUSTFS_SECRET_KEY,
    )
    logger.info("Reading s3://%s/%s", RUSTFS_BUCKET, RUSTFS_OBJECT_KEY)
    response = s3.get_object(Bucket=RUSTFS_BUCKET, Key=RUSTFS_OBJECT_KEY)
    return pd.read_csv(BytesIO(response["Body"].read()))


def write_to_postgres(df: pd.DataFrame) -> None:
    from src.config import (
        POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB,
        POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_SCHEMA, POSTGRES_TABLE,
    )
    url = URL.create(
        "postgresql+psycopg2",
        username=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        host=POSTGRES_HOST,
        port=int(POSTGRES_PORT),
        database=POSTGRES_DB,
    )
    engine = create_engine(url)
    logger.info(
        "Full-loading %s rows into %s.%s",
        len(df), POSTGRES_SCHEMA, POSTGRES_TABLE,
    )
    with engine.begin() as connection:
        df.to_sql(
            POSTGRES_TABLE,
            con=connection,
            schema=POSTGRES_SCHEMA,
            if_exists="replace",
            index=False,
            method="multi",
            chunksize=1000,
        )
    logger.info("PostgreSQL load completed successfully.")


def main() -> None:
    raw_df = read_from_rustfs()
    logger.info("Raw row count: %s", len(raw_df))
    clean_df = clean_transactions(raw_df)
    logger.info("Clean row count: %s", len(clean_df))
    write_to_postgres(clean_df)


if __name__ == "__main__":
    main()
