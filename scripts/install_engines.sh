#!/usr/bin/env bash
# Installs the programs that the backend uses, on Debian or Ubuntu with sudo.
# backend/Dockerfile installs the same ones for production.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  libreoffice-writer libreoffice-calc libreoffice-impress \
  tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam \
  default-jre-headless qpdf poppler-utils fonts-liberation fonts-noto-core
python -m playwright install --with-deps chromium

target=${VERAPDF_PATH:-$HOME/verapdf.jar}
curl --fail --location --silent --show-error --output "$target" \
  https://repo1.maven.org/maven2/org/verapdf/apps/cli/1.30.4/cli-1.30.4.jar
echo "f00c4d2a18dd3af7e9450bc9ac6688726fc4acf1a9d97d52e3e992021e84f93e  $target" | sha256sum --check
echo "VERAPDF_PATH=$target" | tee -a "${GITHUB_ENV:-/dev/null}"
