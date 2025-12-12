# Complex test file for Code-Review Mini-Agent (sample3.py)

import sqlite3, os, sys  # multiple imports in one line (style)
from typing import List

# Global mutable default (bad practice)
CACHE = {}

def process_records(conn, table_name, user_filter, limit=100, offset=0, order_by=None, include_deleted=False, extra_option=None):
    # TODO: optimize queries and sanitize inputs
    cursor = conn.cursor()
    # Danger: SQL built via string concatenation (SQL injection risk)
    query = "SELECT id, data FROM " + table_name + " WHERE 1=1"
    if user_filter:
        query += " AND user = '%s'" % user_filter
    if not include_deleted:
        query += " AND deleted = 0"
    if order_by:
        query += " ORDER BY " + order_by  # possible injection
    query += " LIMIT %d OFFSET %d" % (limit, offset)
    try:
        cursor.execute(query)
    except Exception:
        # broad except hides errors
        return []
    rows = cursor.fetchall()
    result = []
    for r in rows:
        # deep nesting example
        if r:
            if isinstance(r[1], dict):
                if 'payload' in r[1]:
                    p = r[1]['payload']
                    for item in p:
                        if item and isinstance(item, dict):
                            val = item.get('value')
                            if val and val > 0:
                                result.append(transform_value(val, extra_option))
                            else:
                                for sub in item.get('subs', []):
                                    if sub.get('flag'):
                                        result.append(sub.get('value') * 2)
            else:
                # fallback parsing (fragile)
                try:
                    data = eval(r[1])  # SECURITY: unsafe eval
                    if isinstance(data, dict):
                        result.append(data.get('value'))
                except Exception:
                    pass
    return result


def transform_value(x, multiplier=1):
    # long function with nested logic and many branches
    if x is None:
        return 0
    total = 0
    for i in range(abs(int(x))):
        if i % 2 == 0:
            total += i * multiplier
        elif i % 3 == 0:
            total += i // 2
        elif i % 5 == 0:
            total += i * 3
        else:
            if i > 50:
                for j in range(3):
                    total += (i + j) % 7
            else:
                total += (i * i) % 11
    if total > 10000:
        # FIXME: handle big totals better (temporary threshold)
        total = total % 10000
    return total


def helper_many_params(a, b, c, d, e, f, g, h, i, j):
    # no docstring, too many parameters
    if a and (b or c) and not (d and e):
        return a + b + c - d + e * f - g + h - i + j
    return None


def recursive_calc(n):
    # recursive function that could cause deep call stacks
    if n <= 1:
        return 1
    if n % 2 == 0:
        return recursive_calc(n - 1) + recursive_calc(n - 2)
    else:
        return recursive_calc(n - 1) * 2


# generator and comprehension complexity
def big_generator(n):
    for x in (i for i in range(n) if i % 2 == 0):
        if x % 6 == 0:
            yield x * x
        else:
            yield x

# long line (should trigger long_line detection)
def line_length_example():
    return "This is a very long line " + "x" * 200 + " which should trigger the long line detector in the analyzer because it exceeds typical 120 character limits."

# mixing concerns - file-level script code (not a function)
if __name__ == "__main__":
    # simulate DB creation
    conn = sqlite3.connect(":memory:")
    c = conn.cursor()
    c.execute("CREATE TABLE data (id INTEGER PRIMARY KEY, data TEXT, deleted INTEGER, user TEXT)")
    # Insert dummy rows (strings that look like dicts)
    c.execute("INSERT INTO data (data, deleted, user) VALUES (?, ?, ?)", ("{'value': 10}", 0, "alice"))
    c.execute("INSERT INTO data (data, deleted, user) VALUES (?, ?, ?)", ("{'value': 5}", 0, "bob"))
    conn.commit()
    res = process_records(conn, "data", "alice", limit=10, offset=0, order_by="id")
    print('Processed:', res)
