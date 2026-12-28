# Unified single-origin production image (FastAPI API + built React SPA + pre-baked corpus & ONNX index).
# Pre-building SQLite + ONNX vectors at BUILD time makes Render Free/Starter boot in <2 seconds
# instead of timing out while downloading/embedding on 0.1 vCPU at startup!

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

RUN mkdir -p /app/data/storage/uploads /app/data/storage/vectors /app/data/storage/models /app/data/seed/vectors /app/data/seed/models

ENV SQLITE_DB_PATH=/app/data/seed/lextrace.db \
    CORPUS_DIR=/app/data/corpus \
    UPLOAD_DIR=/app/data/storage/uploads \
    VECTOR_INDEX_DIR=/app/data/seed/vectors \
    EMBEDDING_CACHE_DIR=/app/data/seed/models \
    EMBEDDING_ENABLED=true \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000

# Pre-build statutory SQLite+FTS5 DB and local ONNX BGE-small vector index at image BUILD time!
RUN python scripts/bootstrap_corpus.py --reset && python scripts/build_embeddings.py

# Runtime storage points to /app/data/storage (persistent volume if attached, instant seed copy if empty)
ENV SQLITE_DB_PATH=/app/data/storage/lextrace.db \
    VECTOR_INDEX_DIR=/app/data/storage/vectors \
    EMBEDDING_CACHE_DIR=/app/data/storage/models

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; p=os.environ.get('PORT','8000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health')" || exit 1

CMD ["sh", "-c", "if [ ! -f /app/data/storage/lextrace.db ]; then cp /app/data/seed/lextrace.db /app/data/storage/lextrace.db; fi && if [ ! -f /app/data/storage/vectors/vectors.npy ]; then cp -r /app/data/seed/vectors/. /app/data/storage/vectors/; fi && if [ ! -d /app/data/storage/models ] || [ -z \"$(ls -A /app/data/storage/models 2>/dev/null)\" ]; then cp -r /app/data/seed/models/. /app/data/storage/models/; fi && exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
