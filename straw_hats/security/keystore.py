"""Encrypted keystore for API keys (SHIP_PRD_V2 §18).

Secrets are encrypted at rest with Fernet (AES-128-CBC + HMAC). The master key
lives in a separate file with owner-only permissions, so the encrypted store
and its key are never the same artifact. This is local-first: nothing leaves
the machine.
"""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.security.keystore")


class EncryptedKeystore:
    """A small encrypted key→secret map backed by two files."""

    def __init__(self, base_dir: Path | None = None) -> None:
        base = base_dir or (Path.home() / ".straw_hats")
        base.mkdir(parents=True, exist_ok=True)
        self.key_path = base / "keystore.key"
        self.store_path = base / "keystore.enc"
        self._fernet = Fernet(self._load_or_create_master_key())

    # -- master key --------------------------------------------------------

    def _load_or_create_master_key(self) -> bytes:
        if self.key_path.exists():
            return self.key_path.read_bytes()
        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        _lock_down(self.key_path)
        log.info("Generated new keystore master key")
        return key

    # -- storage -----------------------------------------------------------

    def _read_all(self) -> dict[str, str]:
        if not self.store_path.exists():
            return {}
        try:
            plaintext = self._fernet.decrypt(self.store_path.read_bytes())
            return json.loads(plaintext.decode("utf-8"))
        except (InvalidToken, json.JSONDecodeError):
            log.warning("Keystore unreadable (bad key or corruption)")
            return {}

    def _write_all(self, data: dict[str, str]) -> None:
        token = self._fernet.encrypt(json.dumps(data).encode("utf-8"))
        self.store_path.write_bytes(token)
        _lock_down(self.store_path)

    # -- public API --------------------------------------------------------

    def set(self, name: str, secret: str) -> None:
        data = self._read_all()
        data[name] = secret
        self._write_all(data)
        log.info(f"Stored secret for '{name}'")

    def get(self, name: str) -> str | None:
        return self._read_all().get(name)

    def has(self, name: str) -> bool:
        return name in self._read_all()

    def delete(self, name: str) -> bool:
        data = self._read_all()
        if name in data:
            del data[name]
            self._write_all(data)
            return True
        return False

    def names(self) -> list[str]:
        return sorted(self._read_all().keys())


def _lock_down(path: Path) -> None:
    """Best-effort owner-only permissions (no-op where unsupported)."""
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        pass
