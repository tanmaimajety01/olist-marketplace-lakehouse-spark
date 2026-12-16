-- Silver fact table at order-item grain, Hive-partitioned by purchase month.
-- Partition pruning means a monthly report reads 1 of ~25 folders, not the whole table.

CREATE OR REPLACE TEMP VIEW v_fact_order_items AS
SELECT
    i.order_id,
    i.order_item_id,
    i.product_id,
    i.seller_id,
    o.customer_unique_id,
    o.customer_state,
    s.seller_state,
    p.category,
    o.order_status,
    o.purchase_ts,
    i.price,
    i.freight_value,
    i.price + i.freight_value                         AS item_gmv,
    o.customer_state = s.seller_state                 AS is_same_state,
    o.purchase_month
FROM bronze.order_items i
JOIN silver.orders       o ON i.order_id   = o.order_id
LEFT JOIN silver.sellers s ON i.seller_id  = s.seller_id
LEFT JOIN silver.products p ON i.product_id = p.product_id;

DROP TABLE IF EXISTS silver.fact_order_items;
CREATE TABLE silver.fact_order_items
USING parquet
PARTITIONED BY (purchase_month)
AS SELECT * FROM v_fact_order_items;
