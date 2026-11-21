
-- Label values written by the loader: weekday_weekend = 'Weekday'/'Weekend',
-- season = 'Spring'/'Summer'/'Fall'/'Winter', half_year = 'H1'/'H2'.
--
-- Recommended indexes (put them in the Create-DW script; Q16/Q19 need them):
  CREATE INDEX idx_fact_txn     ON fact_sales (transaction_id);
  CREATE INDEX idx_fact_date    ON fact_sales (date);
  CREATE INDEX idx_fact_product ON fact_sales (product_key);
-- =====================================================================

USE retail_db;
-- time analysis
select * from fact_sales;
select distinct
	year(date) as year,
	month(date) as month
from fact_sales
order by year(date),month(date);

select * from dim_date;

-- ---------------------------------------------------------------------
-- Q1. Top 5 products by revenue, weekdays vs weekends, monthly drill-down
--     (year 2011). Top 5 is decided on the full-year revenue of each day
--     type, then each product's revenue is broken down by month.
-- ---------------------------------------------------------------------
WITH product_revenue AS (
    SELECT d.weekday_weekend, f.product_key, SUM(f.revenue) AS year_revenue
    FROM fact_sales f
    JOIN dim_date d ON f.date = d.date
    WHERE d.year = 2011 
    GROUP BY d.weekday_weekend, f.product_key
     
),
ranked AS (
    SELECT weekday_weekend, product_key, year_revenue,
           ROW_NUMBER() OVER (PARTITION BY weekday_weekend
                              ORDER BY year_revenue DESC, product_key) AS rnk
    FROM product_revenue
)
SELECT r.weekday_weekend, r.rnk, p.product_id, p.product_name,
       d.month, SUM(f.revenue) AS monthly_revenue, r.year_revenue
FROM ranked r
JOIN fact_sales f ON f.product_key = r.product_key
JOIN dim_date d   ON f.date = d.date
                 AND d.weekday_weekend = r.weekday_weekend
                 AND d.year = 2011
JOIN dim_product p ON p.product_key = r.product_key
WHERE r.rnk <= 5
GROUP BY r.weekday_weekend, r.rnk, p.product_id, p.product_name, d.month, r.year_revenue
ORDER BY r.weekday_weekend, r.rnk, d.month;

-- ---------------------------------------------------------------------
-- Q2. Total purchase amount by gender and age, detailed by city category
-- ---------------------------------------------------------------------
SELECT c.gender, c.age_group, c.city_category,
       SUM(f.revenue) AS total_purchase_amount
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
GROUP BY c.gender, c.age_group, c.city_category
ORDER BY c.gender, c.age_group, c.city_category;

-- ---------------------------------------------------------------------
-- Q3. Total sales of each product category by customer occupation
-- ---------------------------------------------------------------------
SELECT p.product_category, c.occupation,
       SUM(f.revenue) AS total_sales
FROM fact_sales f
JOIN dim_product  p ON f.product_key  = p.product_key
JOIN dim_customer c ON f.customer_key = c.customer_key
GROUP BY p.product_category, c.occupation
ORDER BY p.product_category, total_sales DESC;

-- ---------------------------------------------------------------------
-- Q4. Purchases by gender and age group with quarterly trend (2011)
--     qoq_change_pct = % change from the previous quarter
-- ---------------------------------------------------------------------
WITH quarterly AS (
    SELECT c.gender, c.age_group, d.quarter,
           SUM(f.revenue) AS total_purchase_amount
    FROM fact_sales f
    JOIN dim_customer c ON f.customer_key = c.customer_key
    JOIN dim_date d     ON f.date = d.date
    WHERE d.year = 2011
    GROUP BY c.gender, c.age_group, d.quarter
)
SELECT gender, age_group, quarter, total_purchase_amount,
       ROUND((total_purchase_amount - LAG(total_purchase_amount) OVER w)
             / NULLIF(LAG(total_purchase_amount) OVER w, 0) * 100, 2) AS qoq_change_pct
FROM quarterly
WINDOW w AS (PARTITION BY gender, age_group ORDER BY quarter)
ORDER BY gender, age_group, quarter;

-- ---------------------------------------------------------------------
-- Q5. Top 5 occupations by sales within each product category
-- ---------------------------------------------------------------------
WITH occ_sales AS (
    SELECT p.product_category, c.occupation, SUM(f.revenue) AS total_sales
    FROM fact_sales f
    JOIN dim_product  p ON f.product_key  = p.product_key
    JOIN dim_customer c ON f.customer_key = c.customer_key
    GROUP BY p.product_category, c.occupation
),
ranked AS (
    SELECT product_category, occupation, total_sales,
           RANK() OVER (PARTITION BY product_category ORDER BY total_sales DESC) AS rnk
    FROM occ_sales
)
SELECT product_category, rnk, occupation, total_sales
FROM ranked
WHERE rnk <= 5
ORDER BY product_category, rnk;

