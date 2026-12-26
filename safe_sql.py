"""Run one read-only query and return its rows with the SQL, sources and warnings that must be shown with them.

Safety comes from layers, strongest first: a database user that can only SELECT, a read-only transaction,
a 5 second limit, a row limit, and wrapping the query so that only a single SELECT is valid.
"""
import os
import re

import psycopg

ROW_LIMIT = 200
TIMEOUT_MS = 5000

SOURCES = {
    "crashes": "Crash report (NHTSA)",
    "complaints": "Owner complaint (NHTSA, unverified)",
    "recalls": "Recall (NHTSA)",
    "recall_vehicles": "Recall (NHTSA)",
    "disengagements": "Disengagement report (California DMV)",
    "mileage": "Disengagement report (California DMV)",
}
NO_MILES = "These are counts, not rates. NHTSA publishes no miles driven, so they cannot show which company or car is safer."
UNVERIFIED = "Owner complaints are unverified statements. Popular models get more of them."
NOT_SAME_EVENT = "Complaints and crashes are matched by vehicle model only. A complaint does not explain any crash."
RECALL_LINK = "A recall covering the same model or company does not mean it caused a crash."
DMV_LIMITS = ("DMV data covers California testing only, report years 2020 to 2024. "
              "The DMV says these reports are not meant for comparing companies.")

# Postgres's own tables and the search tables (search.py labels those), plus quoting styles that could hide a name from the checks below.
OFF_LIMITS = re.compile(r"\bpg_\w+|\b(?:information_schema|documents|word_counts|embeddings)\b|\$\w*\$|\bU&", re.I)
COUNTING = re.compile(r"\b(count|sum|rank|dense_rank|row_number)\s*\(", re.I)
WHO = re.compile(r"\b(make|model|company|nhtsa_make|nhtsa_model)\b", re.I)


class QueryRefused(Exception):
    """The query is not allowed or failed. The message is safe to show and tells the caller what to change."""


def without_text(sql):
    """The query with quoted text emptied, so the word 'crashes' in quotes does not count as reading crashes."""
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def tables_used(sql):
    return [table for table in SOURCES if re.search(rf"\b{table}\b", sql, re.I)]


def ranks_vehicles(sql):
    """True when complaint or recall totals would be listed side by side for several makes, models or companies.

    shortcut: this reads the SQL text, so an unusual query could slip past. The agent's prompt and the
    evals must also cover it in stages 4 and 5.
    """
    if not COUNTING.search(sql):
        return False
    selected = re.findall(r"\bselect\b(.*?)\bfrom\b", sql, re.I | re.S)
    grouped = re.findall(r"\bgroup\s+by\b(.*?)(?:\bhaving\b|\border\b|\blimit\b|\)|$)", sql, re.I | re.S)
    return any(WHO.search(part) for part in selected + grouped) or bool(re.search(r"\bunion\b", sql, re.I))


def warnings_for(tables):
    used, notes = set(tables), []
    if "crashes" in used:
        notes.append(NO_MILES)
    if "complaints" in used:
        notes.append(UNVERIFIED)
    if {"complaints", "crashes"} <= used:
        notes.append(NOT_SAME_EVENT)
    if used & {"recalls", "recall_vehicles"}:
        notes.append(RECALL_LINK)
    if used & {"disengagements", "mileage"}:
        notes.append(DMV_LIMITS)
    return notes


def run(sql):
    sql = sql.strip().rstrip(";").strip()
    names = without_text(sql)
    if OFF_LIMITS.search(names):
        raise QueryRefused("Only the report tables can be read, not search or Postgres system tables.")
    tables = tables_used(names)
    if not tables:
        raise QueryRefused(f"The query must read at least one of: {', '.join(SOURCES)}.")
    if {"complaints", "recalls", "recall_vehicles"} & set(tables) and ranks_vehicles(names):
        raise QueryRefused("Complaint and recall counts cannot be compared across makes, models or companies. "
                           "Filter to one vehicle in WHERE and leave its name out of SELECT and GROUP BY.")
    # The line breaks stop a trailing "--" comment from hiding the limit.
    limited = f"SELECT * FROM (\n{sql}\n) AS answer LIMIT {ROW_LIMIT + 1}"
    try:
        # A new connection each time, so one query cannot change settings for the next.
        with psycopg.connect(os.environ["READER_DATABASE_URL"], connect_timeout=10,
                             options=f"-c statement_timeout={TIMEOUT_MS} -c default_transaction_read_only=on") as connection:
            cursor = connection.execute(limited, prepare=True)  # a prepared query can hold only one statement
            columns = [column.name for column in cursor.description]
            rows = cursor.fetchall()
    except psycopg.OperationalError as error:
        if isinstance(error, psycopg.errors.QueryCanceled):
            raise QueryRefused(f"The query took longer than {TIMEOUT_MS // 1000} seconds.") from error
        raise
    except psycopg.Error as error:
        raise QueryRefused(f"Postgres rejected the query: {error.diag.message_primary or error}") from error
    return {
        "sql": sql,
        "columns": columns,
        "rows": rows[:ROW_LIMIT],
        "truncated": len(rows) > ROW_LIMIT,
        "sources": sorted({SOURCES[table] for table in tables}),
        "warnings": warnings_for(tables),
    }
