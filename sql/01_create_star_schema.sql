-- 01_create_star_schema.sql
-- Star schema for the Olist e-commerce analytics project.
-- Written for SQLite (used by scripts/02_load_sqlite.py). Runs on PostgreSQL / MySQL with
-- small type changes (TEXT -> VARCHAR, REAL -> DECIMAL(10,2)).
--
--          dim_date      dim_product
--              \            /
--   dim_customer -- fact_sales -- dim_seller        (grain: one order item)
--              \
--               fact_orders                         (grain: one order)
--              /
--          dim_date

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS fact_orders;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_seller;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_date (
    date            TEXT PRIMARY KEY,      -- YYYY-MM-DD
    year            INTEGER,
    quarter         TEXT,
    month_number    INTEGER,
    month_name      TEXT,
    year_month      TEXT,
    weekday_number  INTEGER,               -- 1 = Monday
    weekday_name    TEXT,
    is_weekend      INTEGER
);

CREATE TABLE dim_customer (
    customer_unique_id      TEXT PRIMARY KEY,
    customer_zip_code_prefix INTEGER,
    customer_city           TEXT,
    customer_state          TEXT,
    first_order_date        TEXT,
    lifetime_orders         INTEGER,
    lifetime_value          REAL,
    state_name              TEXT,
    region                  TEXT,
    map_location            TEXT,
    cohort_month            TEXT,
    is_repeat_customer      INTEGER
);

CREATE TABLE dim_product (
    product_id   TEXT PRIMARY KEY,
    category     TEXT,
    weight_g     REAL,
    weight_band  TEXT,
    volume_cm3   REAL,
    photos_qty   REAL
);

CREATE TABLE dim_seller (
    seller_id              TEXT PRIMARY KEY,
    seller_zip_code_prefix INTEGER,
    seller_city            TEXT,
    seller_state           TEXT,
    state_name             TEXT,
    region                 TEXT,
    map_location           TEXT
);

CREATE TABLE fact_orders (
    order_id                 TEXT PRIMARY KEY,
    customer_unique_id       TEXT REFERENCES dim_customer(customer_unique_id),
    purchase_date            TEXT REFERENCES dim_date(date),
    purchase_hour            INTEGER,
    order_status             TEXT,
    item_count               INTEGER,
    seller_count             INTEGER,
    items_value              REAL,
    freight_value            REAL,
    order_value              REAL,
    payment_value            REAL,
    payment_type             TEXT,
    payment_installments     INTEGER,
    payment_methods_used     INTEGER,
    review_score             INTEGER,
    review_bucket            TEXT,
    has_comment              INTEGER,
    approval_hours           REAL,
    seller_to_carrier_days   REAL,
    carrier_to_customer_days REAL,
    delivery_days            REAL,
    promised_days            REAL,
    is_delivered             INTEGER,
    is_late                  INTEGER,
    days_late                REAL,
    delivery_status          TEXT,
    is_canceled              INTEGER,
    customer_order_number    INTEGER,
    customer_type            TEXT,
    in_analysis_window       INTEGER
);

CREATE TABLE fact_sales (
    order_id            TEXT,
    order_item_id       INTEGER,
    product_id          TEXT REFERENCES dim_product(product_id),
    seller_id           TEXT REFERENCES dim_seller(seller_id),
    customer_unique_id  TEXT REFERENCES dim_customer(customer_unique_id),
    purchase_date       TEXT REFERENCES dim_date(date),
    item_price          REAL,
    item_freight        REAL,
    item_revenue        REAL,
    order_status        TEXT,
    delivery_status     TEXT,
    is_late             INTEGER,
    review_score        INTEGER,
    is_canceled         INTEGER,
    customer_type       TEXT,
    in_analysis_window  INTEGER,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE INDEX ix_sales_date     ON fact_sales(purchase_date);
CREATE INDEX ix_sales_product  ON fact_sales(product_id);
CREATE INDEX ix_sales_seller   ON fact_sales(seller_id);
CREATE INDEX ix_orders_date    ON fact_orders(purchase_date);
CREATE INDEX ix_orders_cust    ON fact_orders(customer_unique_id);
