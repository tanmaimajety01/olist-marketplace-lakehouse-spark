"""Data-quality checks on silver. Hard checks fail the pipeline; soft checks are reported."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from pyspark.sql import SparkSession


@dataclass
class Check:
    name: str
    severity: str  # "hard" | "soft"
    failing_rows: int
    description: str

    @property
    def passed(self) -> bool:
        return self.failing_rows == 0


def _count(spark: SparkSession, sql: str) -> int:
    return int(spark.sql(sql).collect()[0][0])


CHECKS = [
    ("orders_pk_unique", "hard",
     "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM silver.orders",
     "order_id is unique in silver.orders"),
    ("fact_grain_unique", "hard",
     "SELECT COUNT(*) FROM (SELECT order_id, order_item_id FROM silver.fact_order_items "
     "GROUP BY 1, 2 HAVING COUNT(*) > 1)",
     "(order_id, order_item_id) is unique in the fact table"),
    ("orders_have_customer", "hard",
     "SELECT COUNT(*) FROM silver.orders WHERE customer_unique_id IS NULL",
     "every order joins to a customer"),
    ("items_have_seller", "hard",
     "SELECT COUNT(*) FROM silver.fact_order_items WHERE seller_state IS NULL",
     "every order item joins to a seller"),
    ("purchase_ts_parsed", "hard",
     "SELECT COUNT(*) FROM silver.orders WHERE purchase_ts IS NULL",
     "purchase timestamp parsed for every order"),
    ("non_negative_amounts", "hard",
     "SELECT COUNT(*) FROM silver.fact_order_items WHERE price < 0 OR freight_value < 0",
     "no negative price or freight"),
    ("review_score_range", "hard",
     "SELECT COUNT(*) FROM silver.orders WHERE review_score NOT BETWEEN 1 AND 5",
     "review scores are 1-5"),
    ("fact_rows_preserved", "hard",
     "SELECT (SELECT COUNT(*) FROM bronze.order_items) - (SELECT COUNT(*) FROM silver.fact_order_items)",
     "no order items lost between bronze and silver"),
    ("delivered_without_date", "soft",
     "SELECT COUNT(*) FROM silver.orders WHERE order_status = 'delivered' AND delivered_ts IS NULL",
     "orders marked delivered but missing a delivery timestamp (excluded from delivery metrics)"),
    ("delivered_before_purchase", "soft",
     "SELECT COUNT(*) FROM silver.orders WHERE delivered_ts < purchase_ts",
     "delivery timestamp earlier than purchase"),
    ("orders_without_payment", "soft",
     "SELECT COUNT(*) FROM silver.orders WHERE payment_total IS NULL",
     "orders with no payment record"),
    ("orders_without_review", "soft",
     "SELECT COUNT(*) FROM silver.orders WHERE review_score IS NULL",
     "orders with no review"),
    ("payment_vs_items_mismatch", "soft",
     "SELECT COUNT(*) FROM silver.orders o JOIN (SELECT order_id, SUM(item_gmv) g "
     "FROM silver.fact_order_items GROUP BY order_id) f USING (order_id) "
     "WHERE ABS(o.payment_total - f.g) > 1.0",
     "orders where payments differ from items + freight by more than R$1"),
    ("products_unknown_category", "soft",
     "SELECT COUNT(*) FROM silver.products WHERE category = 'unknown'",
     "products with no category in the source"),
]


def run(spark: SparkSession) -> list[Check]:
    results = [Check(n, sev, _count(spark, sql), desc) for n, sev, sql, desc in CHECKS]
    failed_hard = [c.name for c in results if c.severity == "hard" and not c.passed]
    if failed_hard:
        raise AssertionError(f"Hard data-quality checks failed: {failed_hard}")
    return results


def to_records(checks: list[Check]) -> list[dict]:
    return [{**asdict(c), "passed": c.passed} for c in checks]
