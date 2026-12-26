"""Judge the answers, and compare the judge with a person.

    python -m evals.grade judge dev agent    let the judge model grade the answers that need it
    python -m evals.grade sheet              make the page for grading 30 answers by hand, without the judge's scores
    python -m evals.grade compare            compare hand grades (evals/hand_grades.txt) with the judge
"""
import html
import json
import random
import re
import sys

import api
from evals.run import HERE, RUNS, cited_text, expected_values, judge, needs_judge, questions, right_reports, score

SHEET_SIZE = 30


def load(split, setup):
    path = RUNS / f"{split}-{setup}.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def judge_all(split, setup):
    """Adds the judge's marks and saves the final scores. Finished replies are cached, so a stopped run continues."""
    by_id, api.TRIES = {q["id"]: q for q in questions()}, 8
    final = []
    for item in load(split, setup):
        question = by_id[item["id"]]
        marks, why = score(question, item["result"], expected_values(question), right_reports(question)), ""
        if needs_judge(by_id[item["id"]], item["result"], marks):
            reply = judge(by_id[item["id"]], item["result"])
            marks["answer"], marks["citations"], why = reply["correct"], reply["citations_support"], reply["why"]
        final.append({"id": item["id"], "marks": marks, "why": why})
    (RUNS / f"{split}-{setup}-scores.json").write_text("[\n" + ",\n".join(json.dumps(row) for row in final) + "\n]\n")
    print(f"scored {len(final)} answers, {sum(bool(row['why']) for row in final)} by the judge")


def for_hand_grading():
    """Random answers that the judge also grades. The agent's first run comes first, because they were ready first.

    Plain search is added only once its run is complete, so numbers 1 onward never change after grading starts.
    """
    by_id, picked = {q["id"]: q for q in questions()}, []
    for setup in ("agent_before", "search_only"):
        items = load("dev", setup)
        if len(items) < len(questions("dev")):
            break
        pool = [item for item in items if needs_judge(by_id[item["id"]], item["result"], item["marks"])]
        room = SHEET_SIZE - len(picked)
        picked += [(setup, by_id[item["id"]], item["result"]) for item in random.Random(30).sample(pool, min(room, len(pool)))]
    return picked


def sheet():
    blocks = []
    for number, (_, question, result) in enumerate(for_hand_grading(), 1):
        show = lambda text: html.escape(text).replace("\n", "<br>")
        choices = "".join(
            f'<fieldset><legend>{label}</legend><label><input type="radio" name="{key}{number}" value="y"> Yes</label>'
            f'<label><input type="radio" name="{key}{number}" value="n"> No</label></fieldset>'
            for key, label in (("a", "Is the answer correct?"), ("c", "Do the cited reports back it up?")))
        blocks.append(f"<section><h2>{number}. {show(question['question'])}</h2><h3>The app's answer</h3><p>{show(result['answer'])}</p>"
                      f"<h3>Expected</h3><p>{show(question['reference'])}</p>"
                      f"<details><summary>Read the cited reports</summary><p>{show(cited_text(result))}</p></details>{choices}</section>")
    page = (HERE / "grade_template.html").read_text().replace("<!--ANSWERS-->", "\n".join(blocks)).replace("COUNT", str(len(blocks)))
    (HERE / "grade.html").write_text(page)
    print(f"wrote evals/grade.html with {len(blocks)} answers")


def read_grades(text):
    """'1:yn 2:yy' -> {1: (True, False), 2: (True, True)}. First letter: correct. Second: citations."""
    return {int(n): (a == "y", c == "y") for n, a, c in re.findall(r"(\d+):([yn])([yn])", text)}


def compare():
    mine = read_grades((HERE / "hand_grades.txt").read_text())
    scores = {setup: {row["id"]: row["marks"] for row in json.loads((RUNS / f"dev-{setup}-scores.json").read_text())}
              for setup in ("agent_before", "search_only")}
    pairs = {"answer": [], "citations": []}
    for number, (setup, question, _) in enumerate(for_hand_grading(), 1):
        if number in mine:
            for part, grade in zip(pairs, mine[number]):
                pairs[part].append((number, question["id"], grade, scores[setup][question["id"]][part]))
    for part, rows in pairs.items():
        same = sum(person == model for _, _, person, model in rows)
        share = lambda side, value: sum(row[side] == value for row in rows) / len(rows)
        by_chance = sum(share(2, value) * share(3, value) for value in (True, False))
        kappa = (same / len(rows) - by_chance) / (1 - by_chance) if by_chance < 1 else None
        print(f"{part}: agree on {same} of {len(rows)}. Kappa: {'cannot be computed' if kappa is None else round(kappa, 2)}")
        for number, name, person, model in rows:
            if person != model:
                print(f"  {number} ({name}): you said {person}, the judge said {model}")


if __name__ == "__main__":
    command = sys.argv[1:]
    if len(command) == 3 and command[0] == "judge":
        judge_all(*command[1:])
    elif command == ["sheet"]:
        sheet()
    elif command == ["compare"]:
        compare()
    else:
        raise SystemExit(__doc__)
