from datetime import datetime, date
from typing import Dict, Any, List, Union, Optional
import pandas as pd
import psycopg2
from psycopg2 import sql, extras
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from psycopg2.extras import json, execute_values
from Arch import ConnectDB_RUN
import logging

# Optional: set up minimal logging
logger = logging.getLogger(__name__)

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

def UpdateTable(data_list: Union[Dict, List[Dict]], chunk_size: int = 50_000) -> int:
    """
    Bulk update using UPDATE ... FROM (VALUES ...) with automatic chunking.

    Supports:
      - Multiple columns including vector, point, text, timestamp
      - WHERE conditions merged into VALUES input
      - Large datasets via internal batching (default 50k/chunk)
      - Safe SQL generation

    Args:
        data_list: Single dict or list of dicts with:
            - table: str
            - columns: list[str]  # columns to SET
            - values: list[list]  # each inner list = [set_val1, ..., where_val1, ...]
            - where: dict[col_name: placeholder] e.g., {"G_PAPER": "%s", "B_DEL": False}
        chunk_size: Max number of rows per SQL statement

    Returns:
        Total number of updated rows
    """
    conn = None
    cursor = None
    total_updated = 0

    # Normalize input
    items = data_list if isinstance(data_list, list) else [data_list]

    try:
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        for item in items:
            table = item["table"]
            set_columns = item["columns"]  # e.g., ["V_ABSTRACT", "D_LAST_UPDT"]
            row_data = item["values"]  # list of value lists
            where_template = item.get("where", {})  # e.g., {"G_PAPER": "%s", "B_DEL": False}

            if not row_data:
                continue

            # === Step 1: Separate static vs dynamic WHERE keys ===
            dynamic_where_keys = []
            static_filters = []

            for col, val in where_template.items():
                if isinstance(val, str) and val == "%s":
                    dynamic_where_keys.append(col)
                else:
                    # Static filter (e.g., B_DEL = False)
                    static_filters.append((col, val))

            # Total expected length per row
            expected_len = len(set_columns) + len(dynamic_where_keys)

            # Validate all rows
            for i, row in enumerate(row_data):
                if len(row) != expected_len:
                    raise ValueError(
                        f"Row {i} has {len(row)} values; expected {expected_len}: "
                        f"{set_columns} + {dynamic_where_keys}"
                    )

            # Split into SET and WHERE parts
            set_vals = [r[:len(set_columns)] for r in row_data]
            where_vals = [r[len(set_columns):] for r in row_data]

            # All value column names: SET cols first, then dynamic WHERE cols
            value_col_names = set_columns + dynamic_where_keys

            # Build SQL identifiers
            value_cols_sql = sql.SQL(", ").join(sql.Identifier(c) for c in value_col_names)
            table_sql = sql.Identifier(table)

            # === Step 3: Build SET
            set_parts = []
            for col in set_columns:
                base = sql.Identifier(col) + sql.SQL(" = data.") + sql.Identifier(col)
                if col.startswith("P_"):
                    base += sql.SQL("::point")
                set_parts.append(base)

            set_clauses = sql.SQL(", ").join(set_parts)

            # Dynamic WHERE: t."col" = data."col"
            dynamic_where_sql = sql.SQL(" AND ").join(
                sql.Identifier("t") + sql.SQL(".") + sql.Identifier(k) +
                sql.SQL(" = data.") + sql.Identifier(k)
                for k in dynamic_where_keys
            )

            # Static WHERE: add filters like "B_DEL = false"
            extra_conditions = []
            for col, val in static_filters:
                if val is None:
                    extra_conditions.append(
                        sql.Identifier("t") + sql.SQL(".") + sql.Identifier(col) + sql.SQL(" IS NULL"))
                elif isinstance(val, bool):
                    extra_conditions.append(
                        sql.Identifier("t") + sql.SQL(".") + sql.Identifier(col) + sql.SQL(f" = {val}"))
                else:
                    extra_conditions.append(sql.Identifier("t") + sql.SQL(".") + sql.Identifier(col) + sql.SQL(" = %s"))

            static_where_sql = sql.SQL(" AND ").join(extra_conditions)

            # Full WHERE
            final_where_parts = [dynamic_where_sql] + ([static_where_sql] if static_filters else [])
            final_where = sql.SQL(" AND ").join(part for part in final_where_parts if part)

            # Full Query
            query = sql.SQL("""
                UPDATE {table} AS t
                SET {set_clause}
                FROM (VALUES %s) AS data({value_cols})
                WHERE {final_where}
            """).format(
                table=table_sql,
                set_clause=set_clauses,
                value_cols=value_cols_sql,
                final_where=final_where
            )

            # Prepare flattened args for execute_values
            all_args = []
            for i in range(len(set_vals)):
                args_row = [_process_value(v) for v in set_vals[i] + where_vals[i]]
                if static_filters:
                    args_row += [_process_value(v) for _, v in static_filters if not isinstance(v, str) or v != "%s"]
                all_args.append(tuple(args_row))

            # === Step 2: Chunk and Execute ===
            for start_idx in range(0, len(all_args), chunk_size):
                chunk = all_args[start_idx:start_idx + chunk_size]

                execute_values(
                    cur=cursor,
                    sql=query.as_string(cursor),
                    argslist=chunk,
                    template=None,
                    page_size=500
                    # page_size=len(chunk)
                )
                total_updated += cursor.rowcount

        conn.commit()
        return total_updated

    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"UpdateTable failed: {e}")
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def _process_value(v: Any) -> Any:
    """Clean values before DB insertion."""
    if isinstance(v, str):
        if v.upper() == 'NAT':
            return None
        # Let psycopg2 handle quoting
    return v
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
        group_by: Optional[List[str]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        order_by: Optional[Dict[str, str]] = None
) -> List[Dict]:
    """
    Retrieves data from one or more PostgreSQL tables with full support for:
     - Quoted identifiers (e.g., "G_PAPER", "P_CENTROID")
     - Joins (INNER JOIN on join_column)
     - Column aliasing: 'expr AS "alias"'
     - Array/point indexing: 'P."P_COORD"[0] AS "X"'
     - Filtering: =, IN, IS NULL, IS NOT NULL
     - Full-text search via TSV_SEARCH
     - GROUP BY, ORDER BY, LIMIT/OFFSET
     - Automatic B_DEL = false filtering
     - Case-sensitive column names (preserved)

    This method is safe against identifier misquoting and works with both:
     - Simple column names: "G_PAPER"
     - Complex expressions: C."P_CENTROID"[0]

    Parameters:
        tables: List[str] - Table names (e.g., ["PAPER"], ["CLUSTER", "PAPER"])
        columns: Optional[List[str]] - SELECT list (e.g., 'P."T_TITLE"', 'X(P."P_COORD") AS "X"')
        join_column: Optional[str] - Column to join on (e.g., "G_CLUSTER")
        filters: Optional[Dict] - WHERE conditions, e.g., {"V_ABSTRACT": "IS NULL"}
        search_query: Optional[str] - Full-text search term
        group_by: Optional[List[str]] - GROUP BY expressions
        order_by: Optional[Dict[col, dir]] - e.g., {'"G_CLUSTER"': 'ASC'}
        limit, offset: For pagination

    Returns:
        List[Dict]: Each row as a dict; vector/point columns auto-parsed
    """
    conn = ConnectDB_RUN()  # Your DB connection function
    cursor = None
    try:
        cursor = conn.cursor()

        # ----------------------------------------------------------------------
        # 1. DEFAULT FILTERS: Automatically add "B_DEL" = false for all tables
        #    Uses table alias (first letter uppercase): C."B_DEL", P."B_DEL"
        # ----------------------------------------------------------------------
        if filters is None:
            filters = {}
        for table in tables:
            alias = table[0].upper()  # Use first letter: CLUSTER → C, PAPER → P
            key = f'{alias}."B_DEL"'  # e.g., C."B_DEL"
            if key not in filters:
                filters[key] = False  # Hide deleted records

        # ----------------------------------------------------------------------
        # 2. BUILD SELECT CLAUSE
        #    Handles:
        #      - Simple cols: "G_PAPER" → becomes "G_PAPER"
        #      - Aliased: 'C."P_CENTROID"[0] AS "X"'
        #      - Prevents double-quoting: ""X"" → "X"
        # ----------------------------------------------------------------------
        if columns is None:
            select_clause = "*"
        else:
            select_parts = []
            for col in columns:
                if " AS " in col:
                    # Split into expression and alias at last " AS "
                    last_as = col.rfind(" AS ")
                    expr = col[:last_as].strip()
                    alias = col[last_as + 4:].strip()

                    # Clean alias: remove surrounding quotes if present
                    if len(alias) > 2 and alias.startswith('"') and alias.endswith('"'):
                        alias = alias[1:-1]  # '"X"' → 'X'

                    # Append: {expr} AS "{clean_alias}"
                    # User is responsible for correct quoting in expr
                    select_parts.append(f'{expr} AS "{alias}"')
                else:
                    # Raw column: pass through exactly (e.g., P."P_COORD"[0])
                    select_parts.append(col)
            select_clause = ", ".join(select_parts)

        # ----------------------------------------------------------------------
        # 3. BUILD FROM & JOIN CLAUSE
        #    Single table: "PAPER" AS P
        #    Multiple: INNER JOIN with ON condition
        #    Auto-adds join_column to SELECT if missing (ensures GROUP BY works)
        # ----------------------------------------------------------------------
        if len(tables) == 1:
            alias = tables[0][0].upper()
            from_clause = f'"{tables[0]}" AS {alias}'
            if search_query:
                from_clause += ', to_tsquery(%s) AS query'
        else:
            if not join_column:
                raise ValueError("join_column is required for multiple tables")

            aliases = [t[0].upper() for t in tables]
            from_clause_parts = [
                f'"{table}" AS {alias}' for table, alias in zip(tables, aliases)
            ]
            from_clause = " INNER JOIN ".join(from_clause_parts)
            from_clause += f' ON {aliases[0]}."{join_column}" = {aliases[1]}."{join_column}"'

            if search_query:
                from_clause += ', to_tsquery(%s) AS query'

            # Auto-add join_column to SELECT if not already included
            # Ensures it's available for GROUP BY or client use
            base_columns = []
            for c in columns:
                if " AS " in c:
                    base = c.split(" AS ")[0].strip().strip('"')
                else:
                    base = c.strip().strip('"')
                base_columns.append(base)

            if join_column not in base_columns:
                primary_alias = aliases[0]
                select_clause = f'{primary_alias}."{join_column}", {select_clause}'

        # ----------------------------------------------------------------------
        # 4. BUILD WHERE CLAUSE
        #    - Simple keys: "V_ABSTRACT" → quoted → "V_ABSTRACT"
        #    - Complex keys: C."B_DEL" → (C."B_DEL")
        #    - Special: "SPATIAL_BBOX" → adds && box(...) condition
        #    - Supports: =, IN, IS NULL, IS NOT NULL
        # ----------------------------------------------------------------------
        where_parts = []
        params = []

        if search_query:
            params.append(f'{search_query}')

        for key, value in filters.items():
            if key == "SPATIAL_BBOX":
                if isinstance(value, (list, tuple)) and len(value) == 4:
                    x1, y1, x2, y2 = map(float, value)
                    # Use <@: "point is contained in box"
                    where_parts.append('P."P_COORD" <@ box(point(%s, %s), point(%s, %s))')
                    params.extend([x1, y1, x2, y2])
                continue

            #Handle raw SQL conditions
            if key.startswith("__raw__"):
                where_parts.append(value)  # Value is full SQL fragment
                continue

            # Handle regular column filters
            if '.' in key:
                parts = key.split('.', 1)
                table_alias = parts[0].upper()
                col_name = parts[1].strip('"')
                condition = f'({table_alias}."{col_name}")'
            elif '"' in key:
                condition = f'({key})'
            else:
                condition = f'"{key}"'

            if isinstance(value, list) and len(value) > 0:
                placeholders = ",".join(["%s"] * len(value))
                where_parts.append(f"{condition} IN ({placeholders})")
                params.extend(value)
            elif value == "IS NULL":
                where_parts.append(f"{condition} IS NULL")
            elif value == "IS NOT NULL":
                where_parts.append(f"{condition} IS NOT NULL")
            else:
                where_parts.append(f"{condition} = %s")
                params.append(value)

        if search_query:
            where_parts.append('"TSV_SEARCH" @@ query')

        where_clause = " AND ".join(where_parts) if where_parts else None

        # ----------------------------------------------------------------------
        # 5. BUILD GROUP BY CLAUSE
        #    - Simple: "G_CLUSTER" → "G_CLUSTER"
        #    - Complex: C."P_CENTROID"[0] → (C."P_CENTROID"[0])
        #    Avoids "could not identify equality operator for type point"
        # ----------------------------------------------------------------------
        group_clause = ""
        if group_by:
            group_parts = []
            for col in group_by:
                if '.' in col or '"' in col or '[' in col:
                    group_parts.append(f'({col})')  # Safe wrap
                else:
                    group_parts.append(f'"{col}"')  # Quote simple
            group_clause = " GROUP BY " + ", ".join(group_parts)

        # ----------------------------------------------------------------------
        # 6. BUILD ORDER BY CLAUSE
        #    Same logic: parentheses for complex, quotes for simple
        # ----------------------------------------------------------------------
        order_clause = ""
        if order_by:
            order_parts = []
            for col, direction in order_by.items():
                if '.' in col or '"' in col:
                    order_parts.append(f'({col}) {direction.upper()}')
                else:
                    order_parts.append(f'"{col}" {direction.upper()}')
            order_clause = " ORDER BY " + ", ".join(order_parts)

        # ----------------------------------------------------------------------
        # 7. LIMIT / OFFSET
        # ----------------------------------------------------------------------
        limit_clause = ""
        if limit is not None:
            limit_clause = f" LIMIT {limit}"
            if offset is not None:
                limit_clause += f" OFFSET {offset}"

        # ----------------------------------------------------------------------
        # 8. FINAL QUERY CONSTRUCTION
        # ----------------------------------------------------------------------
        query = f"SELECT {select_clause} FROM {from_clause}"
        if where_clause:
            query += f" WHERE {where_clause}"
        if group_clause:
            query += group_clause
        query += order_clause + limit_clause

        # ----------------------------------------------------------------------
        # 9. EXECUTE & FETCH
        # ----------------------------------------------------------------------
        cursor.execute(query, params)
        print(query)
        print(params)

        # Get result column names
        column_names = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()

        # ----------------------------------------------------------------------
        # 10. PROCESS RESULTS INTO LIST OF DICTIONARIES
        #     Auto-convert known types:
        #       V_* → vector string → list[float]
        #       P_* → point string → tuple(x,y)
        #       arrays → list
        # ----------------------------------------------------------------------
        result = []
        for row in rows:
            row_dict = {}
            for i, col_name in enumerate(column_names):
                value = row[i]

                # Parse vector columns: "[0.1,0.2]" → [0.1, 0.2]
                if col_name.startswith("V_") and isinstance(value, str):
                    try:
                        cleaned = value.strip("[]")
                        if cleaned:
                            value = [float(x.strip()) for x in cleaned.split(",")]
                        else:
                            value = []
                    except Exception:
                        value = []

                # Parse point columns: "(x,y)" → (x, y)
                elif col_name.startswith("P_") and isinstance(value, str):
                    try:
                        cleaned = value.strip("()")
                        coords = [float(x.strip()) for x in cleaned.split(",")]
                        value = tuple(coords) if len(coords) == 2 else None
                    except Exception:
                        value = None

                # Convert database arrays/lists to Python lists
                elif isinstance(value, (list, tuple)) and not isinstance(value, str):
                    value = list(value)

                row_dict[col_name] = value
            result.append(row_dict)

        return result

    except Exception as e:
        # Propagate error for caller to handle
        raise e

    finally:
        # Always clean up resources
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def ExecuteFunction(func_name, func_args=None, return_row=False):
    """
    Executes a PostgreSQL function and returns:
      - A single value (default) if the function returns a scalar
      - A dict (row) if return_row=True OR function returns a composite type

    Args:
        func_name (str): Name of the function, e.g., "SYSTEM_STATS"
        func_args (list): Arguments to pass to the function
        return_row (bool): If True, always return as dict (even for scalar functions)

    Returns:
        scalar, dict, or None
    """
    conn = None
    cursor = None
    try:
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        # Build query
        placeholders = ', '.join(['%s'] * len(func_args)) if func_args else ''
        if return_row:
            # Always select all columns (for row-returning functions)
            query = f'SELECT * FROM {func_name}({placeholders})'
        else:
            # For scalar: treat as single column
            query = f'SELECT {func_name}({placeholders})'

        cursor.execute(query, func_args)
        row = cursor.fetchone()
        if row is None:
            return None

        # Get result description
        desc = cursor.description

        if len(desc) == 1 and not return_row:
            # Single column → return scalar
            return row[0]
        else:
            # Multiple columns or forced row mode → return dict
            col_names = [d[0] for d in desc]
            return dict(zip(col_names, row))

    except Exception as e:
        raise e
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def CallStoredProcedure(
        procedure_name: str,
        params: list = None,
        schema: str = "public"
) -> None:
    """
    Calls a PostgreSQL stored procedure or function using CALL or SELECT.

    Uses:
      - CALL for PROCEDUREs (PostgreSQL 11+)
      - SELECT for FUNCTIONs (if CALL fails)

    Args:
        procedure_name (str): Name of the procedure/function (e.g., "RefreshClusterCentroids")
        params (list): Optional list of parameters to pass
        schema (str): Schema where the procedure lives (default: public)

    Example:
        da.CallStoredProcedure("RefreshClusterCentroids")
        da.CallStoredProcedure("MyProc", params=["arg1", 123])
    """
    conn = None
    cursor = None
    try:
        conn = ConnectDB_RUN()
        cursor = conn.cursor()

        # Build qualified identifier
        proc_ref = f'"{schema}"."{procedure_name}"'

        if params:
            placeholders = ", ".join(["%s"] * len(params))
            sql_call = f"CALL {proc_ref}({placeholders})"
        else:
            sql_call = f'CALL {proc_ref}()'

        cursor.execute(sql_call, params or [])
        conn.commit()

        print(f"[SP] Successfully called {proc_ref}()")

    except Exception as e:
        # If CALL fails (e.g., it's a FUNCTION, not PROCEDURE), fall back to SELECT
        if "cannot be used in CALL" in str(e) or "undefined_function" in str(e):
            try:
                conn.rollback()
                print(f"[SP] CALL failed, trying SELECT (is it a FUNCTION?)")

                if params:
                    placeholders = ", ".join(["%s"] * len(params))
                    sql_fallback = f"SELECT {proc_ref}({placeholders})"
                else:
                    sql_fallback = f'SELECT {proc_ref}()'

                cursor.execute(sql_fallback, params or [])
                conn.commit()
                print(f"[SP] Successfully called {proc_ref}() via SELECT")
            except Exception as e2:
                print(f"[SP] Fallback SELECT also failed: {e2}")
                raise e2
        else:
            raise e

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()