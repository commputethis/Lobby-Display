FROM python:3.13-slim
WORKDIR /app
COPY manager/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 lobby \
    && install -d -o lobby -m 0700 /data
COPY manager/ /app/
COPY src/content.py /app/content.py
USER lobby
ENV LOBBY_MANAGER_DATA=/data PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "manager:production_app()"]
