"""Encrypted export round-trip and failure modes."""

import pytest

from engine import crypto


KEY = b"k" * 32


def test_round_trip():
    payload = {"records": [{"date": "2026-11-16"}], "totals": {"calls": 3}}
    out = crypto.encrypt(payload, KEY)
    assert out.startswith(crypto.MAGIC)
    assert crypto.decrypt(out, KEY) == payload


def test_wrong_key_fails_loudly():
    out = crypto.encrypt({"x": 1}, KEY)
    with pytest.raises(SystemExit, match="wrong key"):
        crypto.decrypt(out, b"j" * 32)


def test_tampered_artifact_fails():
    out = bytearray(crypto.encrypt({"x": 1}, KEY))
    out[-1] ^= 1
    with pytest.raises(SystemExit, match="wrong key|tampered"):
        crypto.decrypt(bytes(out), KEY)


def test_bad_magic_rejected():
    with pytest.raises(SystemExit, match="not an eng-journal"):
        crypto.decrypt(b"NOPE" + b"0" * 40, KEY)


def test_init_key_is_owner_only(tmp_path):
    path = tmp_path / "key"
    crypto.init_key(path)
    assert len(path.read_bytes()) == 32
    assert path.stat().st_mode & 0o777 == 0o600
