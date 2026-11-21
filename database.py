import mysql.connector

# Global config dictionary holding user credentials passed at runtime
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "password",
    "database": "retail_db"
}

def set_db_config(host=None, port=None, database=None, user=None, password=None):
    if host:
        DB_CONFIG["host"] = host
    if port:
        DB_CONFIG["port"] = int(port)
    if database:
        DB_CONFIG["database"] = database
    if user:
        DB_CONFIG["user"] = user
    if password is not None:
        DB_CONFIG["password"] = password

def get_connection():
    return mysql.connector.connect(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        database=DB_CONFIG["database"]
    )


