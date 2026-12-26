"""Calls to outside services: retries, clear errors, and a cache so nothing is paid for or counted twice."""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from hashlib import sha256
from pathlib import Path

from tracing import span

CACHE = Path(__file__).parent / "data" / "cache"
TRIES = 4
waited = threading.local()  # seconds spent waiting for rate limits, so evals can report the app's own speed
LONGEST_WAIT = int(os.environ.get("LONGEST_WAIT", 60))  # seconds. Shorter in the web app, where a person is waiting.


class FreeLimitReached(Exception):
    """A free allowance is used up for now."""


class ServiceFailed(Exception):
    """An outside service refused the request or did not answer."""


def wait_seconds(headers, message, attempt):
    """How long the service asks us to wait, or 1, 2, 4... seconds if it does not say."""
    asked = headers.get("Retry-After", "")
    in_body = re.search(r'"retryDelay":\s*"(\d+)', message)  # Google puts it here
    return int(asked) if asked.isdigit() else int(in_body[1]) + 1 if in_body else 2 ** attempt


def post(url, token, body):
    """POST JSON. Waits and tries again when the service is busy or limits us."""
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                      "User-Agent": "python-client/1.0"})  # Groq refuses Python's default name
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            message = error.read().decode(errors="replace")
            if error.code == 429 and re.search(r"per ?day|daily", message, re.I):
                raise FreeLimitReached("Today's free limit is used up. Try again tomorrow.") from error
            if error.code != 429 and error.code < 500:
                raise ServiceFailed(f"The service refused the request ({error.code}): {message[:300]}") from error
            wait, problem = wait_seconds(error.headers, message, attempt), error
        except (urllib.error.URLError, TimeoutError) as error:
            wait, problem = 2 ** attempt, error
        if wait > LONGEST_WAIT:
            break
        if attempt < TRIES - 1:
            time.sleep(wait)
            waited.seconds = getattr(waited, "seconds", 0) + wait
    if getattr(problem, "code", None) == 429:
        raise FreeLimitReached("The free limit per minute is used up. Try again in a minute.") from problem
    raise ServiceFailed("The service did not answer, even after trying again.") from problem


def cache_name(key):
    return f"{sha256(key.encode()).hexdigest()[:32]}.json"


def cached(kind, key, make):
    """The saved result for this key, or make() saved for next time. Returns (result, was it saved already).

    The file name is a hash, so the request itself is not stored. With CACHE_ONLY=1, as in automated tests, nothing is called.
    """
    path = CACHE / kind / cache_name(key)
    if path.exists():
        return json.loads(path.read_text()), True
    if os.environ.get("CACHE_ONLY") == "1":
        raise ServiceFailed(f"No saved response in {kind}, and CACHE_ONLY is on.")
    result = make()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{os.getpid()}.{time.monotonic_ns()}.tmp")
    temporary.write_text(json.dumps(result))
    temporary.replace(path)
    return result, False


def chat(job, messages, schema):
    """Ask the model set for a job (ANSWER or JUDGE) for JSON in the given shape. Returns (reply, usage).

    Gemini and Groq both accept this OpenAI-style request, so switching only means changing .env.
    """
    body = {"model": os.environ[f"{job}_MODEL"], "temperature": 0, "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}}
    url = os.environ[f"{job}_URL"]
    token = os.environ[f"{os.environ[f'{job}_PROVIDER'].upper()}_API_KEY"]
    start, waited.seconds = time.perf_counter(), 0

    def ask():
        reply = post(url, token, body)
        try:
            text = reply["choices"][0]["message"]["content"]
            json.loads(text)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ServiceFailed("The model did not return a usable reply.") from error
        return {"text": text, "tokens_in": reply["usage"]["prompt_tokens"],
                "tokens_out": reply["usage"]["total_tokens"] - reply["usage"]["prompt_tokens"]}  # includes thinking
    with span(f"{job.lower()} model", "generation", model=body["model"]) as trace:
        saved, from_cache = cached(job.lower(), url + json.dumps(body, sort_keys=True), ask)
        if trace:
            used = {"input": 0, "output": 0} if from_cache else {"input": saved["tokens_in"], "output": saved["tokens_out"]}
            trace.update(usage_details=used, metadata={"from_cache": from_cache, "waited": waited.seconds})
    usage = {"tokens_in": saved["tokens_in"], "tokens_out": saved["tokens_out"], "from_cache": from_cache,
             "seconds": round(time.perf_counter() - start, 2), "waited": waited.seconds}
    return json.loads(saved["text"]), usage
