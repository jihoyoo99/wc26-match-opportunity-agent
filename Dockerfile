# syntax=docker/dockerfile:1
# Single-service image: stage 1 builds the React UI, stage 2 runs the FastAPI
# backend which serves that built UI plus the API on Render's $PORT.

# --- Stage 1: build the frontend ---
FROM node:20-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: Python runtime ---
FROM python:3.12-slim AS runtime
WORKDIR /app/backend
COPY backend/ ./
RUN pip install --no-cache-dir .
# main.py serves <repo-root>/frontend/dist (parents[2] of app/main.py).
COPY --from=frontend /app/frontend/dist /app/frontend/dist
ENV PYTHONUNBUFFERED=1 PORT=8000
# Render injects $PORT. --app-dir keeps `app` resolving to this source tree so
# the dist path (and the bundled data snapshot) resolve correctly.
CMD ["sh", "-c", "uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT}"]