-- ---------------------------------------------------------------------
-- Q6. City category performance by marital status, monthly breakdown,
--     over the latest six months present in the DW.

-- ---------------------------------------------------------------------
SELECT d.year, d.month, c.city_category, c.marital_status,
       SUM(f.revenue) AS purchase_amount
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
JOIN dim_date d     ON f.date = d.date
WHERE f.date >= (SELECT DATE_SUB(MAX(date), INTERVAL 6 MONTH)
                 FROM fact_sales)
GROUP BY d.year, d.month, c.city_category, c.marital_status
ORDER BY d.year, d.month, c.city_category, c.marital_status;

-- ---------------------------------------------------------------------
-- Q7. Average purchase amount by years stayed in current city and gender
-- ---------------------------------------------------------------------
SELECT c.stay_in_current_city_years, c.gender,
       ROUND(AVG(f.revenue), 2) AS avg_purchase_amount,
       COUNT(*)                 AS transactions
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
GROUP BY c.stay_in_current_city_years, c.gender
ORDER BY c.stay_in_current_city_years, c.gender;

-- ---------------------------------------------------------------------
-- Q8. City categories ranked by revenue inside each product category
-- ---------------------------------------------------------------------
WITH city_sales AS (
    SELECT p.product_category, c.city_category, SUM(f.revenue) AS total_revenue
    FROM fact_sales f
    JOIN dim_product  p ON f.product_key  = p.product_key
    JOIN dim_customer c ON f.customer_key = c.customer_key
    GROUP BY p.product_category, c.city_category
)
SELECT product_category, city_category, total_revenue,
       RANK() OVER (PARTITION BY product_category ORDER BY total_revenue DESC) AS rnk
FROM city_sales
ORDER BY product_category, rnk;

-- ---------------------------------------------------------------------
-- Q9. Month-over-month sales growth % by product category (2011).
--     LAG is computed on all months first, so Jan 2011 is compared with
--     Dec 2010 (a full month). Dec 2011 is partial.
-- ---------------------------------------------------------------------
WITH monthly AS (
    SELECT p.product_category, d.year, d.month, SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_product p ON f.product_key = p.product_key
    JOIN dim_date d    ON f.date = d.date
    WHERE d.year = 2011
    GROUP BY p.product_category, d.year, d.month
),
growth AS (
    SELECT product_category, year, month, revenue,
           LAG(revenue) OVER (PARTITION BY product_category
                              ORDER BY year, month) AS prev_revenue
    FROM monthly
)
SELECT product_category, year, month, revenue, prev_revenue,
       ROUND((revenue - prev_revenue) / NULLIF(prev_revenue, 0) * 100, 2) AS growth_pct
FROM growth
ORDER BY product_category, month;

-- ---------------------------------------------------------------------
-- Q10. Weekend vs weekday sales by age group (2011)
-- ---------------------------------------------------------------------
SELECT c.age_group,
       SUM(CASE WHEN d.weekday_weekend = 'Weekday' THEN f.revenue ELSE 0 END) AS weekday_sales,
       SUM(CASE WHEN d.weekday_weekend = 'Weekend' THEN f.revenue ELSE 0 END) AS weekend_sales
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
JOIN dim_date d     ON f.date = d.date
WHERE d.year = 2011
GROUP BY c.age_group
ORDER BY c.age_group;

-- ---------------------------------------------------------------------
-- Q11. Top 5 products by revenue for weekdays and weekends, grouped by
--      month (2011). The top 5 is chosen inside each month + day type.
-- ---------------------------------------------------------------------
WITH monthly_product AS (
    SELECT d.month, d.weekday_weekend, f.product_key, SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_date d ON f.date = d.date
    WHERE d.year = 2011
    GROUP BY d.month, d.weekday_weekend, f.product_key
),
ranked AS (
    SELECT month, weekday_weekend, product_key, revenue,
           ROW_NUMBER() OVER (PARTITION BY month, weekday_weekend
                              ORDER BY revenue DESC, product_key) AS rnk
    FROM monthly_product
)
SELECT r.month, r.weekday_weekend, r.rnk, p.product_id, p.product_name, r.revenue
FROM ranked r
JOIN dim_product p ON p.product_key = r.product_key
WHERE r.rnk <= 5
ORDER BY r.month, r.weekday_weekend, r.rnk;

