USE retail_db;

CREATE TABLE IF NOT EXISTS shed_periodic_sales (
    shed_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sales_key BIGINT unique,
    transaction_id VARCHAR(50),
    customer_id BIGINT,
    product_id VARCHAR(50),
    quantity BIGINT,
    unit_price DOUBLE,
    event_time DATETIME,
    sales_mode VARCHAR(30),
    shed_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    reprocessed BOOLEAN DEFAULT FALSE,
    INDEX idx_reprocessed (reprocessed)
);
