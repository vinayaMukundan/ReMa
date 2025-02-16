import psycopg2
import pandas as pd
import json
from datetime import date, datetime

def ConvertToJson(df: pd.DataFrame) -> str:
    """
    Convert a DataFrame to a JSON string with custom key names.


    :param df: Input DataFrame containing the data.
    :param key_mapping: A dictionary mapping original column names to custom key names.
    :return: JSON string representation of the DataFrame.
    """
    key_mapping = {
        "G_PAPER": "PaperID",
        "T_URL": "URL",
        "N_YEAR": "Year",
        "D_PUB": "DateOfPublication",
        "T_VENUE": "Venue",
        "T_TITLE": "Title",
        "T_ABSTRACT": "Abstract",
        "N_CITN": "CitationCount",
        "T_PUBTYP": "PublicationType",
        "J_FOS": "FieldsOfStudy",
        "J_AUTHOR": "Authors",
        "J_JOURNAL": "Journal",
        "G_CLUSTER": "ClusterID",
        "P_COORD": "CoOrdinates",
        "X_COORD": "XCoOrd",
        "Y_COORD": "YCoOrd",
        "T_GEN_NM": "GeneratedName"
    }

    if df.empty:
        return json.dumps({"error": "No data found"})

    # If no key mapping is provided, use the original column names
    if key_mapping is None:
        key_mapping = {col: col for col in df.columns}

    # Convert DataFrame to a list of dictionaries
    data = df.to_dict(orient="records")

    # Function to serialize non-JSON-serializable objects
    def serialize(obj):
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()  # Convert date/datetime to ISO format string
        elif isinstance(obj, (list, dict, str, int, float, bool, type(None))):
            return obj  # Already JSON-serializable
        else:
            return str(obj)  # Convert other types to strings

    # Recursively serialize all objects in the data
    def recursive_serialize(item):
        if isinstance(item, dict):
            return {key_mapping.get(key, key): recursive_serialize(value) for key, value in item.items()}
        elif isinstance(item, list):
            return [recursive_serialize(element) for element in item]
        else:
            return serialize(item)

    # Apply serialization to the data
    serialized_data = recursive_serialize(data)

    # If there's only one record, return it as a single JSON object
    if len(serialized_data) == 1:
        return json.dumps(serialized_data[0], indent=4)
    else:
        return json.dumps(serialized_data, indent=4)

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
