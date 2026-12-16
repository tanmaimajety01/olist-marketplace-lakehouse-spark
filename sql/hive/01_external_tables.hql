-- HiveQL: expose the silver layer to a Hadoop/Hive cluster as EXTERNAL tables.
-- Copy data/lake/warehouse/silver.db/* to HDFS first, e.g.
--   hdfs dfs -mkdir -p /lake/olist/silver
--   hdfs dfs -put data/lake/warehouse/silver.db/* /lake/olist/silver/
-- EXTERNAL means DROP TABLE removes only metadata, never the Parquet files.

CREATE DATABASE IF NOT EXISTS olist_silver LOCATION '/lake/olist/silver';
USE olist_silver;

CREATE EXTERNAL TABLE IF NOT EXISTS orders (
    order_id             STRING,
    customer_id          STRING,
    customer_unique_id   STRING,
    customer_state       STRING,
    order_status         STRING,
    purchase_ts          TIMESTAMP,
    approved_ts          TIMESTAMP,
    carrier_ts           TIMESTAMP,
    delivered_ts         TIMESTAMP,
    estimated_date       DATE,
    purchase_month       STRING,
    delivery_days        DOUBLE,
    promised_days        INT,
    days_vs_estimate     INT,
    is_late              BOOLEAN,
    payment_total        DOUBLE,
    max_installments     INT,
    primary_payment_type STRING,
    review_score         INT,
    has_comment          BOOLEAN
)
STORED AS PARQUET
LOCATION '/lake/olist/silver/orders';

-- Partitioned exactly like the Spark table: one HDFS folder per purchase month.
CREATE EXTERNAL TABLE IF NOT EXISTS fact_order_items (
    order_id           STRING,
    order_item_id      INT,
    product_id         STRING,
    seller_id          STRING,
    customer_unique_id STRING,
    customer_state     STRING,
    seller_state       STRING,
    category           STRING,
    order_status       STRING,
    purchase_ts        TIMESTAMP,
    price              DOUBLE,
    freight_value      DOUBLE,
    item_gmv           DOUBLE,
    is_same_state      BOOLEAN
)
PARTITIONED BY (purchase_month STRING)
STORED AS PARQUET
LOCATION '/lake/olist/silver/fact_order_items';

-- Register the purchase_month=YYYY-MM folders that already exist on HDFS.
MSCK REPAIR TABLE fact_order_items;
