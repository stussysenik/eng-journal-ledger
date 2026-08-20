"""Calendar-period reporting tests. Run: `python -m pytest tests/`.

The point of these is the *comparator*, not the arithmetic: a period report is
only honest if the average it judges each period against excludes the periods
that cannot legitimately be in it (in-progress, or predating the data).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, periods  # noqa: E402

from test_ledger import _rec  # noqa: E402

TODAY = "2026-07-15"


def _cache():
    """Two complete measured months (May, June), a part-elapsed one (July), and a
    flagged-only source reaching back before any measured data existed."""
    records = [
        _rec("opencode", "deepseek-v4-flash", cost=10.0, inp=1000, out=1000, date="2026-05-10"),
        _rec("opencode", "deepseek-v4-flash", cost=20.0, inp=1000, out=1000, date="2026-06-10"),
        _rec("opencode", "deepseek-v4-flash", cost=8.0, inp=1000, out=1000, date="2026-07-05"),
    ]
    flagged = [
        {"source": "codex", "measurable": False, "sessions": 2,
         "dates": ["2026-02-02", "2026-07-02"],
         "first_date": "2026-02-02", "last_date": "2026-07-02", "note": "unmeasured"},
        # a source that genuinely went quiet, long before the data's edge
        {"source": "gemini", "measurable": False, "sessions": 1,
         "dates": ["2026-02-01"],
         "first_date": "2026-02-01", "last_date": "2026-02-01", "note": "unmeasured"},
    ]
    coverage = {
        "opencode": {"first": "2026-05-10", "last": "2026-07-05", "count": 3, "measured": True},
        "codex": {"first": "2026-02-02", "last": "2026-07-02", "count": 2, "measured": False},
        "gemini": {"first": "2026-02-01", "last": "2026-02-01", "count": 1, "measured": False},
    }
    return {"records": records, "flagged": flagged, "coverage": coverage}


# --- calendar arithmetic ---------------------------------------------------

def test_period_keys_and_bounds():
    assert periods.key_of("2026-07-28", "month") == "2026-07"
    assert periods.key_of("2026-07-28", "quarter") == "2026-Q3"
    assert periods.key_of("2026-01-01", "quarter") == "2026-Q1"
    assert periods.key_of("2026-12-31", "quarter") == "2026-Q4"
    assert periods.key_of("2026-07-28", "year") == "2026"

    assert periods.bounds("2026-02", "month") == ("2026-02-01", "2026-02-28")
    assert periods.bounds("2028-02", "month") == ("2028-02-01", "2028-02-29")  # leap
    assert periods.bounds("2026-Q1", "quarter") == ("2026-01-01", "2026-03-31")
    assert periods.bounds("2026-Q4", "quarter") == ("2026-10-01", "2026-12-31")
    assert periods.bounds("2026", "year") == ("2026-01-01", "2026-12-31")


# --- the baseline ----------------------------------------------------------

def test_in_progress_period_is_excluded_from_the_average_it_is_judged_against():
    s = periods.summarize(_cache(), "month", today=TODAY)
    by = {p["key"]: p for p in s["periods"]}

    assert by["2026-07"]["in_progress"] is True
    assert by["2026-07"]["in_baseline"] is False
    assert s["baseline"]["keys"] == ["2026-05", "2026-06"]
    assert s["baseline"]["n"] == 2
    assert s["baseline"]["value"] == 15.0            # (10 + 20) / 2, July excluded


def test_period_predating_the_measured_data_is_unmeasured_not_zero():
    """February has codex sessions only. Averaging it in as $0 would understate
    every other period's comparator — the contract forbids the false zero."""
    s = periods.summarize(_cache(), "month", today=TODAY)
    feb = next(p for p in s["periods"] if p["key"] == "2026-02")

    assert feb["measured"] is False                  # present in the report...
    assert feb["in_baseline"] is False               # ...but never in the average
    assert feb["value_per_day"] is None              # no rate is claimed
    assert feb["vs_avg"] is None
    assert feb["flagged"] == [{"source": "codex", "sessions": 1},
                              {"source": "gemini", "sessions": 1}]
    assert "2026-05" in s["baseline"]["keys"] and "2026-02" not in s["baseline"]["keys"]


