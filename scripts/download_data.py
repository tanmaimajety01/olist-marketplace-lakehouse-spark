"""Download the Olist dataset from Kaggle into data/raw/.

Requires a Kaggle API token (https://www.kaggle.com/docs/api):
    pip install kaggle
    # put kaggle.json in ~/.kaggle/ (chmod 600)
    python scripts/download_data.py

Or download the zip manually from
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and unzip it into data/raw/.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
EXPECTED = [
    "olist_customers_dataset.csv", "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv", "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv", "olist_orders_dataset.csv",
    "olist_products_dataset.csv", "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    missing = [f for f in EXPECTED if not (RAW / f).exists()]
    if not missing:
        print(f"All {len(EXPECTED)} files already in {RAW}")
        return 0
    if not shutil.which("kaggle"):
        print(__doc__)
        return 1
    subprocess.run(
        ["kaggle", "datasets", "download", "-d", "olistbr/brazilian-ecommerce", "-p", str(RAW)],
        check=True,
    )
    for z in RAW.glob("*.zip"):
        with zipfile.ZipFile(z) as zf:
            zf.extractall(RAW)
        z.unlink()
    still_missing = [f for f in EXPECTED if not (RAW / f).exists()]
    if still_missing:
        print("Missing after download:", still_missing)
        return 1
    print(f"Downloaded {len(EXPECTED)} files to {RAW}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
