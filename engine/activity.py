"""Activity ledger — "what did we do?" over the same cache the money ledger reads.

Two time figures, never conflated:

* ``span_minutes`` is **measured**: first-to-last event inside a session, where a
  gap longer than :data:`SESSION_GAP_MIN` ends the session. It includes idle time.
* ``active_minutes`` is **estimated**: the sum of inter-event gaps at or below
  :data:`ACTIVE_GAP_MIN`. The cutoff is stated in every report.

Flagged sources (Gemini, Codex) carry dates but no event timestamps. They
contribute session counts only — never invented minutes. No pricing table,
no side effects, standard library only.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime

ACTIVE_GAP_MIN = 5
SESSION_GAP_MIN = 30

SOURCE_LABELS = {
    "claude": "Claude Code", "opencode": "opencode", "gemini": "Gemini CLI",
    "codex": "Codex", "kimi": "Kimi CLI",
}
GRANS = ("day", "week", "month", "all")


def _dt(r: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(f"{r['date']}T{r['time'][:8]}")
    except (ValueError, KeyError, TypeError):
        return None


def events(cache: dict) -> tuple[list[dict], list[dict]]:
    """``(measured_events, flagged_sessions)`` from a normalized cache."""
    measured = []
    for r in cache["records"]:
        ts = _dt(r)
        if ts is None:
            continue
        measured.append({
            "ts": ts, "date": r["date"], "source": r["source"],
            "project": r.get("project", ""), "model": r.get("model", ""),
            "tokens": (r.get("input_tokens", 0) + r.get("output_tokens", 0)
                       + r.get("cache_read", 0) + r.get("cache_write_5m", 0)
                       + r.get("cache_write_1h", 0)),
        })
    measured.sort(key=lambda e: e["ts"])
    flagged = [{"date": day, "source": f["source"]}
               for f in cache.get("flagged", []) for day in f.get("dates", [])]
    return measured, flagged


def sessions(evs: list[dict]) -> list[list[dict]]:
    """Split events into sessions per source on a ``SESSION_GAP_MIN`` gap."""
    by: dict[str, list[dict]] = defaultdict(list)
    for e in evs:
        by[e["source"]].append(e)
    out: list[list[dict]] = []
    for group in by.values():
        group.sort(key=lambda e: e["ts"])
        cur = [group[0]]
        for e in group[1:]:
            if (e["ts"] - cur[-1]["ts"]).total_seconds() / 60 > SESSION_GAP_MIN:
                out.append(cur)
                cur = []
            cur.append(e)
        out.append(cur)
    return out


def _key(dt: datetime, gran: str) -> str:
    if gran == "day":
        return dt.strftime("%Y-%m-%d")
    if gran == "week":
        y, w, _ = dt.isocalendar()
        return f"{y}-W{w:02d}"
    if gran == "month":
        return dt.strftime("%Y-%m")
    return "ALL"


def _empty() -> dict:
    return {"span_minutes": 0.0, "active_minutes": 0.0, "calls": 0, "tokens": 0,
            "sessions": 0, "flagged_sessions": 0, "active_gap_min": ACTIVE_GAP_MIN,
            "sources": Counter(), "projects": Counter(), "models": Counter()}


def rollup(measured: list[dict], flagged: list[dict], gran: str,
           since: str | None, until: str | None) -> dict[str, dict]:
    def keep(day: str) -> bool:
        return (since is None or day >= since) and (until is None or day <= until)

    buckets: dict[str, dict] = defaultdict(_empty)
    for sess in sessions([e for e in measured if keep(e["date"])]):
        span = ((sess[-1]["ts"] - sess[0]["ts"]).total_seconds() / 60
                if len(sess) > 1 else 0.0)
        active = 0.0
        for a, b in zip(sess, sess[1:]):
            gap = (b["ts"] - a["ts"]).total_seconds() / 60
            if gap <= ACTIVE_GAP_MIN:
                active += gap
        key = _key(sess[0]["ts"], gran)
        b_ = buckets[key]
        b_["span_minutes"] += span
        b_["active_minutes"] += active
        b_["sessions"] += 1
        for e in sess:
            b_["calls"] += 1
            b_["tokens"] += e["tokens"]
            b_["sources"][SOURCE_LABELS.get(e["source"], e["source"])] += 1
            if e["project"]:
                b_["projects"][e["project"]] += 1
            if e["model"]:
                b_["models"][e["model"]] += 1
    for f in flagged:
        if keep(f["date"]):
            buckets[_key(datetime.fromisoformat(f["date"]), gran)]["flagged_sessions"] += 1
    return dict(sorted(buckets.items()))


def summarize(cache: dict, gran: str = "week", since: str | None = None,
              until: str | None = None) -> dict:
    """Per-bucket and all-time activity, with coverage clipped to the window."""
    if gran not in GRANS:
        raise ValueError(f"unknown granularity: {gran}")
    measured, flagged = events(cache)
    buckets = rollup(measured, flagged, gran, since, until)

    def keep(day: str) -> bool:
        return (since is None or day >= since) and (until is None or day <= until)

    coverage: dict[str, dict] = {}
    dates = defaultdict(list)
    for e in measured:
        if keep(e["date"]):
            dates[e["source"]].append(e["date"])
    for f in flagged:
        if keep(f["date"]):
            dates[f["source"]].append(f["date"])
    for src, days in dates.items():
        coverage[src] = {"first": min(days), "last": max(days), "count": len(days),
                         "measured": src not in {f["source"] for f in flagged}}

    totals = {k: sum(b[k] for b in buckets.values())
              for k in ("span_minutes", "active_minutes", "calls", "tokens",
                        "sessions", "flagged_sessions")}
    for b in buckets.values():
        has_measured = b["calls"] > 0
        b["time_tag"] = "measured + ~est" if has_measured else "⚠ no timestamps"
        b["time_note"] = (
            f"span measured (first→last per session, {SESSION_GAP_MIN}-min gap); "
            f"active estimated ({ACTIVE_GAP_MIN}-min idle cutoff)"
            if has_measured else
            "⚠ unmeasured — flagged sessions only, no timestamps"
        )
    return {"gran": gran, "since": since, "until": until,
            "buckets": buckets, "totals": totals, "coverage": coverage,
            "active_gap_min": ACTIVE_GAP_MIN, "session_gap_min": SESSION_GAP_MIN}


def narrative(b: dict) -> str:
    """One line naming the dominant source, project and model in a bucket."""
    if not b["calls"] and not b["flagged_sessions"]:
        return "No recorded activity"
    if not b["calls"]:
        return f"{b['flagged_sessions']} flagged sessions — time unmeasured (no timestamps)"
    src = b["sources"].most_common(1)[0][0] if b["sources"] else "flagged sources"
    project = b["projects"].most_common(1)[0][0] if b["projects"] else "unspecified project"
    model = b["models"].most_common(1)[0][0] if b["models"] else "no model recorded"
    return (f"{src} · {project} · {model}: {b['calls']} calls, "
            f"~{b['active_minutes']:.0f} active min estimated "
            f"({b['span_minutes']:.0f} min span measured)")
