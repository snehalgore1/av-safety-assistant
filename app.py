"""The web app: one page, one endpoint to ask, and one to check it is alive."""
import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agent import ask
from api import FreeLimitReached, ServiceFailed

PER_MINUTE = 5  # questions from one visitor
PER_DAY = 150   # questions from everyone, so the free model limit is not used up by the demo

app = FastAPI(title="AV Safety Assistant", docs_url=None, redoc_url=None)
# shortcut: counts are in memory, so they reset on restart. Move them to Postgres if this ever runs on more than one server.
recent = defaultdict(deque)
today = {"day": "", "count": 0}


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


def check_limits(visitor):
    now, day = time.time(), time.strftime("%Y-%m-%d", time.gmtime())
    for old in [name for name, times in recent.items() if now - times[-1] > 60]:
        del recent[old]
    times = recent[visitor]
    while times and now - times[0] > 60:
        times.popleft()
    if len(times) >= PER_MINUTE:
        raise HTTPException(429, "That's a lot of questions at once. Please wait a minute and try again.")
    if today["day"] != day:
        today.update(day=day, count=0)
    if today["count"] >= PER_DAY:
        raise HTTPException(429, "This free demo has answered all it can today. Please come back tomorrow.")
    times.append(now)
    today["count"] += 1


def visitor(request):
    """Behind a host's proxy every request comes from the proxy, so read the address from the header the host sets.

    Off unless VISITOR_HEADER is set, because anyone can send a fake header to a server with no proxy in front.
    """
    return request.headers.get(os.environ.get("VISITOR_HEADER") or "none") or (request.client.host if request.client else "unknown")


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/ask")
def answer(body: Question, request: Request):
    check_limits(visitor(request))
    try:
        return ask(body.question.strip())
    except FreeLimitReached:
        raise HTTPException(503, "The free AI limit is used up for now. Please try again later.")
    except (ServiceFailed, psycopg.Error):
        logging.exception("could not answer")
        raise HTTPException(503, "Something this app depends on is not responding. Please try again in a minute.")
