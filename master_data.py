# Section 5.4: Generating Customer Master Data

import hashlib

def stable(text, n):
    md5_hash = hashlib.md5(str(text).encode("utf-8")).hexdigest()
    return int(md5_hash[:8], 16) % n

# customer attributes
gender_list = ["Male", "Female"]
age_groups = ["0-17", "18-25", "26-35", "36-45", "46-50", "51-55", "55+"]
occupations = ["Student", "Engineer", "Teacher", "Executive", "Clerk",
               "Healthcare", "Retail", "Homemaker", "Artist", "Other"]
city_categories = ["A", "B", "C"]
stay_years = ["0", "1", "2", "3", "4+"]
marital_statuses = ["Single", "Married"]

# product attributes
product_categories = [
    "Home Decor", "Kitchen", "Stationery", "Toys", "Seasonal Gifts",
    "Bags", "Jewelry", "Garden", "Party", "Other"
]

# suppliers id mapping
suppliers = [
    ("SUP01", "Northwind Supplies"),
    ("SUP02", "Atlantic Gifts Ltd"),
    ("SUP03", "Midlands Wholesale"),
    ("SUP04", "Celtic Craft Co"),
    ("SUP05", "EuroPack Partners")
]

def generate_master_data(df):
    # customer data preparation
    customer_master = df[["customer_id", "country"]].drop_duplicates("customer_id").copy()

    customer_master["gender"] = customer_master["customer_id"].apply(
        lambda x: gender_list[stable(x, 2)]
    )

    customer_master["age_group"] = customer_master["customer_id"].apply(
        lambda x: age_groups[stable(str(x) + "age", 7)]
    )

    customer_master["occupation"] = customer_master["customer_id"].apply(
        lambda x: occupations[stable(str(x) + "occ", 10)]
    )

    customer_master["city_category"] = customer_master.apply(
        lambda row: city_categories[stable(str(row["customer_id"]) + row["country"], 3)],
        axis=1
    )

    customer_master["stay_in_current_city_years"] = customer_master["customer_id"].apply(
        lambda x: stay_years[stable(str(x) + "stay", 5)]
    )

    customer_master["marital_status"] = customer_master["customer_id"].apply(
        lambda x: marital_statuses[stable(str(x) + "mar", 2)]
    )

    customer_master = customer_master[
        ["customer_id", "gender", "age_group", "occupation", "city_category",
        "stay_in_current_city_years", "marital_status"]
    ]

    # customer data loading
    customer_master.to_csv("data/customer_master_data.csv", index=False)

    # product data preparation
    product_master = df[["product_id", "product_name"]].copy()

    product_master = product_master.groupby("product_id", as_index=False).agg(
        product_name=("product_name", lambda x: max(x.dropna(), key=len, default="UNKNOWN"))
    )

    product_master["product_category"] = product_master["product_id"].apply(
        lambda x: product_categories[stable(str(x) + "cat", 10)]
    )

    product_master["supplier_id"] = product_master["product_id"].apply(
        lambda x: suppliers[stable(x, 5)][0]
    )

    product_master["supplier_name"] = product_master["supplier_id"].map(
        dict(suppliers)
    )

    # product data loading
    product_master.to_csv("data/product_master_data.csv", index=False)