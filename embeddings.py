"""Turn text into vectors. Run this file to embed every document that has no vector yet.

Each batch is saved as soon as it arrives, so a stopped run continues where it left off.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor

import psycopg

from api import FreeLimitReached, cached, post

BATCH = 50
AT_ONCE = 4  # far below Cloudflare's 3,000 requests a minute


def embed(texts):
    provider, model = os.environ["EMBEDDING_PROVIDER"], os.environ["EMBEDDING_MODEL"]
    if provider != "cloudflare":
        raise ValueError(f"No code yet for EMBEDDING_PROVIDER={provider}. Add its request format here.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/ai/run/{model}"
    size = int(os.environ["EMBEDDING_DIMENSIONS"])
    result = post(url, os.environ["CLOUDFLARE_API_TOKEN"], {"input": texts, "dimensions": size})["result"]
    vectors = [item["embedding"] for item in sorted(result["data"], key=lambda item: item["index"])]
    if len(vectors) != len(texts) or any(len(vector) != size for vector in vectors):
        raise RuntimeError(f"Expected {len(texts)} vectors of {size} numbers.")
    return vectors


def embed_query(question):
    """The vector for a search question, saved so tests and evals never pay for it twice."""
    text = f"task: search result | query: {question}"
    make = lambda: [round(number, 6) for number in embed([text])[0]]
    return cached("queries", os.environ["EMBEDDING_MODEL"] + text, make)[0]


def main():
    model = os.environ["EMBEDDING_MODEL"]
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        waiting = connection.execute(
            """SELECT DISTINCT ON (text_hash) text_hash, title, body FROM documents d
               WHERE NOT EXISTS (SELECT 1 FROM embeddings e WHERE e.model = %s AND e.text_hash = d.text_hash)""",
            (model,)).fetchall()
        print(f"{len(waiting):,} texts to embed", flush=True)
        batches = [waiting[start:start + BATCH] for start in range(0, len(waiting), BATCH)]
        with ThreadPoolExecutor(AT_ONCE) as pool, connection.cursor() as cursor:
            for start in range(0, len(batches), AT_ONCE):
                group = batches[start:start + AT_ONCE]
                texts = [[f"title: {title} | text: {body}" for _, title, body in batch] for batch in group]
                for batch, vectors in zip(group, pool.map(embed, texts)):
                    cursor.executemany("INSERT INTO embeddings VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                                       [(model, row[0], json.dumps(vector)) for row, vector in zip(batch, vectors)])
                if start % 40 == 0:
                    print(f"{(start + len(group)) * BATCH:,} done", flush=True)
        connection.execute("ANALYZE embeddings")
    print("finished", flush=True)


if __name__ == "__main__":
    try:
        main()
    except FreeLimitReached as error:
        raise SystemExit(str(error))
