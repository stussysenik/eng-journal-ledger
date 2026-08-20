"""Windowing + subscription-schedule tests. Run: `python -m pytest tests/`.

A windowed report must state the dates it actually covers: records, coverage
and flagged session counts are all clipped together, and a source with nothing
in range drops out rather than reporting its whole-history span.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, ingest, ledger  # noqa: E402

from test_ledger import _rec  # noqa: E402


def _cache():
    """Two measured months plus a flagged source dated once per session."""
    records = [
        _rec("claude", "claude-sonnet-5", cost=1.0, inp=1000, out=1000, date="2026-05-10"),
        _rec("claude", "claude-sonnet-5", cost=2.0, inp=1000, out=1000, date="2026-06-10"),
        _rec("opencode", "deepseek-v4-flash", cost=0.5, inp=1000, out=1000, date="2026-05-11"),
    ]
    flagged = [{
        "source": "codex", "measurable": False, "sessions": 3,
        "dates": ["2026-05-02", "2026-06-02", "2026-07-02"],
        "first_date": "2026-05-02", "last_date": "2026-07-02", "note": "unmeasured",
    }]
    coverage = {
        "claude": {"first": "2026-05-10", "last": "2026-06-10", "count": 2, "measured": True},
        "opencode": {"first": "2026-05-11", "last": "2026-05-11", "count": 1, "measured": True},
        "codex": {"first": "2026-05-02", "last": "2026-07-02", "count": 3, "measured": False},
    }
    return {"records": records, "flagged": flagged, "coverage": coverage}


# --- month arithmetic ------------------------------------------------------

def test_months_between_is_inclusive_and_spans_year_end():
    assert ledger.months_between("2026-05-10", "2026-05-28") == ["2026-05"]
    assert ledger.months_between("2025-11-30", "2026-02-01") == [
        "2025-11", "2025-12", "2026-01", "2026-02"]
    assert ledger.months_between(None, "2026-02-01") == []


# --- subscription schedule -------------------------------------------------

def test_subscription_uses_per_month_override_then_default(monkeypatch):
    monkeypatch.setitem(config.SUBSCRIPTIONS, "claude", {
        "default_usd": 100.0, "by_month": {"2026-06": 200.0}, "provenance": "test",
    })
    assert config.monthly_usd("claude", "2026-05") == 100.0
    assert config.monthly_usd("claude", "2026-06") == 200.0
    total, basis = config.subscription_spend("claude", ["2026-05", "2026-06"])
    assert total == 300.0
    assert "2026-06 $200" in basis          # a mixed schedule itemizes each month


def test_unset_subscription_yields_no_partial_sum(monkeypatch):
    """A partial total would understate the bill — the contract forbids it."""
    monkeypatch.setitem(config.SUBSCRIPTIONS, "claude", {
        "default_usd": None, "by_month": {"2026-05": 100.0}, "provenance": "test",
    })
    total, basis = config.subscription_spend("claude", ["2026-05", "2026-06"])
    assert total is None
    assert basis == "subscription unset"


# --- windowing -------------------------------------------------------------

def test_window_clips_records_coverage_and_flagged_together():
    win = ledger.window(_cache(), since="2026-05-01", until="2026-05-31")

    assert [r["date"] for r in win["records"]] == ["2026-05-10", "2026-05-11"]
    assert win["coverage"]["claude"] == {
        "first": "2026-05-10", "last": "2026-05-10", "count": 1, "measured": True}
    # the flagged source is recounted from its in-range session dates, not inherited
    assert win["flagged"][0]["sessions"] == 1
    assert win["coverage"]["codex"]["count"] == 1
    assert win["coverage"]["codex"]["last"] == "2026-05-02"


def test_window_drops_sources_with_nothing_in_range():
    win = ledger.window(_cache(), since="2026-07-01", until="2026-07-31")
    assert win["records"] == []
    assert set(win["coverage"]) == {"codex"}    # measured sources are gone, codex survives
    assert win["coverage"]["codex"]["count"] == 1


def test_window_bills_the_subscription_only_for_months_in_range(monkeypatch):
    monkeypatch.setitem(config.SUBSCRIPTIONS, "claude", {
        "default_usd": 100.0, "by_month": {}, "provenance": "test",
    })
    full = ledger.net_position(_cache())["providers"]["claude"]
    may = ledger.net_position(ledger.window(_cache(), "2026-05-01", "2026-05-31"))["providers"]["claude"]
    assert full["spend"] == 200.0               # May + June
    assert may["spend"] == 100.0


def test_unwindowed_cache_is_returned_untouched():
    cache = _cache()
    assert ledger.window(cache) is cache


# --- the invariant windowing depends on ------------------------------------

def test_gemini_dates_carry_exactly_one_entry_per_session(tmp_path, monkeypatch):
    """Dating gemini per log event (not per session) would inflate every window."""
    log = tmp_path / "s1" / "logs.json"
    log.parent.mkdir()
    log.write_text(json.dumps([
        {"sessionId": "a", "timestamp": "2026-05-01T10:00:00Z", "type": "user"},
        {"sessionId": "a", "timestamp": "2026-05-01T10:01:00Z", "type": "model"},
        {"sessionId": "a", "timestamp": "2026-05-02T09:00:00Z", "type": "user"},
        {"sessionId": "b", "timestamp": "2026-06-01T10:00:00Z", "type": "user"},
    ]))
    monkeypatch.setattr(ingest, "GEMINI_TMP", tmp_path)

    fl = ingest._gemini_summary()
    assert fl["sessions"] == 2
    assert len(fl["dates"]) == fl["sessions"]
    assert fl["dates"] == ["2026-05-01", "2026-06-01"]   # each session dated at its start
    assert fl["prompts"] == 3
