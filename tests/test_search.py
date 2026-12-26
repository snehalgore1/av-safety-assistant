"""The first tests use a fake network. The rest need the database with vectors, and saved query vectors."""
import io
import json
import os
import urllib.error

import psycopg
import pytest

import embeddings
import safe_sql
from search import search


def failure(code, body=b"busy", headers=None):
    return urllib.error.HTTPError("https://example.com", code, "error", headers or {}, io.BytesIO(body))


def fake_network(monkeypatch, *replies):
    """Each call takes the next reply. Returns the list of waits, without really waiting."""
    replies, waits = iter(replies), []

    def urlopen(request, timeout):
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())
    monkeypatch.setattr(embeddings.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(embeddings.time, "sleep", waits.append)
    return waits


def test_rate_limit_waits_as_told_then_succeeds(monkeypatch):
    waits = fake_network(monkeypatch, failure(429, headers={"Retry-After": "7"}), failure(503), {"ok": True})
    assert embeddings.post("https://example.com", "token", {}) == {"ok": True}
    assert waits == [7, 2]


def test_daily_limit_stops_at_once_with_a_clear_message(monkeypatch):
    waits = fake_network(monkeypatch, failure(429, b"you have used up your daily free allocation"))
    with pytest.raises(embeddings.FreeLimitReached, match="tomorrow"):
        embeddings.post("https://example.com", "token", {})
    assert waits == []


def test_a_bad_request_is_not_repeated(monkeypatch):
    waits = fake_network(monkeypatch, failure(400, b"bad input"))
    with pytest.raises(RuntimeError, match="bad input"):
        embeddings.post("https://example.com", "token", {})
    assert waits == []


def test_a_question_is_only_embedded_once(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(embeddings, "CACHE", tmp_path)
    monkeypatch.setattr(embeddings, "embed", lambda texts: calls.append(texts) or [[0.5, 0.25]])
    assert embeddings.embed_query("a question") == embeddings.embed_query("a question") == [0.5, 0.25]
    assert len(calls) == 1
    assert not any("a question" in path.read_text() for path in tmp_path.iterdir())


# ---------- real data ----------

def rows(sql):
    with psycopg.connect(os.environ["READER_DATABASE_URL"]) as connection:
        return connection.execute(sql).fetchall()


def test_every_document_has_a_vector_and_every_report_is_covered():
    assert rows("""SELECT count(*) FROM documents d WHERE NOT EXISTS
        (SELECT 1 FROM embeddings e WHERE e.text_hash = d.text_hash)""") == [(0,)]
    assert rows("SELECT sum(report_count) FROM documents WHERE source = 'disengagements'") == [(53086,)]
    assert rows("""SELECT count(*) FROM documents JOIN crashes ON doc_id = report_id
        WHERE narrative_status NOT IN ('readable', 'partial')""") == [(0,)]


@pytest.mark.parametrize("mode", ["hybrid", "vector"])
def test_finds_the_known_flooded_road_recall(mode):
    found = search("robotaxi drives into standing water", mode=mode)["results"]
    assert "26E026000" in [row["doc_id"] for row in found]


def test_source_filter_labels_and_warnings():
    answer = search("sudden braking for no reason", sources=["complaints"])
    assert {row["source_label"] for row in answer["results"]} == {"Owner complaint (NHTSA, unverified)"}
    assert safe_sql.UNVERIFIED in answer["warnings"]


@pytest.mark.parametrize("question", ["", "the of and", "'; DROP TABLE crashes; --", "a & | ! <-> b:*"])
def test_odd_questions_do_not_break_keyword_search(question):
    assert isinstance(search(question, mode="keyword")["results"], list)


def test_unknown_source_is_refused():
    with pytest.raises(ValueError):
        search("anything", sources=["news"])
