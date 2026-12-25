#!/usr/bin/env python3
"""Lists every library of the three apps and fails on AGPL, GPL and unknown licences.

Needs the installed dependencies: the Python environment of the backend, and for the mobile app
the result of `flutter pub get`. The website is read from its lock file.
"""

import importlib.metadata
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]

# "Lesser" and "Library" GPL are allowed: nothing here changes or copies those libraries
BANNED = re.compile(r"\bA?GPL|(?<!Lesser )(?<!Library )General Public License|Affero", re.I)
ALLOWED_BY_CHOICE = re.compile(r"\bOR\b", re.I)  # Of several licences, we choose the free one
BANNED_NAMES = re.compile(r"^(pymupdf\w*|mupdf|fitz|pdf2docx|ghostscript)$", re.I)

Library = tuple[str, str, str]  # Name, version, licence


def python_libraries() -> list[Library]:
    found = []
    lock = (ROOT / "backend/requirements.lock").read_text(encoding="utf-8")
    for name, version, marker in re.findall(r"^([\w.\-]+)==([^\s;]+)(?: ; (.+))?$", lock, re.M):
        try:
            info = importlib.metadata.metadata(name)
        except importlib.metadata.PackageNotFoundError:
            found.append((name, version, f"Not installed here ({marker})" if marker else ""))
            continue
        kinds = [c.split(" :: ")[-1] for c in info.get_all("Classifier") or []
                 if c.startswith("License ::") and c != "License :: OSI Approved"]
        text = info.get("License-Expression") or ", ".join(kinds)
        found.append((name, version, text or (info.get("License") or "").strip()[:60]))
    return found


def website_libraries() -> list[Library]:
    lock = json.loads((ROOT / "website/package-lock.json").read_text(encoding="utf-8"))
    return sorted({
        (path.rpartition("node_modules/")[2], info.get("version", ""), str(info.get("license", "")))
        for path, info in lock["packages"].items() if "node_modules/" in path
    })


def mobile_libraries() -> list[Library]:
    config = ROOT / "mobile/.dart_tool/package_config.json"
    lock = (ROOT / "mobile/pubspec.lock").read_text(encoding="utf-8")
    versions = dict(re.findall(r'^  (\w+):\n(?:    .*\n)*?    version: "([^"]+)"', lock, re.M))
    folders = {}
    if config.exists():
        for package in json.loads(config.read_text(encoding="utf-8"))["packages"]:
            folders[package["name"]] = Path(unquote(urlparse(package["rootUri"]).path))
    found = []
    for name, version in versions.items():
        folder = folders.get(name)
        # Parts of the Flutter SDK have no file of their own
        places = [folder, *folder.parents][:4] if folder else []
        text = next((p.read_text(encoding="utf-8", errors="replace")
                     for d in places for p in (d / "LICENSE",) if p.is_file()), "")
        found.append((name, version, licence_of(text)))
    return found


def licence_of(text: str) -> str:
    """Name a licence by its text."""
    flat = " ".join(text.split())
    for words, name in (
        ("Mozilla Public License", "MPL-2.0"),  # First, because it mentions the GNU licences
        ("GNU AFFERO GENERAL PUBLIC", "AGPL"), ("GNU LESSER GENERAL PUBLIC", "LGPL"),
        ("GNU GENERAL PUBLIC LICENSE", "GPL"),
        ("Apache License", "Apache-2.0"), ("Permission is hereby granted, free of charge", "MIT"),
        ("Redistribution and use in source and binary forms", "BSD"),
    ):
        if words.lower() in flat.lower():
            return name
    return ""


def problems(libraries: list[Library]) -> list[str]:
    wrong = []
    for name, version, licence in libraries:
        if BANNED_NAMES.match(name):
            wrong.append(f"{name} {version} is banned")
        elif not licence or licence.upper() in ("UNKNOWN", "UNLICENSED"):
            wrong.append(f"{name} {version} does not name its licence")
        elif BANNED.search(licence) and not ALLOWED_BY_CHOICE.search(licence):
            wrong.append(f"{name} {version} has the licence {licence}")
    return wrong


def main() -> int:
    wrong = []
    for app, libraries in (
        ("backend", python_libraries()), ("website", website_libraries()),
        ("mobile", mobile_libraries()),
    ):
        print(f"{app}: {len(libraries)} libraries")
        if "--list" in sys.argv:
            print("\n".join(f"  {' | '.join(library)}" for library in libraries))
        wrong += [f"{app}: {text}" for text in problems(libraries)]
    print("\n".join(wrong) or "No AGPL, GPL or unknown licences.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
