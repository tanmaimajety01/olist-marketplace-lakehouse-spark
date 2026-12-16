"""Bronze layer: raw CSV -> Parquet tables with explicit schemas and lineage columns.

Nothing is cleaned here. Bronze is a faithful, typed-as-string-where-risky copy of the
source so any silver rule can be re-run and audited against it.
"""
from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

from .config import RAW_DIR, RAW_TABLES


def _s(*cols: tuple[str, type]) -> StructType:
    return StructType([StructField(name, t(), True) for name, t in cols])


S, I, D = StringType, IntegerType, DoubleType

SCHEMAS: dict[str, StructType] = {
    "orders": _s(
        ("order_id", S), ("customer_id", S), ("order_status", S),
        ("order_purchase_timestamp", S), ("order_approved_at", S),
        ("order_delivered_carrier_date", S), ("order_delivered_customer_date", S),
        ("order_estimated_delivery_date", S),
    ),
    "order_items": _s(
        ("order_id", S), ("order_item_id", I), ("product_id", S), ("seller_id", S),
        ("shipping_limit_date", S), ("price", D), ("freight_value", D),
    ),
    "order_payments": _s(
        ("order_id", S), ("payment_sequential", I), ("payment_type", S),
        ("payment_installments", I), ("payment_value", D),
    ),
    "order_reviews": _s(
        ("review_id", S), ("order_id", S), ("review_score", I),
        ("review_comment_title", S), ("review_comment_message", S),
        ("review_creation_date", S), ("review_answer_timestamp", S),
    ),
    "customers": _s(
        ("customer_id", S), ("customer_unique_id", S), ("customer_zip_code_prefix", S),
        ("customer_city", S), ("customer_state", S),
    ),
    "sellers": _s(
        ("seller_id", S), ("seller_zip_code_prefix", S), ("seller_city", S),
        ("seller_state", S),
    ),
    "products": _s(
        ("product_id", S), ("product_category_name", S), ("product_name_lenght", I),
        ("product_description_lenght", I), ("product_photos_qty", I),
        ("product_weight_g", D), ("product_length_cm", D), ("product_height_cm", D),
        ("product_width_cm", D),
    ),
    "geolocation": _s(
        ("geolocation_zip_code_prefix", S), ("geolocation_lat", D), ("geolocation_lng", D),
        ("geolocation_city", S), ("geolocation_state", S),
    ),
    "category_translation": _s(
        ("product_category_name", S), ("product_category_name_english", S),
    ),
}


def read_raw(spark: SparkSession, stem: str, table: str) -> DataFrame:
    # Review comments contain embedded newlines and quotes, so multiLine + escape
    # are required or ~800 reviews get split into broken rows.
    return (
        spark.read.option("header", True)
        .option("multiLine", True)
        .option("escape", '"')
        .option("mode", "FAILFAST")
        .schema(SCHEMAS[table])
        .csv(str(RAW_DIR / f"{stem}.csv"))
        .withColumn("_source_file", F.lit(f"{stem}.csv"))
        .withColumn("_ingested_at", F.current_timestamp())
    )


def build(spark: SparkSession) -> dict[str, int]:
    spark.sql("CREATE DATABASE IF NOT EXISTS bronze")
    counts = {}
    for stem, table in RAW_TABLES.items():
        df = read_raw(spark, stem, table)
        df.write.mode("overwrite").format("parquet").saveAsTable(f"bronze.{table}")
        counts[table] = spark.table(f"bronze.{table}").count()
    return counts
