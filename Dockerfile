# Unified single-origin production image (FastAPI API + built React SPA + auto corpus & ONNX index init).
# Guarantees zero CORS errors and zero cross-subdomain cookie issues on Render / Railway / Fly.io.

FROM node:22-alpine AS frontend-build
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

COPY backend ./backend
COPY --from=frontend-build /fe/dist ./frontend/dist
COPY data/corpus ./data/corpus
COPY eval ./eval
COPY scripts ./scripts

RUN mkdir -p /app/data/storage/uploads /app/data/storage/vectors /app/data/storage/models

ENV SQLITE_DB_PATH=/app/data/storage/lextrace.db \
    CORPUS_DIR=/app/data/corpus \
    UPLOAD_DIR=/app/data/storage/uploads \
    VECTOR_INDEX_DIR=/app/data/storage/vectors \
    EMBEDDING_CACHE_DIR=/app/data/storage/models \
    EMBEDDING_ENABLED=true \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import os, urllib.request; p=os.environ.get('PORT','8000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health')" || exit 1

CMD ["sh", "-c", "python scripts/bootstrap_corpus.py && if [ ! -f /app/data/storage/vectors/vectors.npy ]; then python scripts/build_embeddings.py || true; fi && exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
