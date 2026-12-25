CREATE TABLE stg_orders AS
SELECT
    o.order_id AS order_id,
    o.customer_id AS customer_id,
    o.amount_usd AS net_amount,
    o.order_date AS order_date
FROM raw.orders o
WHERE o.status != 'test';

CREATE TABLE fact_orders AS
WITH enriched AS (
    SELECT order_id, customer_id, net_amount, order_date FROM stg_orders
)
SELECT
    e.order_id AS order_id,
    c.customer_tier AS customer_tier,
    e.net_amount AS revenue_usd,
    e.order_date AS order_date
FROM enriched e
JOIN dim_customer c ON c.customer_id = e.customer_id;

CREATE VIEW mart_daily_revenue AS
SELECT
    f.order_date AS order_date,
    SUM(f.revenue_usd) AS daily_revenue
FROM fact_orders f
GROUP BY f.order_date;
