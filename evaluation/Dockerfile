# Sandbox image for the unattended evaluation (Docker Desktop on Mac, Apple Silicon or Intel)
FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates git bash procps \
 && rm -rf /var/lib/apt/lists/*

# uv (pin a version tag here once you have a working build, for reproducibility)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Non-root user (Claude Code refuses bypass-permissions mode as root)
RUN useradd --create-home --uid 1000 --shell /bin/bash claude

# Python environment from pyproject.toml (+ uv.lock if present), kept outside the workspace
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /opt/build
COPY pyproject.toml uv.lock* ./
RUN if [ -f uv.lock ]; then uv sync --locked --no-install-project; else uv sync --no-install-project; fi

USER claude
ENV HOME=/home/claude
RUN curl -fsSL https://claude.ai/install.sh | bash
ENV PATH="/home/claude/.local/bin:/opt/venv/bin:${PATH}"
RUN claude --version && python --version

# Login and settings live here; mounted as a named volume so the login survives container removal
ENV CLAUDE_CONFIG_DIR=/home/claude/.claude-data
RUN mkdir -p /home/claude/.claude-data

WORKDIR /workspace
