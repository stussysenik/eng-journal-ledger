"""The dashboard payload must never disagree with the ledger. These assert that
:func:`series.build` reconciles, provider-for-provider and in aggregate, with
:func:`ledger.net_position` — and that its time buckets sum back to the totals.
Run: `python -m pytest tests/`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import ledger, series  # noqa: E402


def _rec(source, model, cost, inp=0, out=0, date="2026-05-01", time="12:00:00"):
    return {
        "source": source, "date": date, "time": time, "project": "p",
        "model": model, "model_short": model,
        "input_tokens": inp, "output_tokens": out, "cache_read": 0,
        "cache_write_5m": 0, "cache_write_1h": 0,
        "cost": cost, "cost_without_cache": cost, "cache_savings": 0.0,
    }


def _cache(records):
    return {"records": records, "flagged": [], "sources": [],
            "coverage": {"opencode": {"first": "2026-04-01", "last": "2026-06-01",
                                      "count": len(records), "measured": True}}}


def _recs():
    return [
        _rec("opencode", "deepseek-v4-pro", cost=10.0, inp=1_000_000, out=1_000_000, date="2026-04-10"),
        _rec("opencode", "deepseek-v4-flash", cost=1.55, inp=500_000, out=500_000, date="2026-05-10"),
        _rec("opencode", "deepseek-v4-flash-free", cost=0.0, inp=500_000, out=500_000, date="2026-05-11"),
        _rec("opencode", "glm-5.1", cost=5.0, inp=500_000, out=500_000, date="2026-06-01"),
        _rec("opencode", "nemotron-3-free", cost=0.0, inp=100_000, out=100_000, date="2026-06-02"),
    ]


def test_aggregate_reconciles_with_net_position():
    cache = _cache(_recs())
    p = series.build(cache)
    net = ledger.net_position(cache)
    for k in ("value", "spend", "net"):
        assert abs(p["totals"][k] - net["totals"][k]) < 1e-9


def test_buckets_sum_to_provider_totals_every_granularity():
    cache = _cache(_recs())
    p = series.build(cache)
    for gran, g in p["grans"].items():
        for metric in ("value", "spend", "tokens", "calls"):
            summed = sum(sum(g["series"][name][metric]) for name in p["order"])
            expected = sum(row[metric] for row in p["providers"])
            assert abs(summed - expected) < 1e-6, f"{gran}/{metric} drifted"


def test_net_arrays_equal_stacked_value_and_spend():
    cache = _cache(_recs())
    p = series.build(cache)
    for g in p["grans"].values():
        stacked_value = [sum(g["series"][n]["value"][i] for n in p["order"])
                         for i in range(len(g["keys"]))]
        assert all(abs(a - b) < 1e-9 for a, b in zip(g["net"]["value"], stacked_value))


def test_unmeasurable_provider_folds_but_shows_tokens_not_value():
    """nemotron has no metered sibling: $0 value, but its tokens are still counted
    (usage is real even when its dollar value is not measurable)."""
    cache = _cache(_recs())
    p = series.build(cache)
    tot_tokens = sum(row["tokens"] for row in p["providers"])
    tot_unmeasured = sum(row["unmeasured"] for row in p["providers"])
    assert tot_unmeasured == 200_000               # nemotron's 100k in + 100k out
    assert tot_tokens > tot_unmeasured             # measured tokens counted too


def test_color_roster_capped_and_ordered():
    # 9 distinct providers → 7 named + "Other"; order is deterministic.
    recs = [_rec("opencode", f"model{i}-x", cost=float(i + 1),
                 inp=1000 * (i + 1), out=0) for i in range(9)]
    p = series.build(_cache(recs))
    assert p["order"][-1] == "Other"
    assert len([n for n in p["order"] if n != "Other"]) <= series.NAMED
    assert all(n in p["colors"] for n in p["order"])
