"""Find reports by meaning (vector), by words (keyword), or both (hybrid)."""
import json
import os
import sys

import psycopg
from psycopg.rows import dict_row

from embeddings import embed_query
from safe_sql import SOURCES, TIMEOUT_MS, warnings_for

MODES = ("hybrid", "vector", "keyword")
CANDIDATES = 50  # how many each method contributes before merging
RRF = 60         # the usual constant for reciprocal rank fusion

# Any shared word counts, because a full question almost never appears word for word in a report.
# Scores are rounded so that ties are always broken by ID, not by rounding noise that changes with each rebuild.
# Rare words count more: "Barbara" is in 12 reports, "vehicle" is in 10,860. ts_rank does not do this.
KEYWORD = """
    SELECT doc_id, row_number() OVER (ORDER BY score DESC, doc_id) AS place FROM (
        SELECT doc_id, round(sum(ln((SELECT count(*) FROM documents)::float / reports))::numeric, 9) AS score
        FROM unnest(to_tsvector('english', %(question)s)) AS asked
        JOIN word_counts ON word = asked.lexeme
        JOIN documents ON words @@ quote_literal(asked.lexeme)::tsquery
        WHERE source = ANY(%(sources)s)
        GROUP BY doc_id ORDER BY score DESC, doc_id LIMIT %(candidates)s) k"""
# shortcut: compares against every vector, exact and quick at 16,000 rows. Add an HNSW index past about 100,000.
VECTOR = """
    SELECT doc_id, row_number() OVER (ORDER BY distance, doc_id) AS place FROM (
        SELECT doc_id, embedding <=> %(vector)s::vector AS distance
        FROM documents JOIN embeddings USING (text_hash)
        WHERE model = %(model)s AND source = ANY(%(sources)s)
        ORDER BY distance, doc_id LIMIT %(candidates)s) v"""


def search(question, sources=None, limit=8, mode="hybrid"):
    """The best reports for a question, each with its source label, plus the warnings to show with them."""
    sources = list(sources or ("crashes", "complaints", "recalls", "disengagements"))
    if mode not in MODES or not set(sources) <= set(SOURCES):
        raise ValueError(f"mode must be one of {MODES} and sources must be from {tuple(SOURCES)}")
    methods = {"hybrid": [KEYWORD, VECTOR], "keyword": [KEYWORD], "vector": [VECTOR]}[mode]
    values = {"question": question, "sources": sources, "candidates": max(CANDIDATES, limit), "limit": limit, "rrf": RRF,
              "model": os.environ["EMBEDDING_MODEL"], "vector": json.dumps(embed_query(question)) if VECTOR in methods else None}
    # A report scores 1/(60 + place) in each list, so one that both methods like rises to the top.
    query = f"""SELECT documents.doc_id, source, title, body, report_count, sum(1.0 / (%(rrf)s + place))::float AS score
        FROM ({" UNION ALL ".join(f"({method})" for method in methods)}) found JOIN documents ON documents.doc_id = found.doc_id
        GROUP BY documents.doc_id ORDER BY score DESC, documents.doc_id LIMIT %(limit)s"""
    with psycopg.connect(os.environ["READER_DATABASE_URL"], connect_timeout=10, row_factory=dict_row,
                         options=f"-c statement_timeout={TIMEOUT_MS} -c default_transaction_read_only=on") as connection:
        found = connection.execute(query, values).fetchall()
    for row in found:
        row["source_label"] = SOURCES[row["source"]]
    return {"results": found, "warnings": warnings_for({row["source"] for row in found})}


if __name__ == "__main__":
    answer = search(" ".join(sys.argv[1:]))
    for row in answer["results"]:
        print(f"[{row['doc_id']}] {row['source_label']}\n  {row['title']}\n  {row['body'][:200]}\n")
    print("\n".join(answer["warnings"]))
