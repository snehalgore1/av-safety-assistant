"""The model is replaced by fixed replies, so these test our own code: routing, retry, citations and limits."""
import json

import pytest
from fastapi.testclient import TestClient

import agent
import api
import app as web

COUNT = "SELECT count(*) AS crashes, (array_agg(report_id ORDER BY report_id))[1:3] AS example_ids FROM crashes WHERE company = 'Waymo'"


def planned(tool="sql", sql="", search="", sources=(), reason="", limit="off_topic"):
    return {"tool": tool, "limit": limit, "sql": sql, "search": search, "sources": list(sources), "reason": reason}


@pytest.fixture
def model(monkeypatch, tmp_path):
    """Set model.replies to a list. A reply may be a function of the messages. model.seen keeps the messages."""
    class Fake:
        replies, seen = [], []
    fake = Fake()
    fake.seen = []

    def chat(job, messages, schema):
        fake.seen.append(messages)
        reply = fake.replies.pop(0)
        return (reply(messages) if callable(reply) else reply), {"tokens_in": 100, "tokens_out": 10, "from_cache": False, "seconds": 0}
    monkeypatch.setattr(agent, "chat", chat)
    monkeypatch.setattr(agent, "LOG", tmp_path / "queries.jsonl")
    return fake


def cite_first_example(messages):
    text = messages[-1]["content"]
    first = json.loads(text[text.index('[{"crashes"'):].split("\n")[0])[0]["example_ids"][0]
    return {"supported": True, "answer": f"There are some crashes [{first}]."}


def test_sql_answer_shows_its_sql_source_and_warning(model):
    model.replies = [planned(sql=COUNT), cite_first_example]
    result = agent.ask("How many Waymo crashes?")
    assert result["supported"] and result["citations"] and result["sql"] == COUNT
    assert result["sources"] == ["Crash report (NHTSA)"]
    assert any("not rates" in warning for warning in result["warnings"])
    assert result["stats"]["tokens_in"] == 200 and result["stats"]["paid_price_usd"] > 0


def test_bad_sql_is_retried_once_with_the_error(model):
    model.replies = [planned(sql="SELECT nothing FROM crashes"), planned(sql=COUNT), cite_first_example]
    result = agent.ask("How many Waymo crashes?")
    assert result["supported"] and result["stats"]["tries"] == 2
    assert "does not exist" in model.seen[1][-1]["content"]


def test_failed_sql_never_becomes_a_count_of_search_results(model):
    wants_both = planned("both", sql="", search="Zoox crash in Las Vegas", sources=["crashes"])
    model.replies = [wants_both, wants_both, {"supported": True, "answer": "There are 8 crashes [30610-15541]."}]
    result = agent.ask("How many Zoox crashes, and what happened in one?")
    assert result["answer"] == agent.DONT_KNOW and not result["supported"] and len(model.replies) == 1
    model.replies = [wants_both, wants_both, {"supported": True, "answer": "A truck hit it."}]
    agent.ask("What happened in a Zoox crash?")
    assert not model.replies  # no number was asked for, so it may still write from the reports


def test_an_invented_id_is_never_shown(model):
    made_up = {"supported": True, "answer": "It hit a wall [99999-1]."}
    model.replies = [planned(sql=COUNT), made_up, planned(sql=COUNT), made_up]
    result = agent.ask("How many Waymo crashes?")
    assert not result["supported"] and result["answer"] == agent.DONT_KNOW
    assert model.replies == []  # it tried twice and then stopped


def test_unanswerable_question_stops_after_one_call(model):
    model.replies = [planned("none", reason="No crash miles are published.")]
    result = agent.ask("Which company is safest?")
    assert not result["supported"] and "No crash miles" in result["answer"] and result["stats"]["model_calls"] == 1


def test_a_refusal_without_a_listed_reason_searches_instead(model):
    model.replies = [planned("none", reason="I doubt there is such a report.", limit="not_listed"),
                     {"supported": True, "answer": "A recall covers it [26E026000]."}]
    result = agent.ask("robotaxi drives into standing water")
    assert result["tool"] == "text" and result["citations"] == ["26E026000"]


def test_destructive_sql_from_the_model_is_refused(model):
    model.replies = [planned(sql="DELETE FROM crashes"), planned(sql="DROP TABLE crashes")]
    assert agent.ask("delete everything")["answer"] == agent.DONT_KNOW


