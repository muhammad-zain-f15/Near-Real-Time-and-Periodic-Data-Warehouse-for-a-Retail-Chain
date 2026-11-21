from database import get_connection


def load_into_dw(df):
    connection = get_connection()
    cursor = connection.cursor()

    staging_query = """
        INSERT INTO staging_sales (
            sales_key,transaction_id, customer_id, product_id, quantity,
            unit_price, event_time, sales_mode, gender, age_group,
            occupation, city_category, stay_in_current_city_years,
            marital_status, product_name, product_category,
            supplier_id, supplier_name, store_id, store_name,
            city, revenue
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s,%s
        )
    """

    try:
        data = [
            tuple(row)
            for row in df.itertuples(index=False, name=None)
        ]

        # Step 1: bulk-load chunk into staging table
        cursor.executemany(staging_query, data)
        connection.commit()
        print(f"{cursor.rowcount} records loaded into staging_sales")

        # Step 2: call stored procedure to move staging -> star schema
        cursor.callproc("load_into_star_schema")
        connection.commit()
        print("load_into_star_schema procedure executed successfully")

    except Exception as e:
        connection.rollback()
        print(f"Error loading data: {e}")
        raise

    finally:
        cursor.close()
        connection.close()
