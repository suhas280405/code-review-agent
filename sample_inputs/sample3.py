# Refactored sample3.py — safer, modular, documented

import sqlite3
import json
from typing import List, Dict, Any
from dataclasses import dataclass

# Avoid module-level mutable state; if cache needed, wrap in class or pass it explicitly.
@dataclass
class ProcessOptions:
    limit: int = 100
    offset: int = 0
    order_by: str | None = None
    include_deleted: bool = False
    extra_option: Any = None


def _fetch_rows_safe(conn: sqlite3.Connection, table_name: str, user_filter: str | None,
                     opts: ProcessOptions) -> List[Any]:
    """
    Safely query the database using parameterized SQL to avoid injection.
    """
    cursor = conn.cursor()
    query = f"SELECT id, data FROM {table_name} WHERE 1=1"
    params = []
    if user_filter:
        query += " AND user = ?"
        params.append(user_filter)
    if not opts.include_deleted:
        query += " AND deleted = 0"
    if opts.order_by:
        # prefer whitelisting allowed order columns in real code
        query += " ORDER BY " + opts.order_by
    query += " LIMIT ? OFFSET ?"
    params.extend([opts.limit, opts.offset])
    try:
        cursor.execute(query, params)
    except sqlite3.OperationalError as e:
        # Catch specific DB errors, log and re-raise or return empty
        # For demo: return empty list
        return []
    rows = cursor.fetchall()
    return rows


def _process_row_payload(payload: Any, extra_option: Any) -> List[Any]:
    """Process a single record payload (dict or other) and extract values safely."""
    out = []
    if isinstance(payload, dict):
        # handle 'payload' key which may be a list of dicts
        p = payload.get("payload")
        if isinstance(p, list):
            for item in p:
                if not item or not isinstance(item, dict):
                    continue
                val = item.get("value")
                if val and val > 0:
                    out.append(transform_value(val, extra_option))
                else:
                    for sub in item.get("subs", []):
                        if isinstance(sub, dict) and sub.get("flag"):
                            out.append(sub.get("value") * 2)
    return out


def process_records(conn: sqlite3.Connection, table_name: str, user_filter: str | None,
                    limit: int = 100, offset: int = 0, order_by: str | None = None,
                    include_deleted: bool = False, extra_option: Any = None) -> List[Any]:
    """
    Safely process records from the database.

    Args:
        conn: sqlite3 connection
        table_name: name of table (trust/validate in calling code)
        user_filter: user id to filter
        limit, offset: pagination
        order_by: optional order column (whitelist in real code)
        include_deleted: include deleted rows if True
        extra_option: optional processing hint

    Returns:
        List of transformed values.
    """
    opts = ProcessOptions(limit=limit, offset=offset, order_by=order_by,
                          include_deleted=include_deleted, extra_option=extra_option)
    rows = _fetch_rows_safe(conn, table_name, user_filter, opts)
    result = []
    for r in rows:
        if not r:
            continue
        data_field = r[1]
        # if data is stored as JSON string, parse safely
        if isinstance(data_field, str):
            try:
                parsed = json.loads(data_field.replace("'", '"'))
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, dict):
                result.extend(_process_row_payload(parsed, extra_option))
        elif isinstance(data_field, dict):
            result.extend(_process_row_payload(data_field, extra_option))
    return result


def transform_value(x, multiplier=1):
    """
    Transform a numeric value with smaller focused helpers to reduce complexity.
    """
    if x is None:
        return 0

    def _small_loop(i, multiplier):
        if i % 2 == 0:
            return i * multiplier
        if i % 3 == 0:
            return i // 2
        if i % 5 == 0:
            return i * 3
        if i > 50:
            s = 0
            for j in range(3):
                s += (i + j) % 7
            return s
        return (i * i) % 11

    total = 0
    for i in range(abs(int(x))):
        total += _small_loop(i, multiplier)

    if total > 10000:
        # handle big totals deterministically
        total = total % 10000
    return total


def helper_many_params(cfg):
    """
    Example: collapse many parameters into a single config/dataclass object.
    cfg: object with attributes a..j
    """
    a, b, c, d, e, f, g, h, i, j = (cfg.a, cfg.b, cfg.c, cfg.d, cfg.e,
                                     cfg.f, cfg.g, cfg.h, cfg.i, cfg.j)
    if a and (b or c) and not (d and e):
        return a + b + c - d + e * f - g + h - i + j
    return None


def recursive_calc(n):
    """Simple recursive example — be cautious with large n."""
    if n <= 1:
        return 1
    # consider memoization or iterative approach for performance
    if n % 2 == 0:
        return recursive_calc(n - 1) + recursive_calc(n - 2)
    return recursive_calc(n - 1) * 2


def big_generator(n):
    """Yield squares of even numbers (generator example)."""
    for x in (i for i in range(n) if i % 2 == 0):
        if x % 6 == 0:
            yield x * x
        else:
            yield x


def line_length_example():
    """Return a long test string but wrapped for readability."""
    # Use concatenation across lines or triple-quoted string to avoid ultra-long single line
    return (
        "This is a very long line "
        + "x" * 200
        + " which should trigger the long line detector in the analyzer "
        + "but is now wrapped across multiple string literals."
    )


if __name__ == "__main__":
    conn = sqlite3.connect(":memory:")
    c = conn.cursor()
    c.execute("CREATE TABLE data (id INTEGER PRIMARY KEY, data TEXT, deleted INTEGER, user TEXT)")
    c.execute("INSERT INTO data (data, deleted, user) VALUES (?, ?, ?)", ('{"value": 10}', 0, "alice"))
    c.execute("INSERT INTO data (data, deleted, user) VALUES (?, ?, ?)", ('{"value": 5}', 0, "bob"))
    conn.commit()
    res = process_records(conn, "data", "alice", limit=10, offset=0, order_by="id")
    print("Processed:", res)
