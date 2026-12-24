#!/usr/bin/env python3
"""Write contracts/openapi.yaml from the backend: python scripts/generate_openapi.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.contract import contract_yaml  # noqa: E402

if __name__ == "__main__":
    (ROOT / "contracts" / "openapi.yaml").write_text(contract_yaml(), encoding="utf-8")
    print("Wrote contracts/openapi.yaml")
