FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Compiled during the build, because the free server's slow CPU would take most of a minute to do it at every start
RUN uv sync --frozen --no-dev --no-cache --compile-bytecode
COPY *.py *.sql index.html ./
RUN useradd app && mkdir -p data/cache logs && chown -R app data logs
USER app
ENV LONGEST_WAIT=8
EXPOSE 8000
# Render chooses the port
CMD ["sh", "-c", "exec .venv/bin/uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
