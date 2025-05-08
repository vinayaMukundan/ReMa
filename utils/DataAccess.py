import psycopg2
from psycopg2 import sql
from psycopg2 import extras
from Arch import ConnectDB_RUN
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
        filters: Optional[Dict[str, str]] = None,
        search_query: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        order_by: Optional[Dict[str, str]] = None
) -> List[Dict]:
    """
    Enhanced version of GetData with full-text search, pagination, and ordering support.

    :param tables: List of table names
    :param columns: List of columns to retrieve
    :param join_column: Column for joining tables
    :param filters: Dictionary of filters {column: value}
    :param search_query: Full-text search query string
    :param limit: Maximum number of records to return
    :param offset: Number of records to skip
    :param order_by: Dictionary of {column: 'ASC'/'DESC'} for ordering
    :return: List of dictionaries with results
    """
    conn = ConnectDB_RUN()
    cursor = None
    try:
        cursor = conn.cursor()

        # Default filters: Ensure B_DEL is False for all tables
        if filters is None:
            filters = {}
        if len(tables) != 1:
            for table in tables:
                alias = table[0].lower()  # Use the first letter of the table as an alias
                if f'{alias}.B_DEL' not in filters:
                    filters[f'{alias}."B_DEL"'] = False
        else:
            if 'B_DEL' not in filters:
                filters['"B_DEL"'] = False

        # Build SELECT clause
        if columns is None:
            columns = ["*"]

        # Handle full-text search ranking
        query_param = None
        if search_query:
            # Add the query parameter if it's not already in columns
            if not any(col.startswith(("ts_rank(", "to_tsquery")) for col in columns):
                columns.append("ts_rank(\"TSV_SEARCH\", query) AS rank")
            query_param = search_query

        # Handle column aliases and special functions
        select_clause = []
        for col in columns:
            # Split on last occurrence of " AS " to handle complex expressions
            if " AS " in col:
                # Split on last " AS " occurrence
                last_as_index = col.rfind(" AS ")
                col_expr = col[:last_as_index].strip()
                alias = col[last_as_index + 4:].strip()  # +4 to skip " AS "

                # Handle subqueries (containing SELECT, FROM, WHERE)
                if any(keyword in col_expr.upper() for keyword in ['SELECT', 'FROM', 'WHERE']):
                    select_clause.append(f'({col_expr}) AS "{alias}"')
                # Handle special functions (ts_rank, to_tsquery)
                elif col_expr.startswith(("ts_rank(", "to_tsquery")):
                    select_clause.append(f'{col_expr} AS "{alias}"')
                # Handle array indexing
                elif "[" in col_expr and "]" in col_expr:
                    col_name, index = col_expr.split("[")
                    index = index.strip("]")
                    select_clause.append(f'"{col_name.strip()}"[{index}] AS "{alias}"')
                else:
                    select_clause.append(f'"{col_expr}" AS "{alias}"')
            else:
                # Handle array indexing without alias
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
            if search_query:
                from_clause += f", plainto_tsquery('english', %s) query"
        else:
            if not join_column:
                raise ValueError("join_column required for multiple tables")
            aliases = [table[0].lower() for table in tables]
            from_clause = " INNER JOIN ".join(
                [f'"{table}" AS {alias}' for table, alias in zip(tables, aliases)]
            )
            from_clause += f' ON {aliases[0]}."{join_column}" = {aliases[1]}."{join_column}"'
            if search_query:
                from_clause += f", plainto_tsquery('english', %s) query"
            # Ensure the join column is included in the SELECT clause
            if join_column not in columns:
                select_clause = f'{aliases[0]}."{join_column}", {select_clause}'
            # Ensure the join column is included in the SELECT clause
            if join_column not in columns:
                select_clause = f'{aliases[0]}."{join_column}", {select_clause}'

        # Build WHERE clause
        where_parts = []
        params = []

        # Add search query parameter if it exists
        if search_query:
            params.append(query_param)

        if filters:
            for key, value in filters.items():
                if value == "IS NULL":
                    where_parts.append(f'"{key}" IS NULL')
                elif value == "IS NOT NULL":
                    where_parts.append(f'"{key}" IS NOT NULL')
                elif '"' not in key:
                    where_parts.append(f'"{key}" = %s')
                    params.append(value)
                else:
                    where_parts.append(f'{key} = %s')
                    params.append(value)

        if search_query:
            where_parts.append('"TSV_SEARCH" @@ query')

        where_clause = " AND ".join(where_parts) if where_parts else None

        # Build ORDER BY clause
        order_clause = ""
        if order_by:
            order_parts = []
            for col, direction in order_by.items():
                if col in ["rank"]:  # Special case for rank which doesn't need quotes
                    order_parts.append(f'{col} {direction}')
                else:
                    order_parts.append(f'"{col}" {direction}')
            order_clause = " ORDER BY " + ", ".join(order_parts)

        # Build LIMIT/OFFSET clause
        limit_clause = ""
        if limit is not None:
            limit_clause = f" LIMIT {limit}"
            if offset is not None:
                limit_clause += f" OFFSET {offset}"

        # Construct final query
        query = f'SELECT {select_clause} FROM {from_clause}'
        if where_clause:
            query += f' WHERE {where_clause}'
        query += order_clause + limit_clause

        # Execute the query
        cursor.execute(query, params)

        # Get column names from cursor description
        column_names = [desc[0] for desc in cursor.description]

        # Fetch all rows and convert to list of dictionaries
        rows = cursor.fetchall()
        result = []
        for row in rows:
            row_dict = {}
            for i, col_name in enumerate(column_names):
                value = row[i]
                # Process special columns
                if col_name.startswith("V_") and isinstance(value, str):  # Vector columns
                    value = list(map(float, value.strip('[]').split(','))) if value else []
                elif col_name.startswith("P_") and isinstance(value, str):  # Point columns
                    value = tuple(map(float, value.strip('()').split(','))) if value else None
                row_dict[col_name] = value
            result.append(row_dict)

        return result

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        if cursor:
            cursor.close()
        conn.close()