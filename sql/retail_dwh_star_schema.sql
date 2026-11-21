CREATE DATABASE IF NOT EXISTS retail_db;

USE retail_db;

-- Drop existing view and tables
DROP VIEW IF EXISTS STORE_QUARTERLY_SALES;

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_time;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_store;
DROP TABLE IF EXISTS dim_supplier;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_customer;


-- 1. Customer Dimension
CREATE TABLE dim_customer (
    customer_key INT AUTO_INCREMENT PRIMARY KEY,
    customer_id BIGINT unique,
    gender VARCHAR(10),
    age_group VARCHAR(10),
    occupation VARCHAR(30),
    city_category VARCHAR(5),
    stay_in_current_city_years VARCHAR(5),
    marital_status VARCHAR(10)
);


-- 2. Product Dimension
CREATE TABLE dim_product (
    product_key INT AUTO_INCREMENT PRIMARY KEY,
    product_id VARCHAR(20) unique,
    product_name VARCHAR(255),
    product_category VARCHAR(30)
);


-- 3. Supplier Dimension
CREATE TABLE dim_supplier (
    supplier_key INT AUTO_INCREMENT PRIMARY KEY,
    supplier_id VARCHAR(10) unique,
    supplier_name VARCHAR(100)
);


-- 4. Store Dimension
CREATE TABLE dim_store (
    store_key INT AUTO_INCREMENT PRIMARY KEY,
    store_id INT unique,
    store_name VARCHAR(100),
    city VARCHAR(50)
);


-- 5. Time Dimension
CREATE TABLE dim_date (
    date DATE PRIMARY KEY,
    day INT,
    month INT,
    quarter INT,
    year INT,
    day_of_week VARCHAR(15),
    weekday_weekend VARCHAR(10),
    season VARCHAR(10),
    half_year VARCHAR(10)
);

CREATE TABLE dim_time (
    hour INT PRIMARY KEY,
    hour_label VARCHAR(10)
);


-- 6. Sales Fact Table
CREATE TABLE fact_sales (
    sales_key BIGINT PRIMARY KEY,
    transaction_id BIGINT,
    customer_key INT,
    product_key INT,
    supplier_key INT,
    store_key INT,
    date DATE,
    hour INT,
    quantity INT,
    revenue DECIMAL(12, 2),
    sales_mode VARCHAR(10),
    processing_mode VARCHAR(10),

    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
    FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
    FOREIGN KEY (supplier_key) REFERENCES dim_supplier(supplier_key),
    FOREIGN KEY (store_key) REFERENCES dim_store(store_key),
    FOREIGN KEY (date) REFERENCES dim_date(date),
    FOREIGN KEY (hour) REFERENCES dim_time(hour)
);

  CREATE INDEX idx_fact_txn     ON fact_sales (transaction_id);
  CREATE INDEX idx_fact_date    ON fact_sales (date);
  CREATE INDEX idx_fact_product ON fact_sales (product_key);