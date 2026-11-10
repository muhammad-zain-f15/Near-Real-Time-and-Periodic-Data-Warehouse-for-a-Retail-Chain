import pandas as pd
import numpy as np


# load dataset
df = pd.read_excel("data/data.xlsx")

# Rename columns
df = df.rename(columns={
    "InvoiceNo": "transaction_id",
    "StockCode": "product_id",
    "Description": "product_name",
    "Quantity": "quantity",
    "InvoiceDate": "event_time",
    "UnitPrice": "unit_price",
    "CustomerID": "customer_id",
    "Country": "country"
})

# Data Cleaning
transactions_before = len(df)

df = df[
    (df["quantity"] > 0) &
    (df["unit_price"] > 0) &
    (df["customer_id"].notna()) &
    (~df["transaction_id"].astype(str).str.startswith("C"))
].copy()

transactions_after = len(df)

print("Transactions before cleaning:", transactions_before)
print("Transactions after cleaning:", transactions_after)

df.to_csv("data/cleaned_data.csv", index=False)