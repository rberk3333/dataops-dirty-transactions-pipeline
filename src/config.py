"""Environment-based configuration for the DataOps pipeline."""
import os
from dotenv import load_dotenv

load_dotenv()

def get_required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Required environment variable is not set: {name}")
    return value

RUSTFS_ENDPOINT_URL = get_required("RUSTFS_ENDPOINT_URL")
RUSTFS_ACCESS_KEY = get_required("RUSTFS_ACCESS_KEY")
RUSTFS_SECRET_KEY = get_required("RUSTFS_SECRET_KEY")
RUSTFS_BUCKET = os.getenv("RUSTFS_BUCKET", "dataops-bronze")
RUSTFS_OBJECT_KEY = os.getenv(
    "RUSTFS_OBJECT_KEY", "raw/dirty_store_transactions.csv"
)

POSTGRES_HOST = get_required("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "traindb")
POSTGRES_USER = get_required("POSTGRES_USER")
POSTGRES_PASSWORD = get_required("POSTGRES_PASSWORD")
POSTGRES_SCHEMA = os.getenv("POSTGRES_SCHEMA", "public")
POSTGRES_TABLE = os.getenv("POSTGRES_TABLE", "clean_data_transactions")
