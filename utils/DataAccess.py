import psycopg2
from psycopg2 import sql, extras
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT, AsIs
from psycopg2.extras import json, execute_values
from Arch import ConnectDB_RUN
import pandas as pd
from typing import Dict, Any, List, Union, Tuple, Optional
from datetime import datetime, date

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

def handle_special_value(val: Any) -> Any:
    """Convert Python types to PostgreSQL-compatible types"""
    if isinstance(val, (list, tuple)):
        return extras.Json(val) if isinstance(val, list) and any(isinstance(x, dict) for x in val) else val
    elif isinstance(val, dict):
        return extras.Json(val)
    elif isinstance(val, (date, datetime)):
        return val.isoformat() if not isinstance(val, (str,)) else val
    return val

def InsertIntoTable(data: dict, conflict_column: str = None) -> None:
    """
    Inserts batch or single-row data into a PostgreSQL table using fast and safe batched inserts.
    Supports optional conflict resolution on a specified column.
    Expects `data["values"]` to be in row-wise format (i.e., list of tuples/lists).
    """
    conn = None
    cursor = None
    batch_size = 1000

    try:
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        is_batch = isinstance(data["values"][0], (list, tuple))

        # Build the base INSERT statement
        insert_query = sql.SQL("INSERT INTO {table} ({columns}) VALUES %s").format(
            table=sql.Identifier(data["table"]),
            columns=sql.SQL(', ').join(map(sql.Identifier, data["columns"]))
        )

        # Add conflict resolution if specified
        if conflict_column:
            insert_query += sql.SQL(" ON CONFLICT ({conflict_col}) DO NOTHING").format(
                conflict_col=sql.Identifier(conflict_column)
            )

        def process_row(row):
            return tuple(
                None if isinstance(v, str) and v.lower() == 'nat' else v
                for v in row
            )

        if not is_batch:
            # Single row insert
            row = process_row(data["values"])
            cursor.execute(insert_query.as_string(conn) % '%s', (row,))
        else:
            # Batch insert
            processed_rows = [process_row(row) for row in data["values"]]
            execute_values(cursor, insert_query.as_string(conn), processed_rows, page_size=batch_size)

        conn.commit()

    except Exception as e:
        if conn:
            conn.rollback()
        raise e

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def UpdateTable(data: Union[Dict, List[Dict]], batch_size: int = 1000) -> None:
    """
    Update table(s) with the supplied values, supporting both single and batch operations.

    Args:
        data: Either a single dict or list of dicts containing:
              - table: Table name
              - columns: List of column names
              - values: List of corresponding values
              - where: Dict {col: value} for WHERE clause
        batch_size: Max number of updates per batch
    """
    conn = None
    try:
        conn = ConnectDB_RUN()
        with conn.cursor() as cursor:
            if isinstance(data, dict):
                data_list = [data]
                single_operation = True
            else:
                data_list = data
                single_operation = False

            for i in range(0, len(data_list), batch_size):
                batch = data_list[i:i + batch_size]

                # Assume all items in batch share same schema
                first_item = batch[0]
                table = first_item["table"]
                columns = first_item["columns"]
                where_keys = list(first_item.get("where", {}).keys())

                # Build query only once per batch if uniform
                set_clause = sql.SQL(", ").join(
                    sql.Identifier(col) + sql.SQL(" = %s")
                    for col in columns
                )

                where_conditions = []
                for key in where_keys:
                    where_conditions.append(sql.Identifier(key) + sql.SQL(" = %s"))

                where_clause = sql.SQL(" AND ").join(where_conditions)
                full_query = sql.SQL("UPDATE {} SET {}").format(
                    sql.Identifier(table),
                    set_clause
                )
                if where_clause:
                    full_query += sql.SQL(" WHERE ") + where_clause

                # Prepare all parameters at once
                params_list = []
                for item in batch:
                    set_vals = [_process_value(val) for val in item["values"]]
                    where_vals = [_process_value(val) for key, val in item.get("where", {}).items()]
                    params_list.append(tuple(set_vals + where_vals))

                # Execute
                if single_operation:
                    cursor.execute(full_query, params_list[0])
                else:
                    extras.execute_batch(cursor, full_query, params_list, page_size=batch_size)

            conn.commit()

    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
        raise
    finally:
        if conn:
            conn.close()

def _process_value(val):
    if isinstance(val, (list, dict)) and not isinstance(val, str):
        return psycopg2.extras.Json(val)
    elif isinstance(val, (date, datetime)):
        return val.isoformat() if not isinstance(val, str) else val
    return val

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
        filters: Optional[Dict[str, Union[str, List]]] = None,
        search_query: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        order_by: Optional[Dict[str, str]] = None
) -> List[Dict]:
    """
    Enhanced version of GetData with full-text search, pagination, ordering, and WHERE IN support.

    :param tables: List of table names
    :param columns: List of columns to retrieve
    :param join_column: Column for joining tables
    :param filters: Dictionary of filters {column: value} where value can be string or list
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

        # Build WHERE clause
        where_parts = []
        params = []

        # Add search query parameter if it exists
        if search_query:
            params.append(query_param)

        if filters:
            for key, value in filters.items():
                if isinstance(value, list):
                    # Handle WHERE IN clause for list values
                    placeholders = ",".join(["%s"] * len(value))
                    where_parts.append(f'"{key}" IN ({placeholders})')
                    params.extend(value)
                elif value == "IS NULL":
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
                elif isinstance(value, (list, tuple)):  # Handle array columns
                    value = list(value)
                row_dict[col_name] = value
            result.append(row_dict)

        return result

    except Exception as e:
        raise e
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def ManageIndex(
        action: str,  # 'create' or 'drop'
        table_name: str,
        index_name: str,
        column_name: str = None,
        index_type: str = 'btree',  # 'btree', 'hash', 'brin', etc.
        concurrently: bool = True,
        condition: str = None  # For partial indexes
) -> bool:
    """
    Safely creates or drops a PostgreSQL index with parameterized inputs.

    Args:
        action: 'create' or 'drop'
        table_name: Name of the table
        index_name: Name of the index
        column_name: Column to index (required for create)
        index_type: Index type (btree, hash, brin, gin, etc.)
        concurrently: Use CONCURRENTLY to avoid locking
        condition: WHERE clause for partial indexes

    Returns:
        bool: True if successful, False if failed
    """
    conn = None
    try:
        conn = ConnectDB_RUN()
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()

        if action.lower() == 'create':
            if not column_name:
                raise ValueError("column_name is required for index creation")

            # Build CREATE INDEX statement
            query = sql.SQL(
                "CREATE INDEX {concurrently} {index_name} ON {table} USING {index_type} ({column}) {condition}").format(
                concurrently=sql.SQL("CONCURRENTLY") if concurrently else sql.SQL(""),
                index_name=sql.Identifier(index_name),
                table=sql.Identifier(table_name),
                index_type=sql.SQL(index_type.upper()),
                column=sql.Identifier(column_name),
                condition=sql.SQL(f"WHERE {condition}") if condition else sql.SQL("")
            )

        elif action.lower() == 'drop':
            # Build DROP INDEX statement
            query = sql.SQL("DROP INDEX {concurrently} IF EXISTS {index_name}").format(
                concurrently=sql.SQL("CONCURRENTLY") if concurrently else sql.SQL(""),
                index_name=sql.Identifier(index_name)
            )

        else:
            raise ValueError("Action must be 'create' or 'drop'")

        cursor.execute(query)
        return True

    except Exception as e:
        print(f"Error managing index: {e}")
        return False

    finally:
        if conn:
            conn.close()