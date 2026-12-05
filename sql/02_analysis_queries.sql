-- 02_analysis_queries.sql
-- Business questions answered with SQL before building the dashboard.
-- Definitions used everywhere (and mirrored in the DAX measures):
--   Revenue  = SUM(item_price) of orders that were not canceled/unavailable (freight excluded)
--   Window   = purchases from 2017-01-01 to 2018-08-31 (in_analysis_window = 1)
--   Late     = delivered on a later day than the estimated delivery date
-- Each query starts with "-- Q<n>:" so scripts/02_load_sqlite.py can run them one by one.

-- Q1: Headline KPIs
SELECT
    COUNT(DISTINCT s.order_id)                                   AS orders,
    ROUND(SUM(s.item_price), 0)                                  AS revenue,
    ROUND(SUM(s.item_price) / COUNT(DISTINCT s.order_id), 2)     AS avg_order_value,
    COUNT(DISTINCT s.customer_unique_id)                         AS customers,
    ROUND(SUM(s.item_freight) * 100.0 / SUM(s.item_price), 1)    AS freight_pct_of_revenue
FROM fact_sales s
WHERE s.is_canceled = 0 AND s.in_analysis_window = 1;

-- Q2: Monthly revenue trend with month-over-month growth (window function LAG)
WITH monthly AS (
    SELECT d.year_month,
           SUM(s.item_price)          AS revenue,
           COUNT(DISTINCT s.order_id) AS orders
    FROM fact_sales s
    JOIN dim_date d ON d.date = s.purchase_date
    WHERE s.is_canceled = 0 AND s.in_analysis_window = 1
    GROUP BY d.year_month
)
SELECT year_month,
       ROUND(revenue, 0) AS revenue,
       orders,
       ROUND((revenue - LAG(revenue) OVER (ORDER BY year_month)) * 100.0
             / LAG(revenue) OVER (ORDER BY year_month), 1) AS mom_growth_pct
FROM monthly
ORDER BY year_month;

-- Q3: Top 10 categories by revenue, with share of total and average review score
WITH cat AS (
    SELECT p.category,
           SUM(s.item_price)          AS revenue,
           COUNT(DISTINCT s.order_id) AS orders,
           AVG(s.review_score)        AS avg_review
    FROM fact_sales s
    JOIN dim_product p ON p.product_id = s.product_id
    WHERE s.is_canceled = 0 AND s.in_analysis_window = 1
    GROUP BY p.category
)
SELECT category,
       ROUND(revenue, 0)                                       AS revenue,
       orders,
       ROUND(revenue * 100.0 / SUM(revenue) OVER (), 1)        AS revenue_share_pct,
       ROUND(avg_review, 2)                                    AS avg_review,
       RANK() OVER (ORDER BY revenue DESC)                     AS revenue_rank
FROM cat
ORDER BY revenue DESC
LIMIT 10;

-- Q4: Does late delivery hurt customer satisfaction? (the headline insight)
SELECT delivery_status,
       COUNT(*)                                                         AS orders,
       ROUND(AVG(review_score), 2)                                      AS avg_review,
       ROUND(SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) * 100.0
             / COUNT(review_score), 1)                                  AS negative_review_pct
FROM fact_orders
WHERE is_delivered = 1 AND in_analysis_window = 1
GROUP BY delivery_status
ORDER BY avg_review DESC;

-- Q5: Delivery performance by customer state (slowest first)
SELECT c.customer_state,
       c.region,
       COUNT(*)                          AS delivered_orders,
       ROUND(AVG(o.delivery_days), 1)    AS avg_delivery_days,
       ROUND(AVG(o.promised_days), 1)    AS avg_promised_days,
       ROUND(AVG(o.is_late) * 100, 1)    AS late_pct
FROM fact_orders o
JOIN dim_customer c ON c.customer_unique_id = o.customer_unique_id
WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
GROUP BY c.customer_state, c.region
HAVING COUNT(*) >= 100
ORDER BY late_pct DESC;

-- Q6: Late-delivery rate by month (operations trend)
SELECT d.year_month,
       COUNT(*)                        AS delivered_orders,
       ROUND(AVG(o.is_late) * 100, 1)  AS late_pct,
       ROUND(AVG(o.delivery_days), 1)  AS avg_delivery_days
FROM fact_orders o
JOIN dim_date d ON d.date = o.purchase_date
WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
GROUP BY d.year_month
ORDER BY d.year_month;

-- Q7: Seller concentration (Pareto): what share of revenue do the top 20% of sellers make?
WITH seller_rev AS (
    SELECT seller_id, SUM(item_price) AS revenue
    FROM fact_sales
    WHERE is_canceled = 0 AND in_analysis_window = 1
    GROUP BY seller_id
),
ranked AS (
    SELECT seller_id, revenue,
           NTILE(5) OVER (ORDER BY revenue DESC) AS quintile
    FROM seller_rev
)
SELECT quintile                                              AS seller_quintile,
       COUNT(*)                                              AS sellers,
       ROUND(SUM(revenue), 0)                                AS revenue,
       ROUND(SUM(revenue) * 100.0 / (SELECT SUM(revenue) FROM seller_rev), 1) AS revenue_share_pct
FROM ranked
GROUP BY quintile
ORDER BY quintile;

-- Q8: Customer loyalty: how many customers ever come back?
SELECT COUNT(*)                                        AS customers,
       SUM(is_repeat_customer)                         AS repeat_customers,
       ROUND(AVG(is_repeat_customer) * 100, 2)         AS repeat_rate_pct,
       ROUND(AVG(lifetime_value), 2)                   AS avg_lifetime_value,
       ROUND(AVG(CASE WHEN is_repeat_customer = 1 THEN lifetime_value END), 2) AS avg_ltv_repeat
FROM dim_customer;

-- Q9: Payment mix
SELECT payment_type,
       COUNT(*)                                                AS orders,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1)      AS share_pct,
       ROUND(AVG(payment_value), 2)                            AS avg_payment,
       ROUND(AVG(payment_installments), 1)                     AS avg_installments
FROM fact_orders
WHERE is_canceled = 0 AND in_analysis_window = 1 AND payment_type IS NOT NULL
GROUP BY payment_type
ORDER BY orders DESC;

-- Q10: Where does the delay happen? Seller handling vs carrier transit, on-time vs late orders
SELECT CASE WHEN is_late = 1 THEN 'Late' ELSE 'On time' END AS outcome,
       COUNT(*)                                   AS orders,
       ROUND(AVG(approval_hours), 1)              AS avg_approval_hours,
       ROUND(AVG(seller_to_carrier_days), 1)      AS avg_seller_to_carrier_days,
       ROUND(AVG(carrier_to_customer_days), 1)    AS avg_carrier_to_customer_days,
       ROUND(AVG(promised_days), 1)               AS avg_promised_days
FROM fact_orders
WHERE is_delivered = 1 AND in_analysis_window = 1
GROUP BY outcome;
