-- Gold: category scorecard, including Jan-Aug 2018 vs Jan-Aug 2017 growth.

DROP TABLE IF EXISTS gold.category_performance;
CREATE TABLE gold.category_performance USING parquet AS
WITH items AS (
    SELECT category, order_id, price, freight_value, item_gmv, purchase_ts
    FROM silver.fact_order_items
    WHERE order_status NOT IN ('canceled', 'unavailable')
      AND purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
),
cat_orders AS (
    SELECT DISTINCT i.category, i.order_id, o.review_score, o.is_late
    FROM items i JOIN silver.orders o ON i.order_id = o.order_id
)
SELECT
    i.category,
    COUNT(DISTINCT i.order_id)                                             AS orders,
    ROUND(SUM(i.item_gmv), 2)                                              AS gmv,
    ROUND(AVG(i.price), 2)                                                 AS avg_item_price,
    ROUND(SUM(i.freight_value) / SUM(i.price), 4)                          AS freight_to_price,
    ROUND(SUM(CASE WHEN i.purchase_ts >= TIMESTAMP '2018-01-01'
                    AND i.purchase_ts <  TIMESTAMP '2018-09-01' THEN i.item_gmv END), 2) AS gmv_2018_jan_aug,
    ROUND(SUM(CASE WHEN i.purchase_ts >= TIMESTAMP '2017-01-01'
                    AND i.purchase_ts <  TIMESTAMP '2017-09-01' THEN i.item_gmv END), 2) AS gmv_2017_jan_aug,
    MAX(q.avg_review)                                                      AS avg_review,
    MAX(q.late_rate)                                                       AS late_rate
FROM items i
LEFT JOIN (
    SELECT category,
           ROUND(AVG(review_score), 3)          AS avg_review,
           ROUND(AVG(CAST(is_late AS INT)), 4)  AS late_rate
    FROM cat_orders GROUP BY category
) q ON i.category = q.category
GROUP BY i.category
ORDER BY gmv DESC;
