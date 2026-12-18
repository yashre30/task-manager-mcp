FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TASKS_DB_PATH=/data/tasks.db

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY task_manager ./task_manager

RUN useradd --create-home appuser \
    && mkdir -p /data \
    && chown appuser /data
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "uvicorn task_manager.http_app:app --host 0.0.0.0 --port ${PORT:-8000}"]