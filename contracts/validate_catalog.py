#!/usr/bin/env python3
"""Startup-PDF Catalog and Contract Integrity Validator Forwarder.

Enables invocation via:
  python contracts/validate_catalog.py
as specified in Phase 4 requirements.
"""

import sys
from pathlib import Path

# Add repo root to sys.path and invoke scripts.validate_catalog
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.validate_catalog import validate_catalog

if __name__ == "__main__":
    sys.exit(validate_catalog())
