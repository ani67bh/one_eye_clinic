# ── Base image ───────────────────────────────────────────────────────────────
# python:3.11-slim is the official Python image stripped to essentials.
# "slim" removes docs, tests, and optional locale files — ~50 MB vs ~350 MB
# for the full image. We use 3.11 to match what CI uses.
FROM python:3.11-slim

# ── Working directory ─────────────────────────────────────────────────────────
# Every subsequent command runs relative to /app inside the container.
# This is the standard location for app code in Docker images.
WORKDIR /app

# ── Non-root user ─────────────────────────────────────────────────────────────
# Containers run as root by default, which is a security risk.
# We create a minimal user with no password and no login shell,
# then switch to it before running the app.
RUN adduser --disabled-password --gecos "" appuser

# ── Install Node.js (required for npx MCP servers: postgres-reader, brave-search)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates gnupg \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# ── Install Python dependencies ───────────────────────────────────────────────
# Copy requirements.txt BEFORE copying the rest of the code.
# Docker builds in layers, and each layer is cached. If only app code
# changes but requirements.txt doesn't, Docker reuses the cached pip
# install layer — significantly faster rebuilds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# --no-cache-dir: don't store the pip download cache inside the image,
# keeping the image smaller.

# ── Copy application code ─────────────────────────────────────────────────────
# .dockerignore (next to this Dockerfile) prevents venv/, .env, __pycache__,
# clinic.db, and test files from being copied here.
COPY . .

# Give the app files to the non-root user
RUN chown -R appuser:appuser /app

# Switch to non-root for the rest of the build and at runtime
USER appuser

# ── Environment variable defaults ─────────────────────────────────────────────
# Only non-secret defaults go here. Secrets (JWT_SECRET_KEY, GOOGLE_API_KEY)
# must be injected at runtime via `docker run -e` or Kubernetes Secrets —
# never baked into the image.
#
# DATABASE_URL: defaults to the in-cluster PostgreSQL service.
# The service name "postgres-svc" is resolved by Kubernetes DNS inside the cluster.
# Override with -e DATABASE_URL=... for standalone docker run (local dev without k8s).
ENV DATABASE_URL="postgresql+psycopg2://postgres:postgres@postgres-svc:5432/clinic"

# ── Port ──────────────────────────────────────────────────────────────────────
# EXPOSE documents which port the app listens on. It doesn't actually
# publish the port — that happens at `docker run -p 8001:8001`.
EXPOSE 8001

# ── Start command ─────────────────────────────────────────────────────────────
# CMD is the default command when the container starts.
# Using the JSON array form (exec form) instead of a shell string avoids
# spawning an extra shell process and ensures signals (SIGTERM on shutdown)
# go directly to uvicorn, allowing graceful shutdown.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
