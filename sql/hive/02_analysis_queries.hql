-- HiveQL versions of the headline questions, runnable on the external tables above.
USE olist_silver;

-- Q1. Review score for late vs on-time deliveries
SELECT
    is_late,
    COUNT(*)                                                   AS orders,
    ROUND(AVG(review_score), 3)                                AS avg_review,
    ROUND(AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 4) AS low_review_share
FROM orders
WHERE order_status = 'delivered'
  AND delivered_ts IS NOT NULL
  AND review_score IS NOT NULL
  AND purchase_ts >= '2017-01-01' AND purchase_ts < '2018-09-01'
GROUP BY is_late;

-- Q2. Monthly GMV for one quarter. The WHERE on the partition column means Hive
--     reads 3 partition folders instead of scanning all 24 (partition pruning).
SELECT purchase_month, ROUND(SUM(item_gmv), 2) AS gmv
FROM fact_order_items
WHERE purchase_month BETWEEN '2018-01' AND '2018-03'
  AND order_status NOT IN ('canceled', 'unavailable')
GROUP BY purchase_month
ORDER BY purchase_month;

-- Q3. Top 10 sellers by GMV with their share of the total (window function)
SELECT seller_id, seller_state, gmv,
       ROUND(gmv / SUM(gmv) OVER (), 4) AS gmv_share
FROM (
    SELECT seller_id, MAX(seller_state) AS seller_state, ROUND(SUM(item_gmv), 2) AS gmv
    FROM fact_order_items
    WHERE order_status NOT IN ('canceled', 'unavailable')
    GROUP BY seller_id
) s
ORDER BY gmv DESC
LIMIT 10;
