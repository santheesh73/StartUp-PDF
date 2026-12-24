"""Generate CycloneDX 1.5 SBOM artifacts for Backend, Website, and Mobile."""

import importlib.metadata
import json
import pathlib
import re
from datetime import UTC, datetime


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    out_dir = repo_root / "docs" / "release" / "sbom"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).isoformat()

    # 1. Python backend SBOM from installed package metadata
    py_deps = [
        "fastapi",
        "uvicorn",
        "pydantic",
        "pydantic-settings",
        "python-multipart",
        "cryptography",
        "pillow",
        "lxml",
        "openpyxl",
        "pdfplumber",
        "pypdfium2",
        "python-docx",
        "python-pptx",
        "httpx",
        "pytest",
        "ruff",
        "mypy",
    ]
    py_comps = []
    for name in py_deps:
        try:
            dist = importlib.metadata.distribution(name)
            meta = dist.metadata
            pkg_name = meta["Name"]
            lic = meta.get("License") or meta.get("License-Expression") or "See package metadata"
            py_comps.append(
                {
                    "type": "library",
                    "name": pkg_name,
                    "version": dist.version,
                    "purl": f"pkg:pypi/{pkg_name.lower()}@{dist.version}",
                    "licenses": [{"license": {"name": lic.splitlines()[0][:80]}}],
                }
            )
        except Exception:
            pass

    (out_dir / "backend-cyclonedx.json").write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.5",
                "version": 1,
                "metadata": {
                    "timestamp": ts,
                    "component": {
                        "type": "application",
                        "name": "startup-pdf-backend",
                        "version": "0.1.0",
                    },
                },
                "components": py_comps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Website Node.js SBOM from package-lock.json
    lock = json.loads((repo_root / "website" / "package-lock.json").read_text(encoding="utf-8"))
    web_comps = []
    for pkg_path, info in lock.get("packages", {}).items():
        if not pkg_path.startswith("node_modules/"):
            continue
        name = pkg_path[len("node_modules/") :]
        if "node_modules/" in name:
            continue
        ver = info.get("version", "unknown")
        lic = info.get("license", "UNKNOWN")
        web_comps.append(
            {
                "type": "library",
                "name": name,
                "version": ver,
                "purl": f"pkg:npm/{name}@{ver}",
                "licenses": [{"license": {"id": lic}}] if isinstance(lic, str) else [],
            }
        )

    (out_dir / "website-cyclonedx.json").write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.5",
                "version": 1,
                "metadata": {
                    "timestamp": ts,
                    "component": {
                        "type": "application",
                        "name": "startup-pdf-website",
                        "version": "0.1.0",
                    },
                },
                "components": web_comps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 3. Mobile Flutter/Dart SBOM from pubspec.lock
    pub_text = (repo_root / "mobile" / "pubspec.lock").read_text(encoding="utf-8")
    mob_comps = []
    cur_name: str | None = None
    cur_ver: str | None = None
    for line in pub_text.splitlines():
        m_name = re.match(r"^  ([a-zA-Z0-9_]+):$", line)
        if m_name:
            if cur_name and cur_ver:
                mob_comps.append(
                    {
                        "type": "library",
                        "name": cur_name,
                        "version": cur_ver,
                        "purl": f"pkg:pub/{cur_name}@{cur_ver}",
                    }
                )
            cur_name = m_name.group(1)
            cur_ver = None
        m_ver = re.match(r'^    version: "([^"]+)"', line)
        if m_ver and cur_name:
            cur_ver = m_ver.group(1)
    if cur_name and cur_ver:
        mob_comps.append(
            {
                "type": "library",
                "name": cur_name,
                "version": cur_ver,
                "purl": f"pkg:pub/{cur_name}@{cur_ver}",
            }
        )

    (out_dir / "mobile-cyclonedx.json").write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.5",
                "version": 1,
                "metadata": {
                    "timestamp": ts,
                    "component": {
                        "type": "application",
                        "name": "startup_pdf_mobile",
                        "version": "0.1.0+1",
                    },
                },
                "components": mob_comps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"SBOM generated -> backend: {len(py_comps)}, "
        f"website: {len(web_comps)}, mobile: {len(mob_comps)}"
    )


if __name__ == "__main__":
    main()
