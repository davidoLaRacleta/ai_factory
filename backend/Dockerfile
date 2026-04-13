FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Copy manifest first for layer caching
COPY pyproject.toml .

# Install dependencies (no project install, just deps)
RUN uv sync --no-dev --no-install-project

# Copy source
COPY . .

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
