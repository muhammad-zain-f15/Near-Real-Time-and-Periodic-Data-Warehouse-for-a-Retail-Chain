USE retail_db;

DROP PROCEDURE IF EXISTS load_into_star_schema;

DELIMITER $$

CREATE PROCEDURE load_into_star_schema()
BEGIN

    -- ============================================================
    -- 1. dim_customer
    -- ============================================================
    INSERT IGNORE INTO dim_customer (
        customer_id,
        gender,
        age_group,
        occupation,
        city_category,
        stay_in_current_city_years,
        marital_status
    )
    SELECT DISTINCT
        customer_id,
        gender,
        age_group,
        occupation,
        city_category,
        stay_in_current_city_years,
        marital_status
    FROM staging_sales
    WHERE customer_id IS NOT NULL;


    -- ============================================================
    -- 2. dim_product
    -- ============================================================
    INSERT IGNORE INTO dim_product (
        product_id,
        product_name,
        product_category
    )
    SELECT DISTINCT
        product_id,
        product_name,
        product_category
    FROM staging_sales
    WHERE product_id IS NOT NULL;


    -- ============================================================
    -- 3. dim_supplier
    -- ============================================================
    INSERT IGNORE INTO dim_supplier (
        supplier_id,
        supplier_name
    )
    SELECT DISTINCT
        supplier_id,
        supplier_name
    FROM staging_sales
    WHERE supplier_id   IS NOT NULL
      AND supplier_name IS NOT NULL;


    -- ============================================================
    -- 4. dim_store
    -- ============================================================
    INSERT IGNORE INTO dim_store (
        store_id,
        store_name,
        city
    )
    SELECT DISTINCT
        store_id,
        store_name,
        city
    FROM staging_sales
    WHERE store_id IS NOT NULL;


    -- ============================================================
    -- 5. dim_date  (fully derived from event_time)
    -- ============================================================
    INSERT IGNORE INTO dim_date (
        date,
        day,
        month,
        quarter,
        year,
        day_of_week,
        weekday_weekend,
        season,
        half_year
    )
    SELECT DISTINCT
        DATE(event_time)                                AS date,
        DAY(event_time)                                 AS day,
        MONTH(event_time)                               AS month,
        QUARTER(event_time)                             AS quarter,
        YEAR(event_time)                                AS year,
        DAYNAME(event_time)                             AS day_of_week,

        CASE
            WHEN DAYOFWEEK(event_time) IN (1, 7) THEN 'Weekend'
            ELSE 'Weekday'
        END                                             AS weekday_weekend,

        CASE
            WHEN MONTH(event_time) IN (12, 1, 2)  THEN 'Winter'
            WHEN MONTH(event_time) IN (3, 4, 5)   THEN 'Spring'
            WHEN MONTH(event_time) IN (6, 7, 8)   THEN 'Summer'
            WHEN MONTH(event_time) IN (9, 10, 11) THEN 'Autumn'
        END                                             AS season,

        CASE
            WHEN MONTH(event_time) <= 6 THEN 'H1'
            ELSE 'H2'
        END                                             AS half_year

    FROM staging_sales
    WHERE event_time IS NOT NULL;


    -- ============================================================
    -- 6. dim_time  (fully derived from event_time)
    -- ============================================================
    INSERT IGNORE INTO dim_time (
        hour,
        hour_label
    )
    SELECT DISTINCT
        HOUR(event_time)                                AS hour,
        CONCAT(LPAD(HOUR(event_time), 2, '0'), ':00')  AS hour_label
    FROM staging_sales
    WHERE event_time IS NOT NULL;


    -- ============================================================
    -- 7. fact_sales
    --    Surrogate keys resolved via JOINs on dimension tables.
    --    processing_mode derived from sales_mode.
    -- ============================================================
    INSERT IGNORE INTO fact_sales (
        sales_key,
        transaction_id,
        customer_key,
        product_key,
        supplier_key,
        store_key,
        date,
        hour,
        quantity,
        revenue,
        sales_mode,
        processing_mode
    )
    SELECT
       s.sales_key,
        s.transaction_id,
        dc.customer_key,
        dp.product_key,
        dsu.supplier_key,
        dst.store_key,
        DATE(s.event_time) AS date,
        HOUR(s.event_time) AS hour,
        s.quantity,
        s.revenue,
        s.sales_mode,

        CASE
            WHEN s.sales_mode = 'Online'   THEN 'Real-Time'
            WHEN s.sales_mode = 'Periodic' THEN 'Periodic'
            ELSE 'Unknown'
        END AS processing_mode

    FROM staging_sales s
    JOIN dim_customer dc  ON dc.customer_id  = s.customer_id
    JOIN dim_product  dp  ON dp.product_id   = s.product_id
    JOIN dim_supplier dsu ON dsu.supplier_id = s.supplier_id
    JOIN dim_store    dst ON dst.store_id    = s.store_id;


    -- ============================================================
    -- 8. Clear staging after successful load
    -- ============================================================
    TRUNCATE TABLE staging_sales;

END$$

DELIMITER ;
