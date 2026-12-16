"""End-to-end pipeline: bronze -> silver -> data quality -> gold -> exported results.

    python -m olist_lakehouse.pipeline            # full build
    python -m olist_lakehouse.pipeline --stage gold
"""
from __future__ import annotations

import argparse
import json
import platform
import time

import pandas as pd

from . import bronze, quality
from .config import ANALYSIS_END, ANALYSIS_START, RESULTS_DIR
from .spark import get_spark
from .sql_runner import run_layer

GOLD_TABLES = [
    "monthly_kpis",
    "delivery_vs_review",
    "state_logistics",
    "seller_performance",
    "category_performance",
    "customer_frequency",
]


def export_gold(spark) -> dict[str, pd.DataFrame]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frames = {}
    for t in GOLD_TABLES:
        df = spark.table(f"gold.{t}").toPandas()
        frames[t] = df
        if t == "seller_performance":
            # 3k rows: commit the top 25 scorecard plus a 101-point Pareto curve
            df = df.sort_values("gmv_rank")
            df.head(25).to_csv(RESULTS_DIR / "seller_top25.csv", index=False)
            pct = [i / 100 for i in range(101)]
            idx = [max(0, min(len(df) - 1, round(p * len(df)) - 1)) for p in pct]
            pd.DataFrame({
                "seller_pct": pct,
                "cumulative_gmv_share": [0.0] + df["cumulative_gmv_share"].iloc[idx[1:]].tolist(),
            }).to_csv(RESULTS_DIR / "seller_pareto_curve.csv", index=False)
        else:
            df.to_csv(RESULTS_DIR / f"{t}.csv", index=False)
    return frames


def headline_metrics(spark, g: dict[str, pd.DataFrame]) -> dict:
    o = spark.sql(f"""
        SELECT
          AVG(CASE WHEN NOT is_late THEN review_score END)                    AS on_time_review,
          AVG(CASE WHEN is_late THEN review_score END)                        AS late_review,
          AVG(CASE WHEN NOT is_late THEN CAST(review_score <= 2 AS INT) END)  AS on_time_low_share,
          AVG(CASE WHEN is_late THEN CAST(review_score <= 2 AS INT) END)      AS late_low_share,
          AVG(CAST(is_late AS INT))                                           AS late_rate,
          AVG(delivery_days)                                                  AS avg_delivery_days,
          AVG(promised_days)                                                  AS avg_promised_days,
          AVG(-days_vs_estimate)                                              AS avg_days_early,
          COUNT(*)                                                            AS delivered_orders
        FROM silver.orders
        WHERE order_status = 'delivered' AND delivered_ts IS NOT NULL AND review_score IS NOT NULL
          AND purchase_ts >= TIMESTAMP '{ANALYSIS_START}' AND purchase_ts < TIMESTAMP '{ANALYSIS_END}'
    """).toPandas().iloc[0]

    sellers = g["seller_performance"].sort_values("gmv_rank")
    n = len(sellers)
    top10 = sellers.head(max(1, round(n * 0.10)))
    sellers_for_half = int((sellers["cumulative_gmv_share"] < 0.5).sum() + 1)

    freq = g["customer_frequency"]
    repeat_share = float(freq.loc[freq.orders_bucket != "1", "share_of_customers"].sum())

    kpi = g["monthly_kpis"]
    h17 = kpi[kpi.purchase_month.between("2017-01", "2017-08")].gmv.sum()
    h18 = kpi[kpi.purchase_month.between("2018-01", "2018-08")].gmv.sum()

    states = g["state_logistics"]
    big = states[states.orders >= 500]
    slow = big.sort_values("avg_delivery_days", ascending=False).head(3)
    fast = big.sort_values("avg_delivery_days").head(3)

    return {
        "analysis_window": [ANALYSIS_START, ANALYSIS_END],
        "delivered_reviewed_orders": int(o.delivered_orders),
        "total_gmv_brl": round(float(kpi.gmv.sum()), 2),
        "gmv_growth_jan_aug_2018_vs_2017": round(h18 / h17 - 1, 4),
        "late_rate": round(float(o.late_rate), 4),
        "avg_review_on_time": round(float(o.on_time_review), 3),
        "avg_review_late": round(float(o.late_review), 3),
        "low_review_share_on_time": round(float(o.on_time_low_share), 4),
        "low_review_share_late": round(float(o.late_low_share), 4),
        "avg_delivery_days": round(float(o.avg_delivery_days), 2),
        "avg_promised_days": round(float(o.avg_promised_days), 2),
        "avg_days_delivered_before_estimate": round(float(o.avg_days_early), 2),
        "sellers_active": n,
        "top_10pct_sellers_gmv_share": round(float(top10.gmv.sum() / sellers.gmv.sum()), 4),
        "sellers_needed_for_50pct_gmv": sellers_for_half,
        "repeat_customer_share": round(repeat_share, 4),
        "slowest_states": slow[["customer_state", "avg_delivery_days", "late_rate", "avg_review"]].to_dict("records"),
        "fastest_states": fast[["customer_state", "avg_delivery_days", "late_rate", "avg_review"]].to_dict("records"),
    }


def partition_pruning_demo(spark) -> dict:
    """Show that a one-month filter reads one Hive partition, not the whole table."""
    total = spark.sql("SHOW PARTITIONS silver.fact_order_items").count()
    plan = spark.sql(
        "SELECT SUM(item_gmv) FROM silver.fact_order_items WHERE purchase_month = '2018-03'"
    )._jdf.queryExecution().executedPlan().toString()
    return {
        "partitions_in_table": total,
        "partition_filter_pushed": "PartitionFilters: [isnotnull(purchase_month" in plan,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["all", "bronze", "silver", "gold"], default="all")
    args = ap.parse_args()

    spark = get_spark()
    timings: dict[str, object] = {}
    t0 = time.perf_counter()

    if args.stage in ("all", "bronze"):
        t = time.perf_counter()
        timings["bronze_row_counts"] = bronze.build(spark)
        timings["bronze_s"] = round(time.perf_counter() - t, 2)
    if args.stage in ("all", "silver"):
        timings["silver_s"] = run_layer(spark, "silver")
        checks = quality.run(spark)
        (RESULTS_DIR / "data_quality.json").write_text(
            json.dumps(quality.to_records(checks), indent=2)
        )
    if args.stage in ("all", "gold"):
        timings["gold_s"] = run_layer(spark, "gold")
        frames = export_gold(spark)
        metrics = headline_metrics(spark, frames)
        metrics["hive_partitioning"] = partition_pruning_demo(spark)
        (RESULTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))

    timings["total_s"] = round(time.perf_counter() - t0, 2)
    timings["machine"] = f"{platform.system()} {platform.machine()}, Spark {spark.version}, local[*]"
    (RESULTS_DIR / "run_stats.json").write_text(json.dumps(timings, indent=2, default=float))
    print(json.dumps(timings, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()
