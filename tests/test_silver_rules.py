"""Run the real silver + gold SQL against a tiny hand-built bronze layer and check the
business rules that the README findings depend on."""
import pytest

from olist_lakehouse.sql_runner import run_layer

ORDERS = [
    # on time: delivered the day before the estimate
    ("o1", "c1", "delivered", "2017-03-01 10:00:00", "2017-03-01 11:00:00",
     "2017-03-02 09:00:00", "2017-03-10 15:00:00", "2017-03-11 00:00:00"),
    # late: delivered 3 days after the estimate
    ("o2", "c2", "delivered", "2017-03-05 10:00:00", "2017-03-05 12:00:00",
     "2017-03-06 09:00:00", "2017-03-21 18:00:00", "2017-03-18 00:00:00"),
    # delivered on the estimated date itself -> NOT late
    ("o3", "c3", "delivered", "2017-04-01 08:00:00", "2017-04-01 09:00:00",
     "2017-04-02 09:00:00", "2017-04-15 23:59:00", "2017-04-15 00:00:00"),
    # canceled, never delivered
    ("o4", "c1", "canceled", "2017-04-02 08:00:00", None, None, None, "2017-04-20 00:00:00"),
]
ITEMS = [
    ("o1", 1, "p1", "s1", "2017-03-03 00:00:00", 100.0, 10.0),
    ("o1", 2, "p2", "s2", "2017-03-03 00:00:00", 50.0, 5.0),
    ("o2", 1, "p1", "s1", "2017-03-07 00:00:00", 100.0, 20.0),
    ("o3", 1, "p3", "s2", "2017-04-03 00:00:00", 30.0, 3.0),
    ("o4", 1, "p1", "s1", "2017-04-03 00:00:00", 100.0, 10.0),
]
REVIEWS = [
    ("r1", "o1", 5, None, "great", "2017-03-11", "2017-03-12 10:00:00"),
    # o2 has two reviews: the later answer (score 1) must win
    ("r2", "o2", 3, None, None, "2017-03-22", "2017-03-22 10:00:00"),
    ("r3", "o2", 1, None, "very late", "2017-03-25", "2017-03-26 10:00:00"),
    ("r4", "o3", 4, None, "   ", "2017-04-16", "2017-04-17 10:00:00"),
]
PAYMENTS = [
    ("o1", 1, "voucher", 1, 40.0),
    ("o1", 2, "credit_card", 6, 125.0),
    ("o2", 1, "boleto", 1, 120.0),
    ("o3", 1, "credit_card", 2, 33.0),
    ("o4", 1, "credit_card", 1, 110.0),
]
CUSTOMERS = [("c1", "u1", "1001", "sao paulo", "SP"), ("c2", "u2", "6000", "fortaleza", "CE"),
             ("c3", "u1", "1001", "sao paulo", "sp")]
SELLERS = [("s1", "1310", "campinas", "SP"), ("s2", "80000", "curitiba", "PR")]
PRODUCTS = [("p1", "beleza_saude", 40, 300, 2, 500.0, 10.0, 10.0, 10.0),
            ("p2", None, None, None, None, 200.0, 5.0, 5.0, 5.0),
            ("p3", "categoria_sem_traducao", 40, 300, 1, 100.0, 5.0, 5.0, 5.0)]
TRANSLATION = [("beleza_saude", "health_beauty")]


@pytest.fixture(scope="module")
def lake(spark):
    from olist_lakehouse.bronze import SCHEMAS

    spark.sql("CREATE DATABASE IF NOT EXISTS bronze")
    data = {"orders": ORDERS, "order_items": ITEMS, "order_reviews": REVIEWS,
            "order_payments": PAYMENTS, "customers": CUSTOMERS, "sellers": SELLERS,
            "products": PRODUCTS, "category_translation": TRANSLATION}
    for table, rows in data.items():
        spark.createDataFrame(rows, SCHEMAS[table]).write.mode("overwrite") \
            .format("parquet").saveAsTable(f"bronze.{table}")
    run_layer(spark, "silver")
    run_layer(spark, "gold")
    return spark


def _orders(spark):
    return {r.order_id: r for r in spark.table("silver.orders").collect()}


def test_late_flag_uses_calendar_date_vs_estimate(lake):
    o = _orders(lake)
    assert o["o1"].is_late is False
    assert o["o2"].is_late is True and o["o2"].days_vs_estimate == 3
    assert o["o3"].is_late is False  # same calendar day as the estimate
    assert o["o4"].is_late is None   # never delivered


def test_latest_review_wins_and_blank_comment_is_not_a_comment(lake):
    o = _orders(lake)
    assert o["o2"].review_score == 1
    assert o["o1"].has_comment is True
    assert o["o3"].has_comment is False


def test_payments_aggregate_to_primary_method(lake):
    o = _orders(lake)["o1"]
    assert o.payment_total == pytest.approx(165.0)
    assert o.primary_payment_type == "credit_card"
    assert o.max_installments == 6


def test_unknown_and_untranslated_categories_are_kept(lake):
    cats = {r.product_id: r.category for r in lake.table("silver.products").collect()}
    assert cats == {"p1": "health_beauty", "p2": "unknown", "p3": "categoria_sem_traducao"}


def test_fact_keeps_every_item_and_is_partitioned(lake):
    assert lake.table("silver.fact_order_items").count() == len(ITEMS)
    parts = {r[0] for r in lake.sql("SHOW PARTITIONS silver.fact_order_items").collect()}
    assert parts == {"purchase_month=2017-03", "purchase_month=2017-04"}


def test_customer_unique_id_merges_repeat_buyers(lake):
    freq = {r.orders_bucket: r.customers for r in lake.table("gold.customer_frequency").collect()}
    # u1 placed o1 and o3 (o4 is canceled and excluded); u2 placed o2
    assert freq == {"1": 1, "2": 1}


def test_gmv_excludes_canceled_orders(lake):
    gmv = lake.sql("SELECT SUM(gmv) FROM gold.monthly_kpis").collect()[0][0]
    assert float(gmv) == pytest.approx(110 + 55 + 120 + 33)
