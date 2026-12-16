"""Paths and constants shared by every pipeline stage."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = Path(os.environ.get("OLIST_RAW_DIR", ROOT / "data" / "raw"))
LAKE_DIR = Path(os.environ.get("OLIST_LAKE_DIR", ROOT / "data" / "lake"))
WAREHOUSE_DIR = LAKE_DIR / "warehouse"
SQL_DIR = ROOT / "sql"
RESULTS_DIR = ROOT / "results"
CHARTS_DIR = ROOT / "docs" / "charts"

# Olist's data thins out badly before Jan 2017 and after Aug 2018 (a handful of
# orders per month), so trend metrics are restricted to this window.
ANALYSIS_START = "2017-01-01"
ANALYSIS_END = "2018-09-01"  # exclusive

DATABASES = ("bronze", "silver", "gold")

# file stem -> bronze table name
RAW_TABLES = {
    "olist_orders_dataset": "orders",
    "olist_order_items_dataset": "order_items",
    "olist_order_payments_dataset": "order_payments",
    "olist_order_reviews_dataset": "order_reviews",
    "olist_customers_dataset": "customers",
    "olist_sellers_dataset": "sellers",
    "olist_products_dataset": "products",
    "olist_geolocation_dataset": "geolocation",
    "product_category_name_translation": "category_translation",
}