-- ---------------------------------------------------------------------
-- Q12. Quarterly store revenue growth rate (2011).
--      Q1 has no previous quarter inside 2011 (growth is NULL); the data
--      for Q4 2011 ends on 9 Dec.
-- ---------------------------------------------------------------------
WITH quarterly AS (
    SELECT s.store_name, d.quarter, SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_store s ON f.store_key = s.store_key
    JOIN dim_date d  ON f.date = d.date
    WHERE d.year = 2011
    GROUP BY s.store_name, d.quarter
)
SELECT store_name, quarter, revenue,
       LAG(revenue) OVER w AS prev_quarter_revenue,
       ROUND((revenue - LAG(revenue) OVER w)
             / NULLIF(LAG(revenue) OVER w, 0) * 100, 2) AS growth_pct
FROM quarterly
WINDOW w AS (PARTITION BY store_name ORDER BY quarter)
ORDER BY store_name, quarter;

-- ---------------------------------------------------------------------
-- Q13. Supplier sales contribution by store and product name.
--      Grouped by store, then supplier, then product.
--      pct_of_store    = share of the store's total revenue
--      pct_of_supplier = share of that supplier's revenue within the store
-- ---------------------------------------------------------------------
WITH sales AS (
    SELECT s.store_name, su.supplier_name, p.product_id, p.product_name,
           SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_store    s  ON f.store_key    = s.store_key
    JOIN dim_supplier su ON f.supplier_key = su.supplier_key
    JOIN dim_product  p  ON f.product_key  = p.product_key
    GROUP BY s.store_name, su.supplier_name, p.product_id, p.product_name
)
SELECT store_name, supplier_name, product_name, revenue,
       ROUND(revenue / SUM(revenue) OVER (PARTITION BY store_name) * 100, 4)
           AS pct_of_store,
       ROUND(revenue / SUM(revenue) OVER (PARTITION BY store_name, supplier_name) * 100, 4)
           AS pct_of_supplier
FROM sales
ORDER BY store_name, supplier_name, revenue DESC;

-- ---------------------------------------------------------------------
-- Q14. Seasonal analysis of product sales: revenue of each product,
--      drilled down by season, with the product total alongside.
-- ---------------------------------------------------------------------
WITH season_sales AS (
    SELECT p.product_id, p.product_name, d.season, SUM(f.revenue) AS season_revenue
    FROM fact_sales f
    JOIN dim_product p ON f.product_key = p.product_key
    JOIN dim_date d    ON f.date = d.date
    GROUP BY p.product_id, p.product_name, d.season
)
SELECT product_id, product_name, season, season_revenue,
       SUM(season_revenue) OVER (PARTITION BY product_id) AS product_total
FROM season_sales
ORDER BY product_total DESC, product_id,
         FIELD(season, 'Spring', 'Summer', 'Fall', 'Winter');

-- ---------------------------------------------------------------------
-- Q15. Month-to-month revenue volatility per store + supplier pair
--      (% change from previous month; all loaded months, Dec 2010 - Dec 2011;
--      Dec 2011 is partial)
-- ---------------------------------------------------------------------
WITH monthly AS (
    SELECT s.store_name, su.supplier_name, d.year, d.month,
           SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_store    s  ON f.store_key    = s.store_key
    JOIN dim_supplier su ON f.supplier_key = su.supplier_key
    JOIN dim_date d      ON f.date = d.date
    GROUP BY s.store_name, su.supplier_name, d.year, d.month
)
SELECT store_name, supplier_name, year, month, revenue,
       LAG(revenue) OVER w AS prev_month_revenue,
       ROUND((revenue - LAG(revenue) OVER w)
             / NULLIF(LAG(revenue) OVER w, 0) * 100, 2) AS volatility_pct
FROM monthly
WINDOW w AS (PARTITION BY store_name, supplier_name ORDER BY year, month)
ORDER BY store_name, supplier_name, year, month;

-- ---------------------------------------------------------------------
-- Q16. Top 5 product pairs bought together. Counts DISTINCT shopping
--      carts (transaction_id); a pair is counted once per cart.
--      product_key A < B so each pair appears once and never pairs with itself.
-- ---------------------------------------------------------------------
SELECT p1.product_id AS product_1_id, p1.product_name AS product_1_name,
       p2.product_id AS product_2_id, p2.product_name AS product_2_name,
       t.carts_together
FROM (
    SELECT a.product_key AS key_1, b.product_key AS key_2,
           COUNT(DISTINCT a.transaction_id) AS carts_together
    FROM fact_sales a
    JOIN fact_sales b ON a.transaction_id = b.transaction_id
                     AND a.product_key < b.product_key
    GROUP BY a.product_key, b.product_key
    ORDER BY carts_together DESC
    LIMIT 5
) t
JOIN dim_product p1 ON p1.product_key = t.key_1
JOIN dim_product p2 ON p2.product_key = t.key_2
ORDER BY t.carts_together DESC;

