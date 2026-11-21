CREATE DATABASE IF NOT EXISTS retail_db;

USE retail_db;

CREATE TABLE periodic_sales_data (
    sales_key BIGINT PRIMARY KEY,
    transaction_id INT,
    customer_id INT,
    product_id VARCHAR(20),
    quantity INT,
    unit_price DECIMAL(10, 2),
    event_time DATETIME,
    sales_mode VARCHAR(10),
    released_hour INT,
    released BOOLEAN DEFAULT FALSE
);

SELECT *
FROM periodic_sales_data
WHERE released_hour = 1
AND released = 1;

UPDATE periodic_sales_data
SET released = 0;
                    
			