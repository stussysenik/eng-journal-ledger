"""AES-GCM envelope for the versioned ledger artifact.

The key never leaves this machine: ``~/.eng-journal.key`` (0600, gitignored).
The encrypted blob is safe to push to a private remote. ``cryptography`` is
imported lazily so the money engine stays stdlib-only until export is asked for.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

KEY_PATH = Path.home() / ".eng-journal.key"
MAGIC = b"EJ1"
NONCE_LEN = 12


def init_key(path: Path = KEY_PATH) -> Path:
    """Create a 32-byte key with owner-only permissions. Refuses to overwrite."""
    if path.exists():
        raise SystemExit(f"key already exists at {path} — refusing to overwrite it")
    key = os.urandom(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    return path


def load_key(path: Path = KEY_PATH) -> bytes:
    if not path.exists():
        raise SystemExit(f"no key at {path} — run: bin/journal --init-key")
    key = path.read_bytes()
    if len(key) != 32:
        raise SystemExit(f"key at {path} must be 32 bytes, found {len(key)}")
    return key


def _aesgcm(key: bytes):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise SystemExit("cryptography is required for encrypted export: "
                         "python3 -m pip install cryptography") from exc
    return AESGCM(key)


def encrypt(payload: dict, key: bytes | None = None) -> bytes:
    nonce = os.urandom(NONCE_LEN)
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return MAGIC + nonce + _aesgcm(key or load_key()).encrypt(nonce, data, None)


def decrypt(blob: bytes, key: bytes | None = None) -> dict:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + NONCE_LEN + 16:
        raise SystemExit("not an eng-journal encrypted artifact")
    nonce = blob[len(MAGIC):len(MAGIC) + NONCE_LEN]
    ct = blob[len(MAGIC) + NONCE_LEN:]
    try:
        data = _aesgcm(key or load_key()).decrypt(nonce, ct, None)
    except Exception as exc:
        raise SystemExit(f"decrypt failed — wrong key or tampered artifact: {exc}") from exc
    return json.loads(data)