-- ---------------------------------------------------------------------
-- Q17. Yearly (2011) revenue by store, supplier and product with ROLLUP.
--      Output levels: product row, supplier subtotal, store subtotal,
--      grand total. 'level' column labels each row.
-- ---------------------------------------------------------------------
SELECT CASE WHEN r.g_store    = 1 THEN 'GRAND TOTAL'
            WHEN r.g_supplier = 1 THEN 'STORE SUBTOTAL'
            WHEN r.g_product  = 1 THEN 'SUPPLIER SUBTOTAL'
            ELSE 'PRODUCT' END AS level,
       s.store_name, su.supplier_name, p.product_id, p.product_name,
       r.revenue
FROM (
    SELECT f.store_key, f.supplier_key, f.product_key,
           SUM(f.revenue) AS revenue,
           GROUPING(f.store_key)    AS g_store,
           GROUPING(f.supplier_key) AS g_supplier,
           GROUPING(f.product_key)  AS g_product
    FROM fact_sales f
    JOIN dim_date d ON f.date = d.date
    WHERE d.year = 2011
    GROUP BY f.store_key, f.supplier_key, f.product_key WITH ROLLUP
) r
LEFT JOIN dim_store    s  ON s.store_key    = r.store_key
LEFT JOIN dim_supplier su ON su.supplier_key = r.supplier_key
LEFT JOIN dim_product  p  ON p.product_key  = r.product_key
ORDER BY r.g_store, s.store_name, r.g_supplier, su.supplier_name,
         r.g_product, r.revenue DESC;

-- ---------------------------------------------------------------------
-- Q18. Quantity and revenue per product for H1, H2 and the full year (2011)
--      (H2 2011 runs Jul 1 - Dec 9)
-- ---------------------------------------------------------------------
SELECT p.product_id, p.product_name,
       SUM(CASE WHEN d.half_year = 'H1' THEN f.quantity ELSE 0 END) AS h1_quantity,
       SUM(CASE WHEN d.half_year = 'H1' THEN f.revenue  ELSE 0 END) AS h1_revenue,
       SUM(CASE WHEN d.half_year = 'H2' THEN f.quantity ELSE 0 END) AS h2_quantity,
       SUM(CASE WHEN d.half_year = 'H2' THEN f.revenue  ELSE 0 END) AS h2_revenue,
       SUM(f.quantity) AS full_year_quantity,
       SUM(f.revenue)  AS full_year_revenue
FROM fact_sales f
JOIN dim_product p ON f.product_key = p.product_key
JOIN dim_date d    ON f.date = d.date
WHERE d.year = 2011
GROUP BY p.product_id, p.product_name
ORDER BY full_year_revenue DESC;

-- ---------------------------------------------------------------------
-- Q19. High revenue spikes: days where a product's revenue is more than
--      twice its own average daily revenue (average over the days on
--      which the product was sold; all loaded dates).
-- ---------------------------------------------------------------------
WITH daily AS (
    SELECT product_key, date, SUM(revenue) AS daily_revenue
    FROM fact_sales
    GROUP BY product_key, date
),
with_avg AS (
    SELECT product_key, date, daily_revenue,
           AVG(daily_revenue) OVER (PARTITION BY product_key) AS avg_daily_revenue
    FROM daily
)
SELECT p.product_id, p.product_name, w.date,
       w.daily_revenue,
       ROUND(w.avg_daily_revenue, 2) AS avg_daily_revenue,
       ROUND(w.daily_revenue / w.avg_daily_revenue, 2) AS times_average
FROM with_avg w
JOIN dim_product p ON p.product_key = w.product_key
WHERE w.daily_revenue > 2 * w.avg_daily_revenue
ORDER BY times_average DESC, w.daily_revenue DESC;

-- ---------------------------------------------------------------------
-- Q20. View STORE_QUARTERLY_SALES: total quarterly sales by store.
--      MySQL ignores ORDER BY inside a view, so ordering is on the SELECT.
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS STORE_QUARTERLY_SALES;

CREATE VIEW STORE_QUARTERLY_SALES AS
SELECT s.store_key, s.store_name, d.year, d.quarter,
       SUM(f.revenue)  AS total_sales,
       SUM(f.quantity) AS total_quantity
FROM fact_sales f
JOIN dim_store s ON f.store_key = s.store_key
JOIN dim_date d  ON f.date = d.date
GROUP BY s.store_key, s.store_name, d.year, d.quarter;

-- Read the view ordered by store name, then quarter (year first so the
-- quarters come out chronologically: Q4 2010, Q1-Q4 2011)
SELECT * FROM STORE_QUARTERLY_SALES
ORDER BY store_name, year, quarter;

