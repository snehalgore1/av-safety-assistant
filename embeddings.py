"""Turn text into vectors. Run this file to embed every document that has no vector yet.

Each batch is saved as soon as it arrives, so a stopped run continues where it left off.
"""
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import psycopg

CACHE = Path(__file__).parent / "data" / "cache" / "queries"
BATCH = 50
AT_ONCE = 4  # far below Cloudflare's 3,000 requests a minute
TRIES = 6


class FreeLimitReached(Exception):
    """The free allowance for today is used up."""


def post(url, token, body):
    """POST JSON. Waits and tries again when the service is busy or limits us."""
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            message = error.read().decode(errors="replace")[:300]
            if error.code == 429 and "daily" in message.lower():
                raise FreeLimitReached("Today's free limit is used up. Run this again tomorrow.") from error
            if error.code != 429 and error.code < 500:
                raise RuntimeError(f"The embedding service refused the request ({error.code}): {message}") from error
            wait = error.headers.get("Retry-After", "")
            wait = int(wait) if wait.isdigit() else 2 ** attempt
            problem = error
        except (urllib.error.URLError, TimeoutError) as error:
            wait, problem = 2 ** attempt, error
        if attempt < TRIES - 1:
            time.sleep(min(wait, 60))
    raise RuntimeError(f"The embedding service did not answer after {TRIES} tries.") from problem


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
    """The vector for a search question, kept on disk so tests and evals never pay for it twice.

    The file name is a hash, so the question itself is not stored.
    """
    text = f"task: search result | query: {question}"
    path = CACHE / f"{sha256((os.environ['EMBEDDING_MODEL'] + text).encode()).hexdigest()[:32]}.json"
    if path.exists():
        return json.loads(path.read_text())
    vector = [round(number, 6) for number in embed([text])[0]]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(vector))
    temporary.replace(path)
    return vector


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
