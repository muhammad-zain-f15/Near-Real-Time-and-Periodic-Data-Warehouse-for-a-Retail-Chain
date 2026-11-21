

BUFFER_SIZE = 1000
CHUNK_SIZE = 500
PARTITION_SIZE = 500

STREAM_SPEED = 80
HOUR_SECONDS = 60

CUSTOMER_MASTER_FILE = "data/customer_master_data.csv"
PRODUCT_MASTER_FILE = "data/product_master_data.csv" 

ONLINE_SALES_STREAM_FILE = "data/online_sales_stream.csv"

CUSTOMER_COLUMNS = ["customer_id", "gender", "age_group", "occupation",
                    "city_category", "stay_in_current_city_years", "marital_status"]

PRODUCT_COLUMNS = ["product_id", "product_name", "product_category",
                   "supplier_id", "supplier_name"]

# Attributes added by each MESHJOIN pass (everything except the join key)
CUSTOMER_ATTRS = CUSTOMER_COLUMNS[1:]
PRODUCT_ATTRS = PRODUCT_COLUMNS[1:]

# Priority levels for stream buffer (lower number = higher priority)
ONLINE_PRIORITY = 1
PERIODIC_PRIORITY = 2
SHED_PRIORITY = 3

# Stream speeds (transactions/second)
PEAK_STREAM_SPEED = 80
NON_PEAK_STREAM_SPEED = 10

# Capacity and Load Shedding Watermarks (out of BUFFER_SIZE = 1000)
BUFFER_HIGH_WATERMARK = 700   # Shed periodic data if buffer >= 700
BUFFER_LOW_WATERMARK = 300    # Readmit shed data if buffer < 300

