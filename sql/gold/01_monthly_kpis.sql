-- Gold: monthly business KPIs. GMV excludes canceled/unavailable orders.

DROP TABLE IF EXISTS gold.monthly_kpis;
CREATE TABLE gold.monthly_kpis USING parquet AS
WITH items AS (
    SELECT purchase_month, order_id, customer_unique_id, item_gmv
    FROM silver.fact_order_items
    WHERE order_status NOT IN ('canceled', 'unavailable')
      AND purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
),
orders AS (
    SELECT purchase_month, is_late, review_score, delivery_days
    FROM silver.orders
    WHERE purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
      AND order_status = 'delivered'
)
SELECT
    i.purchase_month,
    i.orders,
    i.customers,
    ROUND(i.gmv, 2)                    AS gmv,
    ROUND(i.gmv / i.orders, 2)         AS aov,
    ROUND(o.late_rate, 4)              AS late_rate,
    ROUND(o.avg_review, 3)             AS avg_review,
    ROUND(o.avg_delivery_days, 2)      AS avg_delivery_days
FROM (
    SELECT purchase_month,
           COUNT(DISTINCT order_id)           AS orders,
           COUNT(DISTINCT customer_unique_id) AS customers,
           SUM(item_gmv)                      AS gmv
    FROM items GROUP BY purchase_month
) i
LEFT JOIN (
    SELECT purchase_month,
           AVG(CAST(is_late AS INT)) AS late_rate,
           AVG(review_score)         AS avg_review,
           AVG(delivery_days)        AS avg_delivery_days
    FROM orders GROUP BY purchase_month
) o USING (purchase_month)
ORDER BY purchase_month;
