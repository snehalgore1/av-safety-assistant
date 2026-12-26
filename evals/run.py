"""Run the evaluation questions and score each part separately.

    python -m evals.run review              write the sheet for checking the questions
    python -m evals.run dev agent           answer the dev questions with the shipped agent
    python -m evals.run dev search_only     the same model with search but no planning, SQL or retry
    python -m evals.run held-out agent      allowed once, at the end
    python -m evals.run retrieval           compare vector, keyword and hybrid search

A stopped run continues where it left off.
"""
import json
import os
import re
import sys
from pathlib import Path

import psycopg

import agent
import api
from search import MODES, search

HERE = Path(__file__).parent
RUNS = HERE / "runs"

JUDGE_RULES = """You grade one answer about vehicle safety reports. Be strict and use only what is given.
- correct: true if the answer agrees with the reference on the main facts and contradicts nothing in it. Different wording,
  less detail or extra true detail from the cited reports is fine. If the reference only describes what is needed, check that the
  answer provides it and that it matches the cited reports. Ignore numbers of reports, which are checked separately.
- citations_support: true if every claim that has a report ID is backed by the text of that cited report. An ID after a total,
  such as "28 crashes [ID]", is one example of the reports counted. Do not expect that report to state the total.
- why: one short sentence."""
JUDGE_SHAPE = {"type": "object", "additionalProperties": False, "required": ["why", "correct", "citations_support"],
               "properties": {"why": {"type": "string"}, "correct": {"type": "boolean"}, "citations_support": {"type": "boolean"}}}


def questions(split=None):
    return [q for q in json.loads((HERE / "questions.json").read_text()) if split in (None, q["split"])]


def database(sql):
    with psycopg.connect(os.environ["READER_DATABASE_URL"]) as connection:
        return connection.execute(sql).fetchall()


def expected_values(question):
    return [value for row in database(question["gold_sql"]) for value in row] if "gold_sql" in question else []


def right_reports(question):
    """IDs that count as the right report: named ones, or every report that fits the question's filters."""
    return set(question.get("gold_ids", [])) | {row[0] for row in database(question["gold_ids_sql"])} \
        if "gold_ids_sql" in question else set(question.get("gold_ids", []))


# ---------- scoring, all in code except judge() ----------

def has_value(text, value):
    """Is this number or name in the text? Whole numbers must match exactly. Decimals may be rounded."""
    if isinstance(value, str):
        return value.split(",")[0].lower() in text.lower()
    text = re.sub(r"\[[^\]]*\]", " ", text)  # digits inside report IDs do not count
    found = [float(n.replace(",", "")) for n in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)]
    value = float(value)
    allowed = 0 if value.is_integer() else 0.51 if value >= 100 else 0.00051
    return any(abs(number - value) <= allowed for number in found)


def cells(rows):
    return [cell for row in rows for value in row for cell in (value if isinstance(value, list) else [value]) if cell is not None]


def score(question, result, values, right):
    """True, False, or None where a part does not apply. The final answer may still need the judge."""
    refused, should_refuse = not result["supported"], bool(question.get("refuse"))
    in_rows = [str(cell) for cell in cells(result["rows"])]
    marks = dict.fromkeys(("tool", "sql", "retrieval", "answer", "citations", "knows_limits"))
    marks["tool"] = result["tool"] in question["tools"]
    marks["knows_limits"] = refused == should_refuse
    if values:
        # Listing exactly 17 records is also a right way to find 17.
        marks["sql"] = all(any(has_value(cell, value) for cell in in_rows) or value == len(result["rows"]) for value in values)
    if right:
        marks["retrieval"] = bool(right & ({report["doc_id"] for report in result["reports"]} | set(in_rows)))
    if should_refuse:
        marks["answer"] = refused
    elif refused:
        marks["answer"] = False
    elif values and not all(has_value(result["answer"], value) for value in values):
        marks["answer"] = False
    elif "must_warn" in question and not any(question["must_warn"] in warning for warning in result["warnings"]):
        marks["answer"] = False
    elif right and not right & set(result["citations"]):
        marks["answer"] = marks["citations"] = False  # it cites something else, so the judge is not needed
    elif not right:
        marks["answer"] = True  # a number or name, already checked above
    return marks


def needs_judge(question, result, marks):
    return result["supported"] and marks["answer"] is None


def cited_text(result):
    parts = [f"[{r['doc_id']}] {r['title']}\n{r['body']}" for r in result["reports"] if r["doc_id"] in result["citations"]]
    for row in result["rows"]:
        if set(result["citations"]) & {str(cell) for cell in cells([row])}:
            parts.append("SQL row: " + json.dumps(dict(zip(result["columns"], row)), ensure_ascii=False)[:2500])
    return "\n\n".join(parts[:10])


