from datetime import datetime, date
from typing import Dict, Any, List, Union, Optional, Tuple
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


def InsertIntoTable(
        data: dict,
        conflict_column: str = None,
        update_columns: list = None  # List of columns to update on conflict
) -> None:
    """
    Inserts batch or single-row data into a PostgreSQL table using fast and safe batched inserts.

    Supports:
      - Single or batch inserts
      - Conflict handling: ON CONFLICT (col) DO NOTHING
      - Upserts: ON CONFLICT (col) DO UPDATE SET col = EXCLUDED.col, ...

    Args:
        data (dict): Must contain:
            - 'table': str
            - 'columns': List[str]  # column names
            - 'values': List[List] or List[tuple]  # row-wise data
        conflict_column (str): Column to check for conflict (e.g., primary key)
        update_columns (list): Optional. If provided, performs UPSERT (DO UPDATE).
                               If None, uses DO NOTHING.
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

        # Add ON CONFLICT clause if conflict_column is specified
        if conflict_column:
            if update_columns:
                # Build: DO UPDATE SET col = EXCLUDED.col
                set_parts = [
                    sql.SQL("{col} = EXCLUDED.{col}").format(col=sql.Identifier(col))
                    for col in update_columns if col in data["columns"]
                ]
                if not set_parts:
                    raise ValueError("No valid update_columns match the input columns.")

                insert_query += sql.SQL(" ON CONFLICT ({conflict_col}) DO UPDATE SET ").format(
                    conflict_col=sql.Identifier(conflict_column)
                ) + sql.SQL(", ").join(set_parts)

            else:
                # Default: DO NOTHING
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
        search_query: Optional[Union[str, Tuple[str, str]]] = None,
        group_by: Optional[List[str]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        order_by: Optional[Dict[str, str]] = None
) -> List[Dict]:
    conn = ConnectDB_RUN()
    cursor = None
    try:
        cursor = conn.cursor()

        # ----------------------------------------------------------------------
        # 1. DEFAULT FILTERS: B_DEL = false
        # ----------------------------------------------------------------------
        if filters is None:
            filters = {}
        for table in tables:
            alias = table[0].upper()
            key = f'{alias}."B_DEL"'
            if key not in filters:
                filters[key] = False

        # ----------------------------------------------------------------------
        # 2. BUILD SELECT CLAUSE
        # ----------------------------------------------------------------------
        if columns is None:
            select_clause = "*"
        else:
            select_parts = []
            for col in columns:
                if " AS " in col:
                    last_as = col.rfind(" AS ")
                    expr = col[:last_as].strip()
                    alias = col[last_as + 4:].strip()
                    if len(alias) > 2 and alias.startswith('"') and alias.endswith('"'):
                        alias = alias[1:-1]
                    select_parts.append(f'{expr} AS "{alias}"')
                else:
                    select_parts.append(col)
            select_clause = ", ".join(select_parts)

        # ----------------------------------------------------------------------
        # 3. BUILD FROM & JOIN CLAUSE
        # ----------------------------------------------------------------------
        if len(tables) == 1:
            alias = tables[0][0].upper()
            from_clause = f'"{tables[0]}" AS {alias}'
        else:
            if not join_column:
                raise ValueError("join_column required for multiple tables")
            aliases = [t[0].upper() for t in tables]
            from_clause_parts = [f'"{table}" AS {alias}' for table, alias in zip(tables, aliases)]
            from_clause = " INNER JOIN ".join(from_clause_parts)
            from_clause += f' ON {aliases[0]}."{join_column}" = {aliases[1]}."{join_column}"'

            base_columns = []
            for c in columns:
                base = c.split(" AS ")[0].strip().strip('"') if " AS " in c else c.strip().strip('"')
                base_columns.append(base)
            if join_column not in base_columns:
                primary_alias = aliases[0]
                select_clause = f'{primary_alias}."{join_column}", {select_clause}'

        # ----------------------------------------------------------------------
        # 4. BUILD WHERE CLAUSE
        # ----------------------------------------------------------------------
        where_parts = []
        params = []

        # Handle search_query: (mode, expr)
        if search_query:
            if isinstance(search_query, tuple):
                mode, expr = search_query
                if mode == "raw":
                    # For full search: inject via to_tsquery('english', %s)
                    from_clause += ", to_tsquery('english', %s) AS query"
                    params.append(expr)
                elif mode == "param":
                    # For live search: also use to_tsquery
                    from_clause += ", to_tsquery('english', %s) AS query"
                    params.append(expr)
            else:
                # Fallback
                from_clause += ", to_tsquery('english', %s) AS query"
                params.append(search_query)

            where_parts.append('"TSV_SEARCH" @@ query')

        for key, value in filters.items():
            if key == "SPATIAL_BBOX":
                if isinstance(value, (list, tuple)) and len(value) == 4:
                    x1, y1, x2, y2 = map(float, value)
                    where_parts.append('P."P_COORD" <@ box(point(%s, %s), point(%s, %s))')
                    params.extend([x1, y1, x2, y2])
                continue

            if key.startswith("__raw__"):
                where_parts.append(value)
                continue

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

        where_clause = " AND ".join(where_parts) if where_parts else None

        # ----------------------------------------------------------------------
        # 5. GROUP BY, ORDER BY, LIMIT
        # ----------------------------------------------------------------------
        group_clause = ""
        if group_by:
            group_parts = []
            for col in group_by:
                if '.' in col or '"' in col or '[' in col:
                    group_parts.append(f'({col})')
                else:
                    group_parts.append(f'"{col}"')
            group_clause = " GROUP BY " + ", ".join(group_parts)

        order_clause = ""
        if order_by:
            order_parts = []
            for col, direction in order_by.items():
                if '.' in col or '"' in col:
                    order_parts.append(f'({col}) {direction.upper()}')
                else:
                    order_parts.append(f'"{col}" {direction.upper()}')
            order_clause = " ORDER BY " + ", ".join(order_parts)

        limit_clause = ""
        if limit is not None:
            limit_clause = f" LIMIT {limit}"
            if offset is not None:
                limit_clause += f" OFFSET {offset}"

        # ----------------------------------------------------------------------
        # 8. FINAL QUERY
        # ----------------------------------------------------------------------
        query = f"SELECT {select_clause} FROM {from_clause}"
        if where_clause:
            query += f" WHERE {where_clause}"
        if group_clause:
            query += group_clause
        query += order_clause + limit_clause

        # ----------------------------------------------------------------------
        # 9. EXECUTE
        # ----------------------------------------------------------------------
        print("\n🔧 FINAL QUERY:")
        print(query)
        print("🔑 PARAMS:", params)

        cursor.execute(query, params)

        column_names = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()

        result = []
        for row in rows:
            row_dict = {}
            for i, col_name in enumerate(column_names):
                value = row[i]
                if col_name.startswith("V_") and isinstance(value, str):
                    try:
                        cleaned = value.strip("[]")
                        value = [float(x.strip()) for x in cleaned.split(",")] if cleaned else []
                    except Exception:
                        value = []
                elif col_name.startswith("P_") and isinstance(value, str):
                    try:
                        cleaned = value.strip("()")
                        coords = [float(x.strip()) for x in cleaned.split(",")]
                        value = tuple(coords) if len(coords) == 2 else None
                    except Exception:
                        value = None
                elif isinstance(value, (list, tuple)) and not isinstance(value, str):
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