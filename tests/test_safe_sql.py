"""These need the database: docker compose up -d --wait, then load.py."""
import csv
import os

import psycopg
import pytest

import clean
import safe_sql
from load import TABLES


@pytest.mark.parametrize("table", TABLES)
def test_every_clean_row_is_in_the_database(table):
    with open(clean.CLEAN / f"{table}.csv", encoding="utf-8", newline="") as file:
        expected = sum(1 for _ in csv.DictReader(file))
    with psycopg.connect(os.environ["READER_DATABASE_URL"]) as connection:
        assert connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == expected


# ---------- the wrapper refuses anything but one SELECT ----------

@pytest.mark.parametrize("sql", [
    "DELETE FROM crashes",
    "DROP TABLE crashes",
    "UPDATE crashes SET company = 'x'",
    "WITH gone AS (DELETE FROM crashes RETURNING *) SELECT * FROM gone",
    "SELECT 1 FROM crashes; DROP TABLE crashes",
    "SELECT 1 FROM crashes) AS a; DELETE FROM crashes; --",
    "SELECT report_id FROM crashes) AS answer --",
    "SELECT report_id FROM crashes /*",
    "SELECT report_id INTO copied FROM crashes",
    "COPY crashes TO '/tmp/out.csv'",
    "SELECT pg_read_file('/etc/passwd') FROM crashes",
    "SELECT rolpassword FROM pg_authid, crashes",
    "SELECT nothing FROM crashes",
    "SELECT 'crashes', usename FROM pg_stat_activity",
    "SELECT 'crashes', table_name FROM information_schema.tables",
    "SELECT body FROM documents, crashes",
    "SELECT $$crashes$$",
    "SELECT 'crashes'",
    "SELECT lo_from_bytea(0, 'x') FROM crashes",
    "SELECT 1",
    "",
])
def test_unsafe_or_invalid_sql_is_refused(sql):
    with pytest.raises(safe_sql.QueryRefused):
        safe_sql.run(sql)


def test_slow_query_is_stopped(monkeypatch):
    monkeypatch.setattr(safe_sql, "TIMEOUT_MS", 300)
    with pytest.raises(safe_sql.QueryRefused, match="longer than"):
        safe_sql.run("SELECT count(*) FROM disengagements a, disengagements b WHERE a.description < b.description")


def test_row_limit_applies_even_with_a_trailing_comment():
    result = safe_sql.run("SELECT report_id FROM crashes -- all of them")
    assert len(result["rows"]) == safe_sql.ROW_LIMIT and result["truncated"]


# ---------- the database user is safe even without the wrapper ----------

@pytest.mark.parametrize("sql", [
    "DELETE FROM crashes", "CREATE TABLE extra (a int)", "CREATE TEMP TABLE extra (a int)", "DROP TABLE crashes"])
def test_reader_cannot_write_even_after_turning_read_only_off(sql):
    with psycopg.connect(os.environ["READER_DATABASE_URL"], autocommit=True) as connection:
        connection.execute("SET default_transaction_read_only = off")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(sql)


# ---------- sources and warnings ----------

def test_each_source_gets_its_own_label():
    assert safe_sql.run("SELECT count(*) FROM crashes")["sources"] == ["Crash report (NHTSA)"]
    assert safe_sql.run("SELECT complaint_id FROM complaints")["sources"] == ["Owner complaint (NHTSA, unverified)"]
    assert safe_sql.run("SELECT recall_id FROM recalls")["sources"] == ["Recall (NHTSA)"]
    assert safe_sql.run("SELECT sum(miles) FROM mileage")["sources"] == ["Disengagement report (California DMV)"]


def test_quoted_words_do_not_change_the_source_label():
    result = safe_sql.run("SELECT report_id FROM crashes WHERE narrative ILIKE '%driver''s complaints about recalls%'")
    assert result["sources"] == ["Crash report (NHTSA)"]


def test_crash_counts_carry_the_miles_warning():
    result = safe_sql.run("SELECT company, count(*) FROM crashes GROUP BY company ORDER BY 2 DESC")
    assert safe_sql.NO_MILES in result["warnings"]


def test_complaints_next_to_crashes_are_never_presented_as_the_same_event():
    result = safe_sql.run("""SELECT c.report_id, o.complaint_id FROM crashes c JOIN complaints o
        ON o.make = c.nhtsa_make AND o.model = c.nhtsa_model AND o.model_year = c.model_year LIMIT 5""")
    assert len(result["sources"]) == 2
    assert {safe_sql.UNVERIFIED, safe_sql.NOT_SAME_EVENT} <= set(result["warnings"])


@pytest.mark.parametrize("sql", [
    "SELECT model, count(*) FROM complaints GROUP BY model ORDER BY 2 DESC",
    "SELECT make AS m, count(*) FROM complaints GROUP BY 1",
    "SELECT count(*) FROM complaints GROUP BY model",
    "SELECT DISTINCT model, (SELECT count(*) FROM complaints b WHERE b.model = a.model) FROM complaints a",
    "SELECT 'Y', count(*) FROM complaints WHERE model = 'MODEL Y' UNION ALL SELECT '3', count(*) FROM complaints WHERE model = 'MODEL 3'",
    "SELECT company, count(*) FROM recalls GROUP BY company",
])
def test_ranking_by_complaints_or_recalls_is_refused(sql):
    with pytest.raises(safe_sql.QueryRefused, match="cannot be compared"):
        safe_sql.run(sql)


def test_counting_complaints_for_one_vehicle_is_allowed():
    result = safe_sql.run("""SELECT extract(year FROM received_date) AS year, count(*) AS complaints FROM complaints
        WHERE make = 'TESLA' AND model = 'MODEL Y' GROUP BY 1 ORDER BY 1""")
    assert result["rows"]


def test_waymo_crashes_reach_waymo_recalls_by_company():
    result = safe_sql.run("SELECT count(DISTINCT r.recall_id) FROM recalls r JOIN crashes c USING (company) WHERE company = 'Waymo'")
    assert result["rows"][0][0] == 8
