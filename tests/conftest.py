import pytest


@pytest.fixture(autouse=True)
def no_tracing(monkeypatch):
    """Tests must not send traces, even when .env has Langfuse keys."""
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
