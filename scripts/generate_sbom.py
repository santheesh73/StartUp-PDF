#!/usr/bin/env python3
"""Writes the libraries of each app as CycloneDX files to the folder sbom/ (not in Git)."""

import json
from datetime import UTC, datetime

from check_licences import ROOT, mobile_libraries, python_libraries, website_libraries


def main() -> None:
    folder = ROOT / "sbom"
    folder.mkdir(exist_ok=True)
    for app, kind, libraries in (
        ("backend", "pypi", python_libraries()), ("website", "npm", website_libraries()),
        ("mobile", "pub", mobile_libraries()),
    ):
        (folder / f"{app}-cyclonedx.json").write_text(json.dumps({
            "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {
                "timestamp": datetime.now(UTC).isoformat(),
                "component": {"type": "application", "name": f"startup-pdf-{app}"},
            },
            "components": [{
                "type": "library", "name": name, "version": version,
                "purl": f"pkg:{kind}/{name}@{version}",
                "licenses": [{"license": {"name": licence}}] if licence else [],
            } for name, version, licence in libraries],
        }, indent=2), encoding="utf-8")
        print(f"sbom/{app}-cyclonedx.json: {len(libraries)} libraries")


if __name__ == "__main__":
    main()
