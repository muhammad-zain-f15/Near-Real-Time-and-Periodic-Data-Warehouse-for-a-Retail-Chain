# Near-Real-Time-and-Periodic-Data-Warehouse-for-a-Retail-Chain
design, implement, and analyse a Data Warehouse (DW) for a retail chain.

# Raw Dataset link
https://archive.ics.uci.edu/dataset/352/online+retail

# Data preprocessing
1. Rename Columns
2. Data Cleaning: 
Keep a transaction only when the quantity is greater than zero, the unit price is
greater than zero, and the customer ID is present. Drop cancellations. A cancellation is a shopping
cart whose transaction_id starts with C.
