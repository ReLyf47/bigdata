"""Load unchanged source values, then run the independent SQLite transformation."""

import csv
import json
import sqlite3
from pathlib import Path


TRANSFORM_SQL = Path(__file__).with_name("elt_transform.sql")


def load_raw(conn, csv_path, json_path):
    with csv_path.open(encoding="utf-8", newline="") as source:
        rows = csv.reader(source, strict=True)
        columns = next(rows)
        quoted_columns = ['"' + name.replace('"', '""') + '"' for name in columns]
        fields = ", ".join(f"{name} TEXT NOT NULL" for name in quoted_columns)
        conn.execute(f"CREATE TABLE raw_accidents (raw_row INTEGER PRIMARY KEY, {fields})")
        placeholders = ", ".join("?" for _ in columns)
        inserted = conn.executemany(
            f"INSERT INTO raw_accidents ({', '.join(quoted_columns)}) VALUES ({placeholders})",
            rows,
        ).rowcount

    payload = json_path.read_bytes().decode("utf-8")
    conn.execute("""CREATE TABLE raw_nhtsa (
        payload TEXT NOT NULL CHECK (json_type(payload, '$.Results') IS 'array')
    )""")
    conn.execute("INSERT INTO raw_nhtsa VALUES (?)", (payload,))
    nhtsa_rows = conn.execute("SELECT json_array_length(payload, '$.Results') FROM raw_nhtsa").fetchone()[0]
    nhtsa_columns = [
        row[0] for row in conn.execute("""
            SELECT DISTINCT field.key
            FROM raw_nhtsa, json_each(payload, '$.Results') AS record, json_each(record.value) AS field
            ORDER BY field.key
        """)
    ]
    return {
        "accidents": {
            "table": "raw_accidents", "format": "CSV", "rows": inserted, "stored_rows": inserted,
            "columns": columns, "columns_count": len(columns), "size_bytes": csv_path.stat().st_size,
        },
        "nhtsa": {
            "table": "raw_nhtsa", "format": "JSON", "rows": nhtsa_rows, "stored_rows": 1,
            "columns": nhtsa_columns, "columns_count": len(nhtsa_columns), "size_bytes": json_path.stat().st_size,
        },
    }


def transform(conn):
    audit = None
    statement = ""
    for line in TRANSFORM_SQL.read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if not sqlite3.complete_statement(statement):
            continue
        result = conn.execute(statement)
        if result.description is not None:
            audit = json.loads(result.fetchone()[0])
        statement = ""
    if statement.strip() or audit is None:
        raise RuntimeError("Skrip SQL ELT tidak selesai atau tidak menghasilkan audit")
    return audit
