# Build from the repository root:
#   docker build -f backend/Dockerfile --target api .
#   docker build -f backend/Dockerfile --target worker .

FROM python:3.11-slim AS api
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CATALOG_PATH=/app/contracts/tool-catalog.json
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/app ./app
COPY contracts/tool-catalog.json ./contracts/tool-catalog.json
RUN useradd --system --uid 10001 --create-home app && install -d -o app -g app /app/storage
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM api AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice-writer libreoffice-calc libreoffice-impress \
      tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam \
      chromium default-jre-headless \
      fonts-liberation fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*
# veraPDF decides whether a PDF/A result is valid
ADD --chmod=644 --checksum=sha256:f00c4d2a18dd3af7e9450bc9ac6688726fc4acf1a9d97d52e3e992021e84f93e \
    https://repo1.maven.org/maven2/org/verapdf/apps/cli/1.30.4/cli-1.30.4.jar /opt/verapdf.jar
ENV VERAPDF_PATH=/opt/verapdf.jar CHROMIUM_PATH=/usr/bin/chromium
USER app
HEALTHCHECK NONE
CMD ["python", "-m", "app.worker"]
