use retail_db;



CREATE TABLE staging_sales (
    sales_key BIGINT PRIMARY KEY,
    transaction_id VARCHAR(50),
    customer_id BIGINT,
    product_id VARCHAR(50),
    quantity BIGINT,
    unit_price decimal(10,2),
    event_time DATETIME,
    sales_mode VARCHAR(30),

    gender VARCHAR(20),
    age_group VARCHAR(30),
    occupation VARCHAR(100),
    city_category VARCHAR(50),
    stay_in_current_city_years VARCHAR(20),
    marital_status VARCHAR(30),

    product_name VARCHAR(255),
    product_category VARCHAR(100),

    supplier_id VARCHAR(50),
    supplier_name VARCHAR(150),

    store_id BIGINT,
    store_name VARCHAR(150),
    city VARCHAR(100),

    revenue decimal(10,2)
);



