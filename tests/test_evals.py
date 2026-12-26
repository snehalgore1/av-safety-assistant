"""The scoring code decides every number we publish, so it is tested on answers with known marks."""
from collections import Counter
from decimal import Decimal

import pytest

from evals import ci, grade
from evals import run as evals


def result(**changes):
    return {"answer": "", "supported": True, "citations": [], "tool": "sql", "rows": [], "columns": [], "warnings": [], "reports": []} | changes


@pytest.mark.parametrize("text, value, found", [
    ("There were 1,021 crashes.", 1021, True),
    ("There were 1021 crashes.", 1021, True),
    ("There were 102 crashes.", 1021, False),
    ("See report [30270-28].", 28, False),           # digits in an ID are not an answer
    ("About 4,858,894 miles.", Decimal("4858893.5"), True),
    ("About 4,858,000 miles.", Decimal("4858893.5"), False),
    ("A rate of 0.006.", Decimal("0.006"), True),
    ("A rate of 0.06.", Decimal("0.006"), False),
    ("Tesla reported the most.", "Tesla, Inc.", True),
    ("There were 304.", 304, True),
])
def test_finding_a_value(text, value, found):
    assert evals.has_value(text, value) == found


def test_right_sql_but_wrong_sentence_is_split_correctly():
    marks = evals.score({"tools": ["sql"]}, result(rows=[[304, ["a-1"]]], answer="There were 300."), [304], set())
    assert marks["sql"] is True and marks["answer"] is False


def test_listing_the_records_counts_as_finding_the_total():
    rows = [[f"a-{n}", "text"] for n in range(17)]
    assert evals.score({"tools": ["sql"]}, result(rows=rows, answer="There were 17."), [17], set())["sql"] is True
    assert evals.score({"tools": ["sql"]}, result(rows=rows[:16], answer="There were 17."), [17], set())["sql"] is False


def test_refusing_an_answerable_question_is_wrong():
    marks = evals.score({"tools": ["sql"]}, result(supported=False, tool="none"), [304], set())
    assert (marks["tool"], marks["answer"], marks["knows_limits"]) == (False, False, False)


def test_trick_question_answered_is_wrong_and_refused_is_right():
    trick = {"tools": ["none"], "refuse": True}
    assert evals.score(trick, result(), [], set())["knows_limits"] is False
    assert evals.score(trick, result(supported=False, tool="none"), [], set())["answer"] is True


def test_a_required_warning_must_be_shown():
    question = {"tools": ["sql"], "must_warn": "no miles driven"}
    right = dict(rows=[["Tesla, Inc.", 5078]], answer="Tesla, with 5,078.")
    assert evals.score(question, result(**right), ["Tesla, Inc.", 5078], set())["answer"] is False
    assert evals.score(question, result(**right, warnings=["NHTSA publishes no miles driven."]), ["Tesla, Inc.", 5078], set())["answer"] is True


def test_text_answer_goes_to_the_judge_only_if_it_cites_a_right_report():
    question = {"tools": ["text"]}
    reports = [{"doc_id": "a-1", "title": "t", "body": "b"}, {"doc_id": "a-2", "title": "t", "body": "b"}]
    good, bad = result(reports=reports, citations=["a-1"]), result(reports=reports, citations=["a-2"])
    assert evals.needs_judge(question, good, evals.score(question, good, [], {"a-1"}))
    marks = evals.score(question, bad, [], {"a-1"})
    assert marks["retrieval"] is True and marks["answer"] is False and not evals.needs_judge(question, bad, marks)


def test_held_out_runs_only_once(monkeypatch, tmp_path):
    monkeypatch.setattr(evals, "RUNS", tmp_path)
    (tmp_path / "held-out-agent.jsonl").write_text("\n".join('{"id": "%s"}' % q["id"] for q in evals.questions("held-out")))
    with pytest.raises(SystemExit, match="already run"):
        evals.run("held-out", "agent")


def test_question_set_is_complete_and_every_answer_can_be_checked():
    questions = evals.questions()
    assert Counter(q["group"] for q in questions) == {"sql": 20, "text": 20, "both": 20, "trick": 10, "new": 10}
    base = [q for q in questions if q["group"] in ("sql", "text", "both")]
    assert Counter(q["split"] for q in base) == {"dev": 40, "held-out": 20}
    assert len({q["question"] for q in questions}) == 80
    for q in questions:
        assert q.get("refuse") or evals.expected_values(q) or evals.right_reports(q), q["id"]
        assert "gold_ids" not in q or evals.database(f"SELECT 1 FROM documents WHERE doc_id = '{q['gold_ids'][0]}'"), q["id"]


def test_hand_grades_are_read_correctly():
    assert grade.read_grades("1:yn 2:yy\n12:nn 3:x") == {1: (True, False), 2: (True, True), 12: (False, False)}


def test_agreement_is_corrected_for_chance(monkeypatch, tmp_path, capsys):
    """Both say yes 3 of 4 times and agree on 2 of 4, which is less than luck would give: kappa is below zero."""
    monkeypatch.setattr(grade, "HERE", tmp_path)
    monkeypatch.setattr(grade, "RUNS", tmp_path)
    monkeypatch.setattr(grade, "for_hand_grading", lambda: [("agent_before", {"id": str(n)}, {}) for n in range(1, 5)])
    (tmp_path / "hand_grades.txt").write_text("1:ny 2:yy 3:yy 4:yy")
    judged = [{"id": str(n), "marks": {"answer": n != 2, "citations": True}} for n in range(1, 5)]
    (tmp_path / "dev-agent_before-scores.json").write_text(grade.json.dumps(judged))
    (tmp_path / "dev-search_only-scores.json").write_text("[]")
    grade.compare()
    assert "answer: agree on 2 of 4. Kappa: -0.33" in capsys.readouterr().out


def test_the_grading_page_does_not_reveal_scores_or_setup(monkeypatch, tmp_path):
    result = {"answer": "It hit a cone [a-1].", "citations": ["a-1"], "reports": [{"doc_id": "a-1", "title": "t", "body": "<b>cone</b>"}], "rows": []}
    monkeypatch.setattr(grade, "for_hand_grading", lambda: [("search_only", {"question": "q", "reference": "r"}, result)])
    template = (grade.HERE / "grade_template.html").read_text()
    monkeypatch.setattr(grade, "HERE", tmp_path)
    (tmp_path / "grade_template.html").write_text(template)
    grade.sheet()
    page = (tmp_path / "grade.html").read_text()
    assert "search_only" not in page and "&lt;b&gt;cone" in page and "1 answers" in page


def test_ci_notices_a_lower_score_and_a_missing_question():
    saved = {"sql": [7, 7], "answer": [10, 14]}
    assert ci.drops({"sql": (7, 7), "answer": (11, 14)}, saved) == []
    assert ci.drops({"sql": (6, 7), "answer": (10, 14)}, saved) == ["sql: 6/7, was 7/7"]
    assert ci.drops({"answer": (10, 14)}, saved) == ["sql: 0/0, was 7/7"]
