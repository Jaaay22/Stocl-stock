FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=10000 \
    STOCL_DATA_DIR=/app/.stocl

WORKDIR /app
RUN groupadd --gid 10001 stocl && \
    useradd --uid 10001 --gid 10001 --create-home stocl

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY static/ ./static/

EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=4s --start-period=15s \
    CMD ["python", "-c", "import os; from urllib.request import urlopen; urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/healthz', timeout=2).close()"]

CMD ["python", "container_start.py"]