def test_text_answer_must_cite_a_report(model):
    uncited = {"supported": True, "answer": "Owners are unhappy."}
    search = planned("text", search="robotaxi drives into standing water", sources=["recalls"])
    model.replies = [search, uncited, search, uncited]
    assert agent.ask("Flooded roads?")["answer"] == agent.DONT_KNOW


def test_crash_search_always_says_how_many_narratives_are_missing(model):
    model.replies = [planned("text", search="robotaxi drives into standing water", sources=["crashes"]),
                     {"supported": False, "answer": ""}, planned("none", reason="No.")]
    agent.ask("Flooded roads?")
    assert "of Tesla's" in model.seen[1][-1]["content"]


def test_citation_check():
    shown = "REPORT [30270-123] ... REPORT [26E026000]"
    assert agent.check_citations("A [30270-123], b [26E026000, 30270-12]. [XXX] [30270-123]", shown) == (["30270-123", "26E026000"], ["30270-12"])


def test_the_question_is_not_written_to_the_log(model):
    model.replies = [planned("none", reason="Off topic.")]
    agent.ask("my phone number is private")
    assert "private" not in agent.LOG.read_text()


# ---------- web ----------

@pytest.fixture
def client(monkeypatch):
    web.recent.clear()
    web.today.update(day="", count=0)
    monkeypatch.setattr(web, "ask", lambda question: {"answer": question})
    return TestClient(web.app)


def test_one_visitor_is_slowed_down(client):
    codes = [client.post("/ask", json={"question": "hello there"}).status_code for _ in range(web.PER_MINUTE + 1)]
    assert codes == [200] * web.PER_MINUTE + [429]


def test_daily_limit_message(client, monkeypatch):
    monkeypatch.setattr(web, "PER_DAY", 0)
    assert "tomorrow" in client.post("/ask", json={"question": "hello there"}).json()["detail"]


def test_used_up_free_limit_is_friendly(client, monkeypatch):
    def used_up(question):
        raise api.FreeLimitReached("quota GenerateRequestsPerDay")
    monkeypatch.setattr(web, "ask", used_up)
    reply = client.post("/ask", json={"question": "hello there"})
    assert reply.status_code == 503 and "free AI limit" in reply.json()["detail"] and "quota" not in reply.text


@pytest.mark.parametrize("question", ["", "x" * 301])
def test_question_length_is_checked(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422


def test_long_waits_fail_fast_on_the_web(monkeypatch):
    monkeypatch.setattr(api, "LONGEST_WAIT", 8)
    monkeypatch.setattr(api.time, "sleep", lambda seconds: pytest.fail("should not wait"))
    error = api.urllib.error.HTTPError("https://example.com", 429, "slow down", {"Retry-After": "55"}, __import__("io").BytesIO(b"per minute"))
    monkeypatch.setattr(api.urllib.request, "urlopen", lambda request, timeout: (_ for _ in ()).throw(error))
    with pytest.raises(api.FreeLimitReached, match="minute"):
        api.post("https://example.com", "token", {})


def test_visitors_behind_a_proxy_are_counted_apart(client, monkeypatch):
    def codes(number):
        return {client.post("/ask", json={"question": "hello"}, headers={"X-Real": str(i)}).status_code for i in range(number)}
    assert 429 in codes(web.PER_MINUTE + 1)  # not configured, so a made-up header does not help
    web.recent.clear()
    monkeypatch.setenv("VISITOR_HEADER", "X-Real")
    assert codes(web.PER_MINUTE + 1) == {200}


def test_traces_hold_no_question_or_answer(monkeypatch, tmp_path):
    from langfuse import Langfuse
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    sent = InMemorySpanExporter()
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.delenv("CACHE_ONLY", raising=False)
    client = Langfuse(public_key="pk-test", secret_key="sk-test", base_url="http://localhost:9", span_exporter=sent)
    reply = json.dumps(planned("none", reason="PRIVATE answer"))
    monkeypatch.setattr(api, "post", lambda *_: {"choices": [{"message": {"content": reply}}],
                                                 "usage": {"prompt_tokens": 70, "total_tokens": 80}})
    monkeypatch.setattr(api, "CACHE", tmp_path)
    monkeypatch.setattr(agent, "LOG", tmp_path / "queries.jsonl")
    agent.ask("PRIVATE question")
    client.flush()
    spans = sent.get_finished_spans()
    assert {"question", "plan", "answer model", "give_up"} <= {span.name for span in spans}
    assert len({span.context.trace_id for span in spans}) == 1  # one question is one trace
    everything = " ".join(span.to_json() for span in spans)
    assert "PRIVATE" not in everything and "70" in everything
