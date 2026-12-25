#!/usr/bin/env python3
"""Searches the files of the repository and its whole history for keys and passwords.

It prints the place and the kind of what it finds, never the value.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    "private key": r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----\s*[A-Za-z0-9+/]{20}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60})",
    "AWS key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google key": r"\bAIza[A-Za-z0-9_\-]{35}",
    "Groq key": r"\bgsk_[A-Za-z0-9]{40}",
    "OpenAI or Anthropic key": r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32}",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9\-]{20}",
    "Stripe key": r"\b[rs]k_live_[A-Za-z0-9]{20}",
    "signed web token": r"\beyJ[A-Za-z0-9_\-]{15,}\.eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{20}",
    "address with a password": r"\b(?:postgres|postgresql|mysql|mongodb|redis|amqp)(?:\+\w+)?://"
                               r"[^\s:/@]+:[^\s@$<{]+@",
}
SEARCH = re.compile("|".join(f"(?P<k{i}>{p})" for i, p in enumerate(KINDS.values())))
FORBIDDEN_FILES = re.compile(
    r"(^|/)(\.env(\.(?!example)[\w.]+)?|key\.properties|.*\.(jks|keystore|p12|pfx|pem|db|sqlite3?))$"
)


def git(*command: str) -> str:
    return subprocess.run(
        ["git", *command], cwd=ROOT, check=True, capture_output=True
    ).stdout.decode("utf-8", "replace")


def main() -> int:
    found = set()
    for name in git("ls-files").splitlines():
        if FORBIDDEN_FILES.search(name):
            found.add(f"{name}: this kind of file must not be in Git")
    commit = name = ""
    history = git("log", "--all", "-p", "--no-color", "--no-ext-diff", "--format=commit %h")
    for block in re.split(r"^(?=commit [0-9a-f]+$|diff --git )", history, flags=re.M):
        if block.startswith("commit "):
            commit = block.split()[1]
        elif match := re.match(r"diff --git a/.* b/(.*)", block):
            name = match[1]
        added = "\n".join(line[1:] for line in block.splitlines() if line.startswith("+"))
        for match in SEARCH.finditer(added):
            kind = list(KINDS)[next(i for i in range(len(KINDS)) if match[f"k{i}"])]
            found.add(f"{name} in commit {commit}: {kind}")
    print("\n".join(sorted(found)) or "No keys or passwords found.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
