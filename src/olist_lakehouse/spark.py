"""SparkSession factory with a local Hive metastore."""
from __future__ import annotations

from pyspark.sql import SparkSession

from .config import LAKE_DIR, WAREHOUSE_DIR


def get_spark(app_name: str = "olist-lakehouse", hive: bool = True) -> SparkSession:
    builder = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.session.timeZone", "America/Sao_Paulo")
        .config("spark.sql.warehouse.dir", str(WAREHOUSE_DIR))
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("spark.driver.memory", "3g")
    )
    if hive:
        # Embedded Derby metastore: tables survive across runs exactly like a
        # Hive warehouse, so `spark.table("gold.x")` works in a fresh session.
        builder = builder.config(
            "spark.hadoop.javax.jdo.option.ConnectionURL",
            f"jdbc:derby:;databaseName={LAKE_DIR / 'metastore_db'};create=true",
        ).enableHiveSupport()
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark
