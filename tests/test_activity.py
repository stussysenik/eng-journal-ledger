"""Activity engine: honest time proxies over the existing record cache."""

from engine import activity


def rec(date, time, source="claude", project="p", model="m", tokens=10):
    return {
        "date": date, "time": time, "source": source, "project": project,
        "model": model, "input_tokens": tokens, "output_tokens": 0,
        "cache_read": 0, "cache_write_5m": 0, "cache_write_1h": 0,
        "cost": 0.0,
    }


def cache(records, flagged=None):
    dates = [r["date"] for r in records]
    cov = {}
    for r in records:
        cov.setdefault(r["source"], []).append(r["date"])
    coverage = {s: {"first": min(d), "last": max(d), "count": len(d), "measured": True}
                for s, d in cov.items()}
    for f in flagged or []:
        coverage[f["source"]] = {"first": f["first_date"], "last": f["last_date"],
                                 "count": f["sessions"], "measured": False}
    return {"records": records, "flagged": flagged or [], "coverage": coverage,
            "sources": []}


def test_span_is_measured_first_to_last():
    c = cache([rec("2026-11-16", "10:00:00"), rec("2026-11-16", "10:30:00"),
               rec("2026-11-16", "11:00:00")])
    out = activity.summarize(c, gran="day")
    assert out["buckets"]["2026-11-16"]["span_minutes"] == 60.0


def test_active_windows_use_declared_gap():
    # 5 min apart -> active; 20 min apart -> two windows
    c = cache([rec("2026-11-16", "10:00:00"), rec("2026-11-16", "10:05:00"),
               rec("2026-11-16", "10:25:00")])
    b = activity.summarize(c, gran="day")["buckets"]["2026-11-16"]
    assert b["active_minutes"] == 5.0
    assert b["span_minutes"] == 25.0
    assert b["active_gap_min"] == activity.ACTIVE_GAP_MIN


def test_session_gap_splits_spans():
    c = cache([rec("2026-11-16", "10:00:00"), rec("2026-11-16", "11:00:00")])
    b = activity.summarize(c, gran="day")["buckets"]["2026-11-16"]
    assert b["span_minutes"] == 0.0  # 60 min > 30 min session gap
    assert b["sessions"] == 2


def test_span_never_below_active():
    c = cache([rec("2026-11-16", "10:00:00"), rec("2026-11-16", "10:04:00"),
               rec("2026-11-16", "10:20:00")])
    b = activity.summarize(c, gran="day")["buckets"]["2026-11-16"]
    assert b["span_minutes"] >= b["active_minutes"]


def test_flagged_sources_have_no_minutes():
    fl = [{"source": "gemini", "sessions": 2, "dates": ["2026-11-16", "2026-11-17"],
           "first_date": "2026-11-16", "last_date": "2026-11-17", "note": "prompts only"}]
    c = cache([], fl)
    out = activity.summarize(c, gran="day")
    assert out["buckets"]["2026-11-16"]["span_minutes"] == 0.0
    assert out["buckets"]["2026-11-16"]["flagged_sessions"] == 1
    assert "unmeasured" in out["buckets"]["2026-11-16"]["time_note"]


def test_weekly_sums_reconcile_to_all_time():
    c = cache([rec("2026-11-16", "10:00:00"), rec("2026-11-16", "10:04:00"),
               rec("2026-11-18", "09:00:00"), rec("2026-11-18", "09:03:00")])
    w = activity.summarize(c, gran="week")
    a = activity.summarize(c, gran="all")
    for k in ("span_minutes", "active_minutes", "calls", "tokens"):
        assert sum(b[k] for b in w["buckets"].values()) == a["totals"][k]


def test_window_clips_activity_and_coverage():
    c = cache([rec("2026-11-01", "10:00:00"), rec("2026-11-16", "10:00:00")])
    out = activity.summarize(c, gran="week", since="2026-11-15", until="2026-11-30")
    assert out["totals"]["calls"] == 1
    assert out["coverage"]["claude"]["first"] == "2026-11-16"


def test_narrative_names_project_model_source():
    c = cache([rec("2026-11-16", "10:00:00", project="eng-journal", model="opus")])
    b = activity.summarize(c, gran="day")["buckets"]["2026-11-16"]
    text = activity.narrative(b)
    assert "eng-journal" in text and "opus" in text and "Claude Code" in text
