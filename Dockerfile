# Dockerfile - how to build the app into one container image.
# It has two "stages": first build the React page with Node,
# then copy the finished files into a small Python image.

# ---------- Stage 1: build the React frontend ----------
FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build                      # creates /frontend/dist


# ---------- Stage 2: the Python app that actually runs ----------
FROM python:3.13-slim

# Print Python logs straight away, and don't write .pyc files.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # Both SQLite databases live in /data, which docker-compose mounts as a volume.
    DATABASE_PATH=/data/refunds.db \
    CHECKPOINT_PATH=/data/checkpoints.db \
    PORT=8000

WORKDIR /app

# Install Python packages first (this layer is cached until requirements change).
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the app code and the built React page.
COPY config.py auth.py database.py money.py nodes.py graph.py main.py reset_demo.py ./
COPY --from=frontend /frontend/dist ./frontend/dist

# Run as a normal user, not root (safer), and let it write to /data.
RUN useradd --create-home appuser && mkdir -p /data && chown appuser /data
USER appuser
# There is no VOLUME line here on purpose: Railway does not allow it.
# The persistent volume is attached to /data from outside instead
# (by docker-compose.yml, or in the Railway dashboard).

EXPOSE 8000

# Docker checks /health every 30 s; the container shows "unhealthy" if it fails.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health', timeout=4)"

# Hosting services often choose the port for us through $PORT.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
