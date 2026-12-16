-- Gold: delivery speed, promise padding, freight burden and satisfaction by customer state.

DROP TABLE IF EXISTS gold.state_logistics;
CREATE TABLE gold.state_logistics USING parquet AS
WITH o AS (
    SELECT order_id, customer_state, delivery_days, promised_days, days_vs_estimate,
           is_late, review_score
    FROM silver.orders
    WHERE order_status = 'delivered' AND delivered_ts IS NOT NULL
      AND purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
),
f AS (
    SELECT order_id,
           SUM(freight_value) / NULLIF(SUM(price), 0) AS freight_ratio,
           MAX(CAST(is_same_state AS INT))            AS any_same_state
    FROM silver.fact_order_items
    GROUP BY order_id
)
SELECT
    o.customer_state,
    COUNT(*)                                                AS orders,
    ROUND(AVG(o.delivery_days), 2)                          AS avg_delivery_days,
    ROUND(PERCENTILE_APPROX(o.delivery_days, 0.5, 10000), 2) AS median_delivery_days,
    ROUND(AVG(o.promised_days), 2)                          AS avg_promised_days,
    ROUND(AVG(-o.days_vs_estimate), 2)                      AS avg_days_early,
    ROUND(AVG(CAST(o.is_late AS INT)), 4)                   AS late_rate,
    ROUND(AVG(f.freight_ratio), 4)                          AS avg_freight_to_price,
    ROUND(AVG(f.any_same_state), 4)                         AS same_state_seller_share,
    ROUND(AVG(o.review_score), 3)                           AS avg_review
FROM o
JOIN f USING (order_id)
GROUP BY o.customer_state
ORDER BY orders DESC;
