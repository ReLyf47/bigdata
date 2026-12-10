"""Create a read-only login for the Superset ETL and ELT warehouse views."""
import json
import os
import secrets
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, urlencode

from psycopg2 import sql
from psycopg2.extensions import parse_dsn

from production.postgres import connect


def main():
    target = Path(__file__).resolve().parents[1] / "runtime/dashboard_connection.json"
    role = "tubes_dashboard"
    password = None
    with closing(connect()) as conn, conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,))
        exists = cur.fetchone() is not None
        if exists and not target.exists():
            raise RuntimeError("Role already exists but its saved credential is missing")
        if not exists:
            password = secrets.token_urlsafe(32)
            cur.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(role)), (password,))
        cur.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(sql.Identifier(role)))
        for schema in ("tubes_etl", "tubes_elt"):
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(schema), sql.Identifier(role)))
            cur.execute(
                sql.SQL("GRANT SELECT ON {}.dashboard_accidents TO {}").format(
                    sql.Identifier(schema), sql.Identifier(role)
                )
            )
    if target.exists():
        print("Read-only dashboard grants verified")
        return
    config = parse_dsn(os.environ.get("TUBES_POSTGRES_DSN") or os.environ["SUPABASE_DB_URI"])
    username = role
    if ".pooler.supabase.com" in config["host"]:
        username += "." + config["user"].split(".", 1)[1]
    dsn = "postgresql+psycopg2://" + quote(username, safe="") + ":" + quote(password, safe="")
    dsn += "@" + config["host"] + ":" + config.get("port", "5432") + "/" + config["dbname"]
    dsn += "?" + urlencode({"sslmode": config.get("sslmode", "require")})
    target.parent.mkdir(parents=True, exist_ok=True)
    target.touch(mode=0o600)
    target.write_text(json.dumps({"dsn": dsn}))
    print("Read-only dashboard login ready")


if __name__ == "__main__":
    main()
