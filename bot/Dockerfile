FROM python:3.13.13-slim-bookworm

# Bytecode compiled at build time: the container's filesystem is read-only.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_NO_CACHE=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
# uv is only mounted for this step, so it isn't part of the image.
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.13,source=/uv,target=/bin/uv \
    uv sync --frozen --no-dev --no-install-project
COPY bot/ ./

USER 1000:1000
CMD ["/app/.venv/bin/python", "main.py"]
