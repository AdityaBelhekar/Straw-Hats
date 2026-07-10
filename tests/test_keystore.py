"""Tests for the encrypted keystore (SHIP_PRD_V2 §18)."""
from __future__ import annotations

from cryptography.fernet import Fernet

from straw_hats.security.keystore import EncryptedKeystore


class TestKeystore:
    def test_set_get_roundtrip(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        ks.set("anthropic", "sk-secret-123")
        assert ks.get("anthropic") == "sk-secret-123"
        assert ks.has("anthropic")

    def test_missing_key(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        assert ks.get("nope") is None
        assert not ks.has("nope")

    def test_encrypted_at_rest(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        ks.set("openai", "sk-plaintext-value")
        raw = (tmp_path / "keystore.enc").read_bytes()
        # The secret must not appear in cleartext on disk.
        assert b"sk-plaintext-value" not in raw

    def test_persists_across_instances(self, tmp_path) -> None:
        EncryptedKeystore(base_dir=tmp_path).set("google", "gk-1")
        # A fresh instance reuses the same master key + store.
        assert EncryptedKeystore(base_dir=tmp_path).get("google") == "gk-1"

    def test_delete(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        ks.set("x", "1")
        assert ks.delete("x")
        assert not ks.has("x")
        assert not ks.delete("x")  # already gone

    def test_names(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        ks.set("b", "1")
        ks.set("a", "2")
        assert ks.names() == ["a", "b"]

    def test_wrong_master_key_yields_empty(self, tmp_path) -> None:
        ks = EncryptedKeystore(base_dir=tmp_path)
        ks.set("a", "1")
        # Replace with a valid but different key — decryption fails, so the
        # store reads as empty rather than crashing.
        (tmp_path / "keystore.key").write_bytes(Fernet.generate_key())
        ks2 = EncryptedKeystore(base_dir=tmp_path)
        assert ks2.names() == []