def test_comparison_runs_on_the_daily_rate_so_a_part_month_is_judged_fairly():
    """July holds $8 against a $15 average month, yet only 15 of 31 days have
    elapsed. On absolute value it would read as a collapse; on the rate it is
    ahead. The rate is what the report compares."""
    s = periods.summarize(_cache(), "month", today=TODAY)
    jul = next(p for p in s["periods"] if p["key"] == "2026-07")

    assert jul["elapsed_days"] == 15                 # 1st → 15th inclusive
    assert jul["span_days"] == 31
    assert jul["value"] < s["baseline"]["value"]     # behind on the absolute
    assert jul["value_per_day"] == 8.0 / 15
    assert jul["vs_avg"] > 0                         # ahead on the rate
    # baseline rate is per elapsed day of a COMPLETE month: 10/31 and 20/30
    assert s["baseline"]["value_per_day"] == ((10.0 / 31) + (20.0 / 30)) / 2


def test_single_member_baseline_is_labelled_as_not_an_average():
    s = periods.summarize(_cache(), "quarter", today=TODAY)
    assert s["baseline"]["n"] == 1                   # Q2 only; Q1 unmeasured, Q3 in progress
    assert "not yet an average" in s["baseline"]["note"]


def test_no_complete_measured_period_yields_no_baseline_not_a_zero_one():
    s = periods.summarize(_cache(), "year", today=TODAY)
    assert s["baseline"]["n"] == 0
    assert s["baseline"]["value"] is None
    assert "no baseline" in s["baseline"]["note"]
    assert all(p["vs_avg"] is None for p in s["periods"])


# --- provenance ------------------------------------------------------------

def test_periods_reach_back_to_flagged_only_history_and_gaps_are_counted():
    """The report must not begin where the *measured* data begins — the earlier,
    unmeasurable history is part of the record."""
    s = periods.summarize(_cache(), "month", today=TODAY)
    keys = [p["key"] for p in s["periods"]]

    assert keys[0] == "2026-02"                      # codex-only month leads the table
    assert keys == ["2026-02", "2026-05", "2026-06", "2026-07"]
    assert s["empty"] == ["2026-03", "2026-04"]      # gaps reported, not closed silently


def test_a_source_arriving_mid_period_is_narrated():
    s = periods.summarize(_cache(), "month", today=TODAY)
    may = next(p for p in s["periods"] if p["key"] == "2026-05")
    assert "opencode joined 05-10" in may["notes"]


def test_only_a_source_that_actually_went_quiet_is_reported_as_stopping():
    """opencode runs to the data's edge and codex to within 3 days of it — neither
    stopped, that is just the shape of the snapshot. gemini, silent since
    February, genuinely did."""
    s = periods.summarize(_cache(), "month", today=TODAY)
    by = {p["key"]: p for p in s["periods"]}

    assert not any("opencode stops" in n for n in by["2026-07"]["notes"])
    assert not any("codex stops" in n for n in by["2026-07"]["notes"])
    assert "gemini stops 02-01" in by["2026-02"]["notes"]


def test_a_lone_baseline_member_is_not_compared_against_itself():
    """With one complete measured quarter, Q2 IS the baseline. Reporting it as
    '+0% vs average' would dress a tautology up as a finding."""
    s = periods.summarize(_cache(), "quarter", today=TODAY)
    by = {p["key"]: p for p in s["periods"]}

    assert s["baseline"]["n"] == 1
    assert by["2026-Q2"]["vs_avg"] is None            # the baseline itself
    assert by["2026-Q3"]["vs_avg"] is not None        # still measured against it


def test_net_is_marked_a_floor_while_a_provider_value_is_unmeasurable(monkeypatch):
    monkeypatch.setitem(config.SUBSCRIPTIONS, "codex", {
        "default_usd": 200.0, "by_month": {}, "provenance": "test",
    })
    s = periods.summarize(_cache(), "month", today=TODAY)
    jul = next(p for p in s["periods"] if p["key"] == "2026-07")

    assert jul["net_is_floor"] is True
    assert jul["unmeasured_providers"] == ["codex"]
    assert jul["spend"] == 200.0 + 8.0               # codex bills July + opencode's metered cost


def test_every_period_reconciles_with_a_direct_window_of_the_same_cache():
    """The period view is the ledger sliced by the calendar, never a re-derivation."""
    from engine import ledger

    cache = _cache()
    for p in periods.summarize(cache, "month", today=TODAY)["periods"]:
        direct = ledger.net_position(ledger.window(cache, p["since"], p["until"]))
        assert p["value"] == direct["totals"]["value"]
        assert p["spend"] == direct["totals"]["spend"]
        assert p["net"] == direct["totals"]["net"]
