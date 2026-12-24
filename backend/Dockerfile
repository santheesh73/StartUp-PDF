FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Build from the repository root: docker build -f backend/Dockerfile .
COPY backend/pyproject.toml backend/README.md ./
COPY backend/app ./app
COPY contracts/tool-catalog.json ./contracts/tool-catalog.json
ENV CATALOG_PATH=/app/contracts/tool-catalog.json

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir . && \
    mkdir -p /app/storage/uploads /app/storage/intermediates /app/storage/outputs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
