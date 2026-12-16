-- Gold: purchase frequency per real customer (customer_unique_id, not customer_id,
-- which Olist re-issues on every order).

DROP TABLE IF EXISTS gold.customer_frequency;
CREATE TABLE gold.customer_frequency USING parquet AS
WITH per_customer AS (
    SELECT customer_unique_id,
           COUNT(DISTINCT order_id)                         AS orders,
           MIN(purchase_ts)                                 AS first_purchase,
           MAX(purchase_ts)                                 AS last_purchase
    FROM silver.orders
    WHERE order_status NOT IN ('canceled', 'unavailable')
      AND purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
    GROUP BY customer_unique_id
)
SELECT
    CASE WHEN orders >= 4 THEN '4+' ELSE CAST(orders AS STRING) END  AS orders_bucket,
    COUNT(*)                                                        AS customers,
    ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 5)                       AS share_of_customers,
    ROUND(AVG(DATEDIFF(last_purchase, first_purchase)), 1)           AS avg_days_first_to_last
FROM per_customer
GROUP BY 1
ORDER BY 1;
