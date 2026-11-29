"""All harnesses are consolidated into one registry."""

from engine import ingest


def test_kimi_registered_as_measurable():
    assert ("kimi", True) in ingest.SOURCES
    assert [s["source"] for s in ingest.enumerate_sources()] == [
        "claude", "opencode", "gemini", "codex", "kimi",
    ]


def test_all_five_parsers_are_synced(monkeypatch):
    called = []

    def fake_sync(state):
        called.append("called")
        return [], []

    for name in ("claude", "opencode", "kimi"):
        monkeypatch.setattr(getattr(ingest, f"{name}_parser"), "sync", fake_sync)
    monkeypatch.setattr(ingest.opencode_v2, "sync", fake_sync)
    assert ingest._parse_measurable() == []
    assert len(called) == 4
