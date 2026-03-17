# ── Stage 1: Build the React frontend ────────────────────────────────────────
FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
# VITE_API_URL is empty so the frontend uses its own origin for /api/* requests
RUN npm run build

# ── Stage 2: Python runtime ───────────────────────────────────────────────────
FROM --platform=linux/amd64 python:3.12-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    make \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy all project files
COPY . .

# Copy built frontend into a location the backend can serve
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

# Runtime data directories (will be mounted / populated at runtime)
RUN mkdir -p emails filtered_emails summaries pdf_gen_data excel_reports reports

ENV PORT=8080
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE $PORT

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:$PORT/health || exit 1

# Run the FastAPI backend; static files are served by a reverse proxy in front
CMD uvicorn backend.main:app --host 0.0.0.0 --port $PORT
