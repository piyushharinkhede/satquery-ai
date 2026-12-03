FROM node:20-slim AS frontend-build

WORKDIR /workspace/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    DATABASE_PATH=/data/satquery.sqlite3 \
    UPLOAD_DIR=/data/uploads \
    HF_HOME=/data/huggingface \
    YOLO_CONFIG_DIR=/data/ultralytics \
    MAX_UPLOAD_MB=25

COPY requirements.txt ./
RUN pip install --no-cache-dir "torch>=2.2,<3" "torchvision>=0.17,<1" \
      --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && mkdir -p /data \
    && chmod 777 /data

COPY backend/ ./backend/
COPY --from=frontend-build /workspace/frontend/dist ./frontend/dist/

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-7860}"]
