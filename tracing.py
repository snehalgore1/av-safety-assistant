"""Optional Langfuse tracing: which step ran, how long it took, tokens and cost. Never the question or the answer."""
import os
from contextlib import nullcontext


def span(name, kind="span", **details):
    """A timed step. Does nothing unless Langfuse keys are set, so tests, CI and a fresh clone need no account."""
    if not os.environ.get("LANGFUSE_PUBLIC_KEY") or os.environ.get("CACHE_ONLY") == "1":
        return nullcontext()
    from langfuse import get_client  # only loaded when used, to save memory
    return get_client().start_as_current_observation(name=name, as_type=kind, **details)
