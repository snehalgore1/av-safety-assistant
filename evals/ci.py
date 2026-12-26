"""The small eval that runs on every push. It uses saved replies, so it calls no API.

    python -m evals.ci update   run it for real and save the replies, vectors and scores (after an intended change)
    python -m evals.ci load     put the saved vectors in the test database
    python -m evals.ci check    score again and fail if any score is lower than the saved one

A changed prompt, model, search or table description has no saved reply, so it fails until someone runs update and
commits the new scores. That is on purpose: the drop then shows up in the diff.
"""
import gzip
import json
import os
import shutil
import sys
from pathlib import Path

import psycopg

import agent
import api
from evals.run import HERE, expected_values, judge, needs_judge, questions, right_reports, score
from search import CANDIDATES, search

SAVED, VECTORS, SCORES = HERE / "ci_cache", HERE / "ci_vectors.json.gz", HERE / "ci_scores.json"
SIZE = {"sql": 4, "text": 3, "both": 3, "trick": 2, "new": 2}  # the first dev questions of each type, not hand-picked
TEST_SEARCHES = [("robotaxi drives into standing water", None), ("sudden braking for no reason", ["complaints"])]  # tests/test_search.py


def small_set():
    dev = questions("dev")
    return [q for group, size in SIZE.items() for q in [q for q in dev if q["group"] == group][:size]]


def scores():
    """Correct and total per part."""
    totals = {}
    for question in small_set():
        result = json.loads(json.dumps(agent.ask(question["question"]), default=str))
        marks = score(question, result, expected_values(question), right_reports(question))
        if needs_judge(question, result, marks):
            reply = judge(question, result)
            marks["answer"], marks["citations"] = reply["correct"], reply["citations_support"]
        print(question["id"], "wrong: " + ", ".join(k for k, v in marks.items() if v is False) if False in marks.values() else "ok")
        for part, mark in marks.items():
            if mark is not None:
                right, total = totals.get(part, (0, 0))
                totals[part] = (right + mark, total + 1)
    return totals


def drops(now, saved):
    """Parts that got worse, or that are no longer measured on the same number of questions."""
    return [f"{part}: {now.get(part, (0, 0))[0]}/{now.get(part, (0, 0))[1]}, was {right}/{total}"
            for part, (right, total) in saved.items()
            if now.get(part, (0, 0))[0] < right or now.get(part, (0, 0))[1] < total]


def update():
    searches, used, saved_result = list(TEST_SEARCHES), set(), api.cached

    def recorded(kind, key, make):
        used.add(f"{kind}/{api.cache_name(key)}")
        return saved_result(kind, key, make)

    def recorded_search(question, sources=None):
        searches.append((question, sources))
        return search(question, sources)
    api.cached = recorded
    agent.search = recorded_search
    import embeddings
    embeddings.cached = recorded
    totals = scores()
    for question, sources in TEST_SEARCHES:
        search(question, sources)
    shutil.rmtree(SAVED, ignore_errors=True)
    for name in sorted(used):
        (SAVED / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(api.CACHE / name, SAVED / name)
    # Search only ever looks at the nearest CANDIDATES vectors, so leaving out the others changes no result.
    near = {row["doc_id"] for question, sources in searches for row in search(question, sources, limit=CANDIDATES, mode="vector")["results"]}
    with psycopg.connect(os.environ["READER_DATABASE_URL"]) as connection:
        rows = connection.execute("""SELECT DISTINCT model, text_hash, embedding::text FROM embeddings JOIN documents USING (text_hash)
                                     WHERE doc_id = ANY(%s) AND model = %s ORDER BY text_hash""",
                                  (list(near), os.environ["EMBEDDING_MODEL"])).fetchall()
    VECTORS.write_bytes(gzip.compress(json.dumps(rows).encode(), mtime=0))
    SCORES.write_text(json.dumps(totals, indent=1) + "\n")
    print(f"saved {len(used)} replies, {len(rows)} vectors and the scores", totals)


def load():
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection, connection.cursor() as cursor:
        cursor.executemany("INSERT INTO embeddings VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", json.loads(gzip.decompress(VECTORS.read_bytes())))
    print("vectors loaded")


def check():
    api.CACHE = SAVED
    os.environ["CACHE_ONLY"] = "1"
    now = scores()
    worse = drops(now, json.loads(SCORES.read_text()))
    print("Scores:", {part: f"{right}/{total}" for part, (right, total) in now.items()})
    if worse:
        raise SystemExit("Scores dropped. " + "; ".join(worse))


if __name__ == "__main__":
    commands = {"update": update, "load": load, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    commands[sys.argv[1]]()
