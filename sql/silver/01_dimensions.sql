-- Silver dimensions: typed, trimmed, deduplicated.

CREATE OR REPLACE TEMP VIEW v_customers AS
SELECT
    customer_id,
    customer_unique_id,
    LPAD(customer_zip_code_prefix, 5, '0')   AS customer_zip_prefix,
    INITCAP(TRIM(customer_city))             AS customer_city,
    UPPER(TRIM(customer_state))              AS customer_state
FROM bronze.customers;

DROP TABLE IF EXISTS silver.customers;
CREATE TABLE silver.customers USING parquet AS SELECT * FROM v_customers;

CREATE OR REPLACE TEMP VIEW v_sellers AS
SELECT
    seller_id,
    LPAD(seller_zip_code_prefix, 5, '0')     AS seller_zip_prefix,
    INITCAP(TRIM(seller_city))               AS seller_city,
    UPPER(TRIM(seller_state))                AS seller_state
FROM bronze.sellers;

DROP TABLE IF EXISTS silver.sellers;
CREATE TABLE silver.sellers USING parquet AS SELECT * FROM v_sellers;

-- 610 products have no category and 2 categories have no English translation.
-- Keep every product, label the gaps explicitly instead of dropping revenue.
CREATE OR REPLACE TEMP VIEW v_products AS
SELECT
    p.product_id,
    COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
    p.product_photos_qty                     AS photos_qty,
    p.product_weight_g                       AS weight_g,
    p.product_length_cm * p.product_height_cm * p.product_width_cm AS volume_cm3
FROM bronze.products p
LEFT JOIN bronze.category_translation t
       ON p.product_category_name = t.product_category_name;

DROP TABLE IF EXISTS silver.products;
CREATE TABLE silver.products USING parquet AS SELECT * FROM v_products;
