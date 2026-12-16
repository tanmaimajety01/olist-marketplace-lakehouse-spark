-- Silver orders: one row per order with delivery metrics, payment and review attached.

-- 551 orders carry more than one review. Keep the most recently answered one,
-- which is the customer's final word on the order.
CREATE OR REPLACE TEMP VIEW v_reviews_latest AS
SELECT order_id, review_score, has_comment
FROM (
    SELECT
        order_id,
        review_score,
        review_comment_message IS NOT NULL AND LENGTH(TRIM(review_comment_message)) > 0 AS has_comment,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY TO_TIMESTAMP(review_answer_timestamp) DESC, review_id
        ) AS rn
    FROM bronze.order_reviews
)
WHERE rn = 1;

-- Orders can be split across payment methods (vouchers + card).
-- Primary method = the one that paid the largest share.
CREATE OR REPLACE TEMP VIEW v_payments AS
SELECT
    order_id,
    SUM(payment_value)                                        AS payment_total,
    MAX(payment_installments)                                 AS max_installments,
    MAX_BY(payment_type, payment_value)                       AS primary_payment_type,
    COUNT(*)                                                  AS payment_rows
FROM bronze.order_payments
GROUP BY order_id;

CREATE OR REPLACE TEMP VIEW v_orders AS
WITH typed AS (
    SELECT
        order_id,
        customer_id,
        order_status,
        TO_TIMESTAMP(order_purchase_timestamp)       AS purchase_ts,
        TO_TIMESTAMP(order_approved_at)              AS approved_ts,
        TO_TIMESTAMP(order_delivered_carrier_date)   AS carrier_ts,
        TO_TIMESTAMP(order_delivered_customer_date)  AS delivered_ts,
        TO_DATE(order_estimated_delivery_date)       AS estimated_date
    FROM bronze.orders
)
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_state,
    o.order_status,
    o.purchase_ts,
    o.approved_ts,
    o.carrier_ts,
    o.delivered_ts,
    o.estimated_date,
    DATE_FORMAT(o.purchase_ts, 'yyyy-MM')                                   AS purchase_month,
    (UNIX_TIMESTAMP(o.delivered_ts) - UNIX_TIMESTAMP(o.purchase_ts)) / 86400.0 AS delivery_days,
    DATEDIFF(o.estimated_date, TO_DATE(o.purchase_ts))                      AS promised_days,
    DATEDIFF(TO_DATE(o.delivered_ts), o.estimated_date)                     AS days_vs_estimate,
    CASE WHEN o.delivered_ts IS NULL THEN NULL
         WHEN TO_DATE(o.delivered_ts) > o.estimated_date THEN TRUE
         ELSE FALSE END                                                     AS is_late,
    p.payment_total,
    p.max_installments,
    p.primary_payment_type,
    r.review_score,
    r.has_comment
FROM typed o
LEFT JOIN silver.customers c ON o.customer_id = c.customer_id
LEFT JOIN v_payments       p ON o.order_id    = p.order_id
LEFT JOIN v_reviews_latest r ON o.order_id    = r.order_id;

DROP TABLE IF EXISTS silver.orders;
CREATE TABLE silver.orders USING parquet AS SELECT * FROM v_orders;
