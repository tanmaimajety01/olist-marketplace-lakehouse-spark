-- Gold: how review scores move with delivery performance against the promised date.

DROP TABLE IF EXISTS gold.delivery_vs_review;
CREATE TABLE gold.delivery_vs_review USING parquet AS
WITH d AS (
    SELECT
        days_vs_estimate,
        review_score,
        CASE
            WHEN days_vs_estimate <= -15 THEN '01: 15+ days early'
            WHEN days_vs_estimate <= -8  THEN '02: 8-14 days early'
            WHEN days_vs_estimate <= -1  THEN '03: 1-7 days early'
            WHEN days_vs_estimate =   0  THEN '04: on the day'
            WHEN days_vs_estimate <=  3  THEN '05: 1-3 days late'
            WHEN days_vs_estimate <=  7  THEN '06: 4-7 days late'
            WHEN days_vs_estimate <= 14  THEN '07: 8-14 days late'
            ELSE                              '08: 15+ days late'
        END AS delay_bucket
    FROM silver.orders
    WHERE order_status = 'delivered'
      AND delivered_ts IS NOT NULL
      AND review_score IS NOT NULL
      AND purchase_ts >= TIMESTAMP '${start}' AND purchase_ts < TIMESTAMP '${end}'
)
SELECT
    delay_bucket,
    COUNT(*)                                             AS orders,
    ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)           AS share_of_orders,
    ROUND(AVG(review_score), 3)                          AS avg_review,
    ROUND(AVG(CAST(review_score = 1 AS INT)), 4)         AS pct_1_star,
    ROUND(AVG(CAST(review_score <= 2 AS INT)), 4)        AS pct_1_2_star,
    ROUND(AVG(CAST(review_score = 5 AS INT)), 4)         AS pct_5_star
FROM d
GROUP BY delay_bucket
ORDER BY delay_bucket;
