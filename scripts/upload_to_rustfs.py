"""Download the assignment CSV and upload it to the RustFS bronze bucket."""
import os
from pathlib import Path
from urllib.request import urlopen

import boto3
from dotenv import load_dotenv

load_dotenv()

URL = os.getenv(
    "SOURCE_CSV_URL",
    "https://raw.githubusercontent.com/erkansirin78/datasets/refs/heads/master/dirty_store_transactions.csv",
)
ENDPOINT = os.environ["RUSTFS_ENDPOINT_URL"]
ACCESS_KEY = os.environ["RUSTFS_ACCESS_KEY"]
SECRET_KEY = os.environ["RUSTFS_SECRET_KEY"]
BUCKET = os.getenv("RUSTFS_BUCKET", "dataops-bronze")
OBJECT_KEY = os.getenv("RUSTFS_OBJECT_KEY", "raw/dirty_store_transactions.csv")

def main():
    local_path = Path("/tmp/dirty_store_transactions.csv")
    print(f"Downloading dataset: {URL}")
    with urlopen(URL, timeout=60) as response:
        local_path.write_bytes(response.read())

    client = boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        aws_access_key_id=ACCESS_KEY,
        aws_secret_access_key=SECRET_KEY,
    )

    buckets = [item["Name"] for item in client.list_buckets().get("Buckets", [])]
    if BUCKET not in buckets:
        client.create_bucket(Bucket=BUCKET)

    client.upload_file(str(local_path), BUCKET, OBJECT_KEY)
    print(f"Uploaded to s3://{BUCKET}/{OBJECT_KEY}")

if __name__ == "__main__":
    main()
