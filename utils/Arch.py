import psycopg2
import pandas as pd
import math
from psycopg2.extras import Json

def ConnectDB_RUN():
    """
    Establishes and returns a connection to the PostgreSQL database.
    """
    try:
        conn = psycopg2.connect(
            database="RM_RUN",
            user="postgres",
            password="admin",
            host="localhost",
            port="5433"
        )
        return conn
    except Exception as e:
        # print(f"Error connecting to the database: {e}")
        raise

def is_valid(x):
    return not (
            x is None or
            (isinstance(x, float) and math.isnan(x)) or
            (isinstance(x, pd._libs.tslibs.nattype.NaTType))
    )

def safe_json(x):
    return Json(x) if isinstance(x, (list, dict)) else None
