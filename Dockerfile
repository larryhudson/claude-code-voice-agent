# syntax=docker/dockerfile:1

# Use the official UV Python base image with Python 3.13 on Debian Bookworm
# UV is a fast Python package manager that provides better performance than pip
# We use the slim variant to keep the image size smaller while still having essential tools
ARG PYTHON_VERSION=3.13
FROM ghcr.io/astral-sh/uv:python${PYTHON_VERSION}-bookworm-slim AS base

# Keeps Python from buffering stdout and stderr to avoid situations where
# the application crashes without emitting any logs due to buffering.
ENV PYTHONUNBUFFERED=1

# Create a non-privileged user that the app will run under.
# See https://docs.docker.com/develop/develop-images/dockerfile_best-practices/#user
ARG UID=10001
RUN adduser \
    --disabled-password \
    --gecos "" \
    --home "/home/appuser" \
    --shell "/bin/bash" \
    --uid "${UID}" \
    appuser

# Install build dependencies and Node.js for Claude Code CLI
# gcc/g++: C/C++ compilers needed for building Python packages with native extensions
# python3-dev: Python development headers needed for compilation
# curl: needed to download Node.js
# git: Claude Code may need git for some operations
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    python3-dev \
    curl \
    git \
    ca-certificates \
  && rm -rf /var/lib/apt/lists/*

# Install Node.js 20.x (LTS) for Claude Code CLI
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
  && apt-get install -y nodejs \
  && rm -rf /var/lib/apt/lists/*

# Install Claude Code CLI globally
RUN npm install -g @anthropic-ai/claude-code

# Create application directory
WORKDIR /app

# Create a workspace directory that Claude can work in
# This will be mounted or contain project files
RUN mkdir -p /workspace && chown appuser:appuser /workspace

# Copy just the dependency files first, for more efficient layer caching
COPY pyproject.toml uv.lock ./
RUN mkdir -p src

# Install Python dependencies using UV's lock file
# --locked ensures we use exact versions from uv.lock for reproducible builds
# This creates a virtual environment and installs all dependencies
# Ensure your uv.lock file is checked in for consistency across environments
RUN uv sync --locked

# Copy all remaining application files into the container
# This includes source code, configuration files, and dependency specifications
# (Excludes files specified in .dockerignore)
COPY . .

# Change ownership of all app files to the non-privileged user
# This ensures the application can read/write files as needed
RUN chown -R appuser:appuser /app

# Copy and set up the entrypoint script for git worktree support
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh && \
    chown appuser:appuser /usr/local/bin/docker-entrypoint.sh

# Switch to the non-privileged user for all subsequent operations
# This improves security by not running as root
USER appuser

# Set up Claude Code configuration directory
RUN mkdir -p /home/appuser/.claude

# Pre-download any ML models or files the agent needs
# This ensures the container is ready to run immediately without downloading
# dependencies at runtime, which improves startup time and reliability
RUN uv run src/agent.py download-files

# Environment variables for Claude Code
# Authentication: Provide ONE of these at runtime:
#   - CLAUDE_CODE_OAUTH_TOKEN: Use your Claude subscription (Pro/Max/Team)
#   - ANTHROPIC_API_KEY: Use pay-as-you-go API billing
# CLAUDE_CODE_SKIP_FIRST_RUN_NOTICE skips the interactive setup
ENV CLAUDE_CODE_SKIP_FIRST_RUN_NOTICE=1

# Run the application using UV
# UV will activate the virtual environment and run the agent.
# The "start" command tells the worker to connect to LiveKit and begin waiting for jobs.
# Note: We stay in /app so uv can find its venv. Claude's cwd is set to /workspace in code.
WORKDIR /app
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["uv", "run", "src/agent.py", "start"]
