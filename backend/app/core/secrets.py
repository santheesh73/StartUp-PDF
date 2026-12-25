"""Encryption of job parameters. They can hold passwords, private keys and private text."""

import hashlib
import hmac
import json
import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import settings


class SecretsUnavailable(Exception):
    """The parameters cannot be decrypted, for example because the key was changed."""


def _master_key() -> str:
    if settings.JOB_SECRETS_KEY:
        return settings.JOB_SECRETS_KEY
    # Development only (production refuses to start without a key): the API and the worker
    # are two programs and need the same key, so it is kept next to the database.
    path = Path(settings.DB_PATH).resolve().parent / ".dev_job_secrets_key"
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(f"{path.name}.{secrets.token_hex(4)}")
    if not path.is_file():
        with os.fdopen(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            file.write(secrets.token_urlsafe(48))
        try:
            os.link(fresh, path)  # Fails if another program was first
        except FileExistsError:
            pass
        finally:
            fresh.unlink()
    return path.read_text()


@lru_cache(maxsize=16)
def _derive(master: str, purpose: str) -> bytes:
    info = f"startup-pdf {purpose}".encode()
    return HKDF(hashes.SHA256(), 32, None, info).derive(master.encode())


def encrypt(job_id: str, parameters: dict[str, Any]) -> bytes:
    nonce = os.urandom(12)
    data = json.dumps(parameters).encode()
    return nonce + AESGCM(_derive(_master_key(), "job parameters")).encrypt(
        nonce, data, job_id.encode()
    )


def decrypt(job_id: str, data: bytes) -> dict[str, Any]:
    try:
        plain = AESGCM(_derive(_master_key(), "job parameters")).decrypt(
            data[:12], data[12:], job_id.encode()
        )
    except InvalidTag as err:
        raise SecretsUnavailable from err
    result: dict[str, Any] = json.loads(plain)
    return result


def fingerprint(value: object) -> str:
    """A keyed hash. Nobody without the key can test guesses, for example of a password."""
    data = json.dumps(value, sort_keys=True).encode()
    return hmac.new(_derive(_master_key(), "fingerprints"), data, hashlib.sha256).hexdigest()
