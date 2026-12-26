"""Rebuild the database from data/clean and create the read-only user. All or nothing: a failure changes nothing."""
import os
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).parent
TABLES = ("crashes", "disengagements", "mileage", "complaints", "recalls", "recall_vehicles")
SEARCH_TABLES = ("documents", "word_counts", "embeddings")


def load_table(cursor, table):
    with open(ROOT / "data" / "clean" / f"{table}.csv", encoding="utf-8", newline="") as file:
        columns = file.readline().strip().split(",")
        copy = sql.SQL("COPY {} ({}) FROM STDIN (FORMAT csv)").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))
        with cursor.copy(copy) as target:
            while chunk := file.read(1 << 20):
                target.write(chunk)
    return cursor.rowcount


def create_reader(cursor, name, password):
    """A login that can only SELECT from our tables. The limits also apply if the app forgets to set them."""
    user = sql.Identifier(name)
    if not cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone():
        cursor.execute(sql.SQL("CREATE ROLE {} LOGIN").format(user))
    cursor.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(user, sql.Literal(password)))
    cursor.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(user))
    cursor.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '5s'").format(user))
    database = sql.Identifier(cursor.connection.info.dbname)
    cursor.execute(sql.SQL("REVOKE TEMPORARY ON DATABASE {} FROM PUBLIC").format(database))
    cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(user))
    cursor.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(sql.SQL(", ").join(map(sql.Identifier, TABLES + SEARCH_TABLES)), user))


def main():
    reader = conninfo_to_dict(os.environ["READER_DATABASE_URL"])
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection, connection.cursor() as cursor:
        cursor.execute((ROOT / "schema.sql").read_text())
        for table in TABLES:
            print(f"{load_table(cursor, table):>7,}  {table}")
        cursor.execute((ROOT / "documents.sql").read_text())
        found = cursor.execute("SELECT count(*) FROM documents").fetchone()[0]
        print(f"{found:>7,}  documents for search")
        create_reader(cursor, reader["user"], reader["password"])
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        connection.execute("ANALYZE")
        size = connection.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    print(f"database size: {size}")


if __name__ == "__main__":
    main()