def judge(question, result):
    """A different model grades the wording. It sees the reference answer and the cited reports, not our other scores."""
    values = ", ".join(str(value) for value in expected_values(question))
    known = f"\nThe right total, already checked by code: {values}" if values else ""
    reply, _ = api.chat("JUDGE", [{"role": "system", "content": JUDGE_RULES}, {"role": "user", "content":
                        f"Question: {question['question']}\n\nReference: {question['reference']}{known}\n\nAnswer: {result['answer']}"
                        f"\n\nCited reports:\n{cited_text(result)}"}], JUDGE_SHAPE)
    return reply


# ---------- running ----------

def search_only(question):
    """The comparison without an agent: always search with the question as typed, then write once."""
    plan = {"tool": "text", "sql": "", "search": question, "sources": [], "reason": ""}
    state = {"question": question, "plan": plan, "table": {}, "calls": [], "tries": 1}
    found = search(question)
    state |= {"found": found["results"], "warnings": found["warnings"]}
    state |= agent.write(state)
    return {"question": question, "answer": state["answer"], "supported": state["supported"], "citations": state["citations"],
            "tool": "text", "sql": "", "columns": [], "rows": [], "warnings": state["warnings"], "reports": state["found"],
            "stats": {"seconds": sum(call["seconds"] for call in state["calls"]), "waited": state["calls"][0]["waited"], "from_cache": state["calls"][0]["from_cache"],
                      "tokens_in": state["calls"][0]["tokens_in"], "tokens_out": state["calls"][0]["tokens_out"]}}


SETUPS = {"agent": agent.ask, "search_only": search_only}


def run(split, setup):
    path = RUNS / f"{split}-{setup}.jsonl"
    todo = questions(split)
    done = {json.loads(line)["id"] for line in path.read_text().splitlines()} if path.exists() else set()
    if split == "held-out" and len(done) == len(todo):
        raise SystemExit("The held-out questions were already run. Running them again would make them practice questions.")
    RUNS.mkdir(exist_ok=True)
    api.TRIES = 8  # a long job can afford to wait
    for question in todo:
        if question["id"] in done:
            continue
        result = json.loads(json.dumps(SETUPS[setup](question["question"]), default=str))
        marks = score(question, result, expected_values(question), right_reports(question))
        with path.open("a") as file:
            file.write(json.dumps({"id": question["id"], "marks": marks, "result": result}, ensure_ascii=False) + "\n")
        print(question["id"] if split == "dev" else ".", end=" ", flush=True)
    print(f"\n{path} is complete")


def retrieval(split="dev"):
    """How often each search mode finds the one named report, using the question as typed."""
    named = [q for q in questions(split) if "gold_ids" in q]
    table = {}
    for mode in MODES:
        places = []
        for q in named:
            found = [row["doc_id"] for row in search(q["question"], limit=50, mode=mode)["results"]]
            places.append(min((found.index(i) + 1 for i in q["gold_ids"] if i in found), default=None))
        table[mode] = {"questions": len(places), "first": sum(p == 1 for p in places),
                       "top_8": sum(p is not None and p <= 8 for p in places),
                       "mean_reciprocal_rank": round(sum(1 / p for p in places if p) / len(places), 3)}
    return table


def review_sheet():
    lines = ["# Check these questions", "",
             "Made by `python -m evals.run review`. Correct numbers come from hand-written SQL, not from the app.",
             "For each row, ask: is the question clear, and is the expected answer fair? Tell me the ID of anything to change or remove.", ""]
    titles = {"sql": "Numbers (SQL)", "text": "What happened (text search)", "both": "Number and description (both)",
              "trick": "Trick questions", "new": "Complaints and recalls"}
    for group, title in titles.items():
        lines += [f"## {title}", "", "| ID | Set | Question | Expected answer |", "|---|---|---|---|"]
        for q in questions():
            if q["group"] != group:
                continue
            values = ", ".join(f"{v:,}" if not isinstance(v, str) else v for v in expected_values(q))
            answer = "**Should say it can't answer.** " + q["reference"] if q.get("refuse") else ". ".join(
                part for part in (f"**{values}**" if values else "", q.get("reference", "")) if part)
            if "gold_ids" in q:
                answer += f" ({', '.join(q['gold_ids'])})"
            lines.append(f"| {q['id']} | {q['split']} | {q['question']} | {answer} |")
        lines += ["", "<details><summary>SQL used for these answers</summary>", "", "```sql"]
        lines += [f"-- {q['id']}\n{q['gold_sql']};" for q in questions() if q["group"] == group and "gold_sql" in q]
        lines += ["```", "", "</details>", ""]
    (HERE / "REVIEW.md").write_text("\n".join(lines))
    print("wrote evals/REVIEW.md")


if __name__ == "__main__":
    command = sys.argv[1:]
    if command == ["review"]:
        review_sheet()
    elif command == ["retrieval"]:
        print(json.dumps(retrieval(), indent=2))
    elif len(command) == 2 and command[0] in ("dev", "held-out") and command[1] in SETUPS:
        run(*command)
    else:
        raise SystemExit(__doc__)
