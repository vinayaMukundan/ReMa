import psycopg2
from psycopg2 import sql
from psycopg2 import extras
from utils.Arch import ConnectDB_RUN
import pandas as pd
from psycopg2.extras import json
from typing import List, Dict, Optional

def json_parse(x):
    """
    Parse JSON strings into Python objects. If the input is already a list or invalid JSON, return it as-is.

    :param x: Input value (string, list, or other)
    :return: Parsed JSON object or original value
    """
    if isinstance(x, list):
        return x
    if isinstance(x, str):
        try:
            parsed = json.loads(x)
            return parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError:
            return [x] if x else []
    return [] if pd.isna(x) else [x]

def InsertIntoTable(data):
    conn = None
    try:
        # Establishing connection
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        # Building the SQL query dynamically
        query = sql.SQL("INSERT INTO {table} ({columns}) VALUES ({values})").format(
            table=sql.Identifier(data["table"]),
            columns=sql.SQL(", ").join(map(sql.Identifier, data["columns"])),
            values=sql.SQL(", ").join(sql.Placeholder() * len(data["values"]))
        )

        cursor.execute(query, data["values"])

        conn.commit()
        # print("Data inserted successfully.")

    except Exception as e:
        if conn:
            conn.rollback()

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def UpdateTable(data):
    conn = None
    try:
        # Establishing connection
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        # Build SET clause
        set_clause = ", ".join([f'"{col}" = %s' for col in data["columns"]])

        # Build WHERE clause
        where_clause = []
        values = list(data["values"])

        if "where" in data and data["where"]:
            for key, value in data["where"].items():
                if isinstance(value, str) and value.upper() == "IS NULL":
                    where_clause.append(f'"{key}" IS NULL')
                elif isinstance(value, str) and value.upper() == "IS NOT NULL":
                    where_clause.append(f'"{key}" IS NOT NULL')
                else:
                    where_clause.append(f'"{key}" = %s')
                    values.append(value)

            where_clause = " AND ".join(where_clause)
        else:
            where_clause = None

        # Handle vector, JSON, array, and POINT inputs
        for i, col in enumerate(data["columns"]):
            if col.startswith("V_"):  # Vector column
                values[i] = psycopg2.extras.Json(values[i])
            elif col.startswith("J_"):  # JSON column
                values[i] = psycopg2.extras.Json(values[i])
            elif col.startswith("P_"):  # POINT column
                # Ensure the POINT value is a string in the format "(x, y)"
                if isinstance(values[i], (tuple, list)):
                    values[i] = f"({values[i][0]}, {values[i][1]})"
            elif isinstance(values[i], (list, tuple)):  # Array column
                values[i] = psycopg2.extras.Array(values[i])

        # Construct the final query
        query = f'UPDATE "{data["table"]}" SET {set_clause}'
        if where_clause:
            query += f' WHERE {where_clause}'

        # Execute the query with the values
        cursor.execute(query, values)

        conn.commit()

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"Error: {e}")

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def DeleteFromTable(data):
    """
    Deletes rows from a table dynamically based on the provided data.

    Args:
        data (dict): A dictionary containing the following keys:
            - "table" (str): The name of the table to delete from.
            - "where" (dict, optional): A dictionary where keys are column names and values are their corresponding conditions.
              If no "where" is provided, all rows will be deleted.

    Example:
        data = {
            "table": "users",
            "where": {"id": 1, "status": "inactive"}
        }
    """
    conn = None
    try:
        # Establishing connection
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        # Build WHERE clause
        where_clause = []
        values = []

        if "where" in data and data["where"]:
            for key, value in data["where"].items():
                if isinstance(value, str) and value.upper() == "IS NULL":
                    where_clause.append(f'"{key}" IS NULL')
                elif isinstance(value, str) and value.upper() == "IS NOT NULL":
                    where_clause.append(f'"{key}" IS NOT NULL')
                else:
                    where_clause.append(f'"{key}" = %s')
                    values.append(value)

            where_clause = " AND ".join(where_clause)
        else:
            where_clause = None

        # Construct the final query
        query = f'DELETE FROM "{data["table"]}"'
        if where_clause:
            query += f' WHERE {where_clause}'

        # Execute the query with the values
        cursor.execute(query, values)
        print(f"{cursor.rowcount} row(s) deleted.")
        conn.commit()

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"Error: {e}")

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def GetData(
    tables: List[str],
    columns: Optional[List[str]] = None,
    join_column: Optional[str] = None,
    filters: Optional[Dict[str, str]] = None
) -> List[Dict]:
    """
    Read data from the database based on provided tables, columns, join conditions, and filters.

    :param tables: List of table names to query from.
    :param columns: List of columns to retrieve. If None, retrieves all columns.
    :param join_column: Common column for inner join. Required if more than one table is provided.
    :param filters: Dictionary of column names and values to filter by. Supports IS NULL and IS NOT NULL.
    :return: A list of dictionaries containing the filtered data.
    """
    conn = ConnectDB_RUN()

    # Default filters: Ensure B_DEL is False for all tables
    if filters is None:
        filters = {}
    if len(tables) != 1:
        for table in tables:
            alias = table[0].lower()  # Use the first letter of the table as an alias
            if f'{alias}.B_DEL' not in filters:
                filters[f'{alias}."B_DEL"'] = False
    else:
        if f'B_DEL' not in filters:
            filters[f'"B_DEL"'] = False

    # Build SELECT clause
    if columns is None:
        columns = ["*"]

    # Handle column aliases and array indexing
    select_clause = []
    for col in columns:
        if " AS " in col:
            col_expr, alias = col.split(" AS ")
            # Handle array indexing (e.g., "P_COORD[0]")
            if "[" in col_expr and "]" in col_expr:
                col_name, index = col_expr.split("[")
                index = index.strip("]")
                select_clause.append(f'"{col_name.strip()}"[{index}] AS "{alias.strip()}"')
            else:
                select_clause.append(f'"{col_expr.strip()}" AS "{alias.strip()}"')
        else:
            # Handle array indexing without alias (e.g., "P_COORD[0]")
            if "[" in col and "]" in col:
                col_name, index = col.split("[")
                index = index.strip("]")
                select_clause.append(f'"{col_name.strip()}"[{index}]')
            else:
                select_clause.append(f'"{col}"')
    select_clause = ", ".join(select_clause)

    # Build FROM clause
    if len(tables) == 1:
        from_clause = f'"{tables[0]}"'
    else:
        if join_column is None:
            raise ValueError("join_column must be provided when joining multiple tables.")
        # Create aliases for tables
        aliases = [table[0].lower() for table in tables]
        from_clause = " INNER JOIN ".join(
            [f'"{table}" AS {alias}' for table, alias in zip(tables, aliases)]
        )
        # Add join condition
        from_clause += f' ON {aliases[0]}."{join_column}" = {aliases[1]}."{join_column}"'
        # Ensure the join column is included in the SELECT clause
        if join_column not in columns:
            select_clause = f'{aliases[0]}."{join_column}", {select_clause}'

    # Build WHERE clause
    where_clause = []
    for key, value in filters.items():
        if value == "IS NULL":
            where_clause.append(f'"{key}" IS NULL')
        elif value == "IS NOT NULL":
            where_clause.append(f'"{key}" IS NOT NULL')
        elif '"' not in key:
            where_clause.append(f'"{key}" = %s')
        else:
            where_clause.append(f'{key} = %s')
    where_clause = " AND ".join(where_clause)

    # Construct the final query
    query = f'SELECT {select_clause} FROM {from_clause}'
    if where_clause:
        query += f' WHERE {where_clause}'

    try:
        # Execute the query
        df = pd.read_sql_query(query, conn, params=[v for v in filters.values() if v not in ["IS NULL", "IS NOT NULL"]])

        # Process JSONB, array, vector, and Point columns
        for col in df.columns:
            if col.startswith("J_"):  # JSONB columns
                df[col] = df[col].apply(json_parse)
            elif col.startswith("V_"):  # Vector columns
                df[col] = df[col].apply(lambda x: list(map(float, x.strip('[]').split(','))) if x else [])
            elif col.startswith("P_"):  # Point columns
                df[col] = df[col].apply(lambda x: tuple(map(float, x.strip('()').split(','))) if x else None)

        # Convert DataFrame to a list of dictionaries
        result = df.to_dict(orient='records')
        return result

    except Exception as e:
        raise e
    finally:
        conn.close()