"""Encrypts channel-manager credentials before they are stored."""

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings


def _fernet() -> Fernet:
    s = get_settings()
    key = s.secret_key or base64.urlsafe_b64encode(hashlib.sha256(("rd-secrets:" + s.jwt_secret).encode()).digest()).decode()
    return Fernet(key.encode())


def seal(data: dict) -> str:
    return _fernet().encrypt(json.dumps(data).encode()).decode()


def unseal(blob: str | None) -> dict:
    if not blob:
        return {}
    try:
        return json.loads(_fernet().decrypt(blob.encode()))
    except InvalidToken:
        return {}
