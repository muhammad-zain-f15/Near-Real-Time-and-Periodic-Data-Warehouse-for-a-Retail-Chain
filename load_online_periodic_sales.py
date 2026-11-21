import hashlib
import pandas as pd
from database import get_connection


def get_sales_mode(transaction_id):
    md5_hash = hashlib.md5(str(transaction_id).encode("utf-8")).hexdigest()

    if int(md5_hash[:8], 16) % 10 <= 6:
        return "Online"
    return "Periodic"


def load_online_periodic_sales(df):
    # Load cleaned data and assign sales mode
    print("Assigning sales modes...")
    df["sales_mode"] = df["transaction_id"].apply(get_sales_mode)


    # online sales data
    print("Generating online sales CSV...")
    online_sales = df[df["sales_mode"] == "Online"][
        ["sales_key","transaction_id", "customer_id", "product_id", "quantity",
        "unit_price", "event_time", "sales_mode"]
    ]
    online_sales.to_csv("data/online_sales_stream.csv", index=False)


    # Periodic sales data
    periodic_sales = df[df["sales_mode"] == "Periodic"].copy()

    periodic_sales = periodic_sales.sort_values("event_time")

    periodic_sales["released_hour"] = pd.qcut(
        periodic_sales.index, 48, labels=False
    )

    

    periodic_sales = periodic_sales[
        ["sales_key","transaction_id", "customer_id", "product_id", "quantity",
        "unit_price", "event_time", "sales_mode", "released_hour"]
    ]

    # load data into the reatial_db table (periodic_sales_data)
    print("Connecting to database...")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("TRUNCATE TABLE periodic_sales_data")
    query = """
    INSERT INTO periodic_sales_data
    (sales_key, transaction_id, customer_id, product_id, quantity, unit_price,
    event_time, sales_mode, released_hour)
    VALUES (%s,%s, %s, %s, %s, %s, %s, %s, %s)
    """

    data = list(periodic_sales.itertuples(index=False, name=None))

    cursor.executemany(query, data)
    conn.commit()

    cursor.close()
    conn.close()
    print("load_online_periodic_sales completed.")


df = pd.read_csv("data/cleaned_data.csv")
load_online_periodic_sales(df)