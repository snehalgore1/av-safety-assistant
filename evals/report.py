"""Print scores for finished runs: python -m evals.report dev-agent dev-search_only"""
import json
import statistics
import sys

from evals.run import RUNS, questions

PARTS = {"tool": "Tool choice", "sql": "SQL result", "retrieval": "Right report found", "answer": "Final answer correct",
         "citations": "Citations back the answer", "knows_limits": "Knows when it can't answer"}


def share(marks):
    return f"{sum(marks)}/{len(marks)} ({sum(marks) / len(marks):.0%})" if marks else "not used"


def load(name):
    results = {}
    for line in (RUNS / f"{name}.jsonl").read_text().splitlines():
        row = json.loads(line)
        results[row["id"]] = row["result"]
    scores = json.loads((RUNS / f"{name}-scores.json").read_text())
    return results, scores


def scores_table(names):
    runs = {name: load(name)[1] for name in names}
    lines = ["| Part | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for part, label in PARTS.items():
        marks = [share([row["marks"][part] for row in rows if row["marks"][part] is not None]) for rows in runs.values()]
        lines.append(f"| {label} | " + " | ".join(marks) + " |")
    return "\n".join(lines)


def groups_table(names):
    group = {q["id"]: q["group"] for q in questions()}
    runs = {name: load(name)[1] for name in names}
    lines = ["| Final answer correct, by type | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for kind in ("sql", "text", "both", "trick", "new"):
        marks = [share([row["marks"]["answer"] for row in rows if group[row["id"]] == kind]) for rows in runs.values()]
        lines.append(f"| {kind} | " + " | ".join(marks) + " |")
    return "\n".join(lines)


def cost_table(names):
    lines = ["| Per question | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    stats = [[r["stats"] for r in load(name)[0].values()] for name in names]
    fresh = [[s["seconds"] - s.get("waited", 0) for s in rows if not s["from_cache"]] for rows in stats]
    price = [[s["tokens_in"] * .30 / 1e6 + s["tokens_out"] * 2.50 / 1e6 for s in rows] for rows in stats]
    row = lambda label, cells: lines.append(f"| {label} | " + " | ".join(cells) + " |")
    row("Middle time", [f"{statistics.median(f):.1f} s" if f else "saved replies" for f in fresh])
    row("Slowest 5% take over", [f"{sorted(f)[int(len(f) * .95)]:.1f} s" if f else "saved replies" for f in fresh])
    row("Average tokens", [f"{statistics.mean(s['tokens_in'] + s['tokens_out'] for s in rows):,.0f}" for rows in stats])
    row("Average paid list price (actual cost $0)", [f"${statistics.mean(p):.4f}" for p in price])
    return "\n".join(lines)


def failures(name):
    results, scores = load(name)
    text = {q["id"]: q["question"] for q in questions()}
    for row in scores:
        if not all(mark is not False for mark in row["marks"].values()):
            result, wrong = results[row["id"]], [part for part, mark in row["marks"].items() if mark is False]
            print(f"\n{row['id']} {text[row['id']]}\n  wrong: {wrong}  tool {result['tool']}  judge: {row['why']}\n"
                  f"  answer: {result['answer'][:500]}\n  sql: {' '.join(result['sql'].split())[:400]}\n  search: {result.get('search', '')}")


if __name__ == "__main__":
    for table in (scores_table, groups_table, cost_table):
        print(table(sys.argv[1:]), end="\n\n")
