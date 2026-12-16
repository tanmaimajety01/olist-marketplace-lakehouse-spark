# Olist E-commerce Lakehouse (PySpark + Hive)

[![CI](https://github.com/tanmaimajety01/olist-marketplace-lakehouse-spark/actions/workflows/ci.yml/badge.svg)](https://github.com/tanmaimajety01/olist-marketplace-lakehouse-spark/actions/workflows/ci.yml)

I built this to practise what I was learning in my Big Data minor (Spark, Hive, partitioning)
on a real, messy, multi-table dataset instead of a single clean CSV.

The data is the public Olist dataset from Kaggle: about 99k orders from a Brazilian
marketplace (2016–2018), spread across 9 tables (orders, items, payments, reviews,
customers, sellers, products, geolocation, category names). I load it into a small
bronze/silver/gold lakehouse with PySpark and Spark SQL. Then I use the gold tables to
answer one question: what is hurting customer reviews, and where should the ops team look first?

Short version of what I found: late deliveries. Late orders average 2.27 stars against
4.29 for on-time orders. Most of the lateness is in the North and Northeast of Brazil,
where almost no sellers are located.

## How the pipeline works

```mermaid
flowchart LR
    A[9 raw CSVs] -->|bronze.py| B[(bronze)]
    B -->|sql/silver| C[(silver: dims, orders, fact_order_items)]
    C -->|quality.py| Q[data_quality.json]
    C -->|sql/gold| D[(gold: 6 marts)]
    D --> R[results/ + charts]
    C -.->|sql/hive| H[(Hive external tables)]
```

- **Bronze:** raw CSVs saved as Parquet with explicit schemas. No cleaning happens here, so I can always re-run silver from it.
- **Silver:** typed timestamps, one review per order, payments rolled up per order, delivery metrics (days taken, days vs. the promised date, late flag). The order-item fact table is partitioned by purchase month, giving 24 partitions.
- **Gold:** six marts: monthly KPIs, delivery vs. review score, state logistics, seller ranking, category scorecard and repeat customers.

All transformations are plain `.sql` files that a small Python runner executes in order. Tables are stored in a
local Hive metastore, so they survive between Spark sessions. `sql/hive/` has the same silver tables as
Hive `EXTERNAL` tables, plus a few HiveQL queries, so the warehouse can also sit on HDFS.

Full build time is about 39 seconds on a 2-vCPU machine.

## What I found

All numbers are for Jan 2017 – Aug 2018. The months before and after have very few orders.
I re-computed the main numbers separately in pandas, and they match.

### Late delivery is what drives bad reviews

![1-2 star share by delivery vs. promised date](docs/charts/01_delivery_vs_review.svg)

When an order arrives on time or early, about 9–12% of reviews are 1–2 stars. At 1–3 days late
that becomes 32%, and past a week late it's around 80%. Only 6.7% of orders were late, but
they account for about a third of all 1–2 star reviews.

This is a correlation. To prove the delay is what causes the bad review, the next step
would be a test, for example sending some customers a "your order is delayed" message and comparing reviews.

### The delivery estimates are padded, and the Northeast is still late

![Delivery time by state](docs/charts/02_state_delivery.svg)

Olist promises 24 days on average but delivers in about 12.5, so most orders arrive ~12 days
"early". That hides a regional problem. São Paulo gets its orders in 8.7 days. Pará takes 23.8,
and Maranhão has a 17.5% late rate. The four lowest-rated states with 500+ orders (MA, PA, BA, CE)
are all in the North/Northeast.

Freight explains part of it. Shipping is 25% of the item price in São Paulo and 54% in Maranhão.
76% of São Paulo orders have a seller in the same state; in Pará that figure is zero. Getting more
sellers, or a warehouse, in the Northeast would probably help both cost and lateness.

### February–March 2018 looks like a logistics incident

The late rate went from 5.7% in January 2018 to 14.1% in February and 19% in March. Average
reviews dropped to 3.81, the lowest in the dataset. In April it was back to normal (4.5% late),
and sales stayed flat the whole time. Black Friday 2017 shows the same pattern on a smaller scale.
Reviews seem to follow delivery capacity much more closely than demand.

### A few sellers carry the marketplace

![Seller concentration](docs/charts/03_seller_pareto.svg)

134 of 3,029 sellers (4.4%) make up half of all sales, and the top 10% make up 67%.

### Strong growth, but almost nobody comes back

![Monthly GMV](docs/charts/04_monthly_gmv.svg)

Sales grew 140% (Jan–Aug 2018 vs. the same months of 2017) to R$15.7M over the period. Baby
products, watches and health & beauty grew fastest. But 97% of customers only ever bought once,
so growth comes almost entirely from new customers.

## Data quality

`quality.py` runs 14 checks after the silver step. The 8 "hard" checks stop the pipeline if they
fail. They cover unique keys, no orphan orders/items, no negative prices, review scores 1–5, and no
rows lost between bronze and silver. All of them pass. The soft checks are reported:

| Issue | Rows | What I did |
|---|---:|---|
| Products with no category | 610 | labelled `unknown`, kept in sales |
| Orders with no review | 768 | left out of review metrics only |
| Orders with 2 reviews | 551 | kept the most recent one |
| Payments don't match items + freight (> R$1) | 249 | flagged; sales use item prices |
| "Delivered" but no delivery date | 8 | left out of delivery metrics |

One thing that tripped me up: some review comments contain line breaks and quotes. Reading the
CSV without `multiLine` and `escape` silently splits ~800 reviews into broken rows. Bronze now uses
explicit schemas with `FAILFAST`, so a bad file fails loudly instead.

## Running it

You need Python 3.10+ and Java 17.

```bash
git clone https://github.com/tanmaimajety01/olist-marketplace-lakehouse-spark.git
cd olist-marketplace-lakehouse-spark
make setup
make data      # needs a Kaggle API token, or unzip the Kaggle download into data/raw/
make build
make charts
make test
```

The tests build a tiny fake dataset by hand and run the real silver and gold SQL on it. They check
the rules the findings depend on. For example, an order delivered on the estimated date is not
late, the latest review wins, and cancelled orders don't count towards sales.

## Repo layout

```
src/olist_lakehouse/   bronze, sql runner, quality checks, pipeline, charts
sql/silver/            3 Spark SQL models
sql/gold/              6 Spark SQL marts
sql/hive/              HiveQL external tables and example queries
results/               exported gold tables, metrics.json, data_quality.json
docs/charts/           charts used in this README
tests/                 pytest
```

## Limitations / next steps

- The findings are correlations. A regression controlling for category, price and state would be the next step.
- "Late" is measured in whole days against Olist's own estimate, not a carrier SLA.
- I'd like to add Spark Structured Streaming for new orders, plus a dashboard on top of the gold tables.

Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0). The raw data is not included in the repo.
