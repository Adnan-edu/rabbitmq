# Optional worker image (chapter 5.8).
#
# The demo runs workers from the host (scripts/start_workers.sh). This image is
# for scaling horizontally: build it once, then `docker compose up --scale
# worker=N` in the "docker" profile. There is deliberately no container_name so
# scaling is possible.

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY scripts ./scripts

# Default lane; override with -Q via the compose command for other lanes.
CMD ["celery", "-A", "celery_app.app", "worker", \
     "-Q", "default,io", "-n", "worker@%h", "-c", "4", \
     "--max-tasks-per-child=100", "--loglevel=info"]
