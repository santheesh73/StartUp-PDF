# Startup-PDF Processing Backend

FastAPI asynchronous PDF processing backend service.

## Architectural Boundaries

- **Decoupled Service:** Powers online website workspace processing and heavy conversions. Local mobile operations do **not** depend on this backend.
- **Contract Driven:** Implements the OpenAPI contract defined in `contracts/openapi.yaml`.
- **Engine Isolation:** PDF manipulation commands are delegated through the `BackendPdfEngine` abstract interface.
- **Privacy Safe:** Zero storage of customer passwords, unencrypted tokens, or plaintext document logs.

## Directory Structure

```text
backend/
├── app/
│   ├── main.py                  # FastAPI application entrypoint
│   ├── api/
│   │   └── v1/
│   │       ├── api.py           # V1 route aggregator
│   │       └── endpoints/
│   │           ├── health.py    # Honest service health & engine status
│   │           ├── jobs.py      # Contract-compliant job management
│   │           └── tools.py     # 33-tool catalog list endpoint
│   ├── core/
│   │   ├── config.py            # Pydantic environment configuration
│   │   └── logging.py           # Privacy-safe logging formatter
│   ├── engines/
│   │   ├── interfaces/          # Abstract engine definitions
│   │   └── adapters/            # Phase 1 baseline engine adapter
│   └── schemas/                 # Pydantic schemas (Health, Job, Tool, Error)
├── tests/                       # Pytest test suite
└── pyproject.toml               # Python package and dependency configuration
```

## Setup & Verification

```bash
# 1. Create and activate virtual environment
python -m venv .venv

# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

# 2. Install dependencies
pip install -e ".[dev]"

# Optional: install LibreOffice for full-quality Office to PDF conversion, for example
# sudo apt-get install libreoffice-writer libreoffice-calc libreoffice-impress
# Without it, the converters fall back to text only and their tests are skipped.

# 3. Run lint checks
ruff check .

# 4. Run type checks
mypy app

# 5. Execute test suite
pytest

# 6. Run development server
uvicorn app.main:app --reload --port 8000
```
