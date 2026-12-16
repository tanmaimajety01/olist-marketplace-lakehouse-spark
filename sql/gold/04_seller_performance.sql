-- Gold: seller scorecard with GMV rank and cumulative GMV share (Pareto curve).

DROP TABLE IF EXISTS gold.seller_performance;
CREATE TABLE gold.seller_performance USING parquet AS
WITH items AS (
    SELECT f.seller_id, f.seller_state, f.order_id, f.item_gmv
    FROM silver.fact_order_items f
    WHERE f.order_status NOT IN ('canceled', 'unavailable')
      AND f.purchase_ts >= TIMESTAMP '${start}' AND f.purchase_ts < TIMESTAMP '${end}'
),
seller_orders AS (
    -- an order can include several sellers; each seller is judged on its orders
    SELECT DISTINCT i.seller_id, i.order_id, o.is_late, o.review_score
    FROM items i JOIN silver.orders o ON i.order_id = o.order_id
),
agg AS (
    SELECT i.seller_id,
           FIRST(i.seller_state)        AS seller_state,
           COUNT(DISTINCT i.order_id)   AS orders,
           SUM(i.item_gmv)              AS gmv
    FROM items i GROUP BY i.seller_id
),
quality AS (
    SELECT seller_id,
           AVG(review_score)           AS avg_review,
           AVG(CAST(is_late AS INT))   AS late_rate
    FROM seller_orders GROUP BY seller_id
)
SELECT
    a.seller_id,
    a.seller_state,
    a.orders,
    ROUND(a.gmv, 2)                                                       AS gmv,
    ROUND(q.avg_review, 3)                                                AS avg_review,
    ROUND(q.late_rate, 4)                                                 AS late_rate,
    ROW_NUMBER() OVER (ORDER BY a.gmv DESC)                               AS gmv_rank,
    ROUND(ROW_NUMBER() OVER (ORDER BY a.gmv DESC) / COUNT(*) OVER (), 5)  AS seller_pct_rank,
    ROUND(SUM(a.gmv) OVER (ORDER BY a.gmv DESC
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
          / SUM(a.gmv) OVER (), 5)                                        AS cumulative_gmv_share
FROM agg a
LEFT JOIN quality q USING (seller_id);
