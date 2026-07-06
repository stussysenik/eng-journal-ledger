"""Integrity + reconciliation + ingest tests. Run: `python -m pytest tests/`.

The engine is dependency-free, so these run without rich.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import ledger, integrity  # noqa: E402


def _rec(source, model, cost, inp=0, out=0, date="2026-05-01", time="12:00:00"):
    return {
        "source": source, "date": date, "time": time, "project": "p",
        "model": model, "model_short": model,
        "input_tokens": inp, "output_tokens": out, "cache_read": 0,
        "cache_write_5m": 0, "cache_write_1h": 0,
        "cost": cost, "cost_without_cache": cost, "cache_savings": 0.0,
    }


def _cache(records):
    return {"records": records, "flagged": [], "coverage": {"opencode": {
        "first": "2026-05-01", "last": "2026-05-01", "count": len(records), "measured": True}}}


# --- pricing coverage / integrity -----------------------------------------

def test_free_tier_zero_spend_real_value():
    """deepseek-v4-flash-free derives value from its paid sibling in the data."""
    recs = [
        _rec("opencode", "deepseek-v4-flash", cost=1.55, inp=500_000, out=500_000),
        _rec("opencode", "deepseek-v4-flash-free", cost=0.0, inp=500_000, out=500_000),
    ]
    net = ledger.net_position(_cache(recs))
    ds = net["providers"]["deepseek"]
    assert ds["spend"] > 0                      # the paid record contributes spend
    assert ds["value"] > ds["spend"]            # free sibling adds value at $0 spend
    assert "deepseek-v4-flash" in net["derived"]
    assert net["derived"]["deepseek-v4-flash"]["value"] > 0


def test_unpriced_model_is_flagged_not_zeroed():
    """A free model with NO metered sibling is flagged, never silent $0 value."""
    recs = [_rec("opencode", "nemotron-3-super-free", cost=0.0, inp=100_000, out=100_000)]
    v, _ms, basis = ledger.classify_record(recs[0], ledger.blended_rates(recs))
    assert v is None
    assert basis == "unmeasured-free"
    net = ledger.net_position(_cache(recs))
    assert net["providers"]["nemotron"]["has_unmeasured"] is True


def test_claude_unpriced_model_fails_integrity():
    """A Claude model absent from the pricing table must fail the build."""
    recs = [_rec("claude", "claude-nonexistent-9", cost=0.0)]
    fails = integrity.check(_cache(recs))
    assert any("claude-nonexistent-9" in f for f in fails)


def test_priced_claude_model_passes_integrity():
    recs = [_rec("claude", "claude-haiku-4-5-20251001", cost=0.01, inp=1000, out=1000)]
    fails = integrity.check(_cache(recs))
    assert fails == []


# --- reconciliation --------------------------------------------------------

def test_totals_reconcile_to_records():
    recs = [
        _rec("opencode", "deepseek-v4-pro", cost=10.0, inp=1_000_000, out=1_000_000),
        _rec("opencode", "glm-5.1", cost=5.0, inp=500_000, out=500_000),
    ]
    net = ledger.net_position(_cache(recs))
    assert abs(net["totals"]["value"] - 15.0) < 1e-9
    assert abs(net["totals"]["spend"] - 15.0) < 1e-9
    assert integrity.check(_cache(recs)) == []


# --- granularity -----------------------------------------------------------

def test_monthly_rollup_buckets_by_month():
    recs = [
        _rec("opencode", "glm-5", cost=1.0, inp=1000, out=1000, date="2026-04-10"),
        _rec("opencode", "glm-5", cost=1.0, inp=1000, out=1000, date="2026-05-10"),
        _rec("opencode", "glm-5", cost=1.0, inp=1000, out=1000, date="2026-05-20"),
    ]
    buckets = ledger.rollup(recs, "month")
    assert set(buckets.keys()) == {"2026-04", "2026-05"}
    assert buckets["2026-05"]["count"] == 2


def test_second_granularity_is_call_timeline():
    recs = [
        _rec("opencode", "glm-5", cost=1.0, inp=1000, out=1000, time="12:00:01"),
        _rec("opencode", "glm-5", cost=1.0, inp=1000, out=1000, time="12:00:02"),
    ]
    buckets = ledger.rollup(recs, "second")
    assert len(buckets) == 2  # each call is its own entry
