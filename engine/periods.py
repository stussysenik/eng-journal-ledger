"""Calendar-period reporting — month / quarter / year, each against a baseline.

A period report answers "how did this month do?", which is only meaningful
against a stated comparator. Two things make a naive average dishonest here,
and both are handled explicitly rather than smoothed over:

* **Periods differ in length and in how much of them has elapsed.** A month 28
  days in is not comparable to a finished one on absolute value, so the
  comparison runs on a *rate* — value per elapsed day — and the in-progress
  period is excluded from the baseline it is measured against.
* **A period can predate the data.** Before a measured source existed, a period
  has no measurable value. That is `⚠ unmeasured`, never `$0`, and such a
  period is excluded from the baseline instead of averaging a false zero in.

Every figure comes from :func:`ledger.net_position` over a :func:`ledger.window`
of the same cache the other views read — this is the same truth sliced by the
calendar, never a second accounting.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone

from . import ledger

GRAINS = ["month", "quarter", "year"]

# A source is only called stopped if it has been silent this many days before the
# data's own trailing edge. Sources are ingested at slightly different moments, so
# a day or two of lag is the shape of the snapshot, not a source going quiet.
QUIET_DAYS = 7


# --- calendar arithmetic ---------------------------------------------------

def key_of(d: str, grain: str) -> str:
    """The period key a ``YYYY-MM-DD`` date falls in: ``2026-07`` / ``2026-Q3`` / ``2026``."""
    if grain == "month":
        return d[:7]
    if grain == "quarter":
        return f"{d[:4]}-Q{(int(d[5:7]) - 1) // 3 + 1}"
    if grain == "year":
        return d[:4]
    raise ValueError(f"unknown grain: {grain}")


def bounds(key: str, grain: str) -> tuple[str, str]:
    """Inclusive ``(first_day, last_day)`` of a period key."""
    if grain == "year":
        return f"{key}-01-01", f"{key}-12-31"
    if grain == "quarter":
        y, q = int(key[:4]), int(key[-1])
        m0, m1 = 3 * (q - 1) + 1, 3 * (q - 1) + 3
        return f"{y}-{m0:02d}-01", f"{y}-{m1:02d}-{calendar.monthrange(y, m1)[1]:02d}"
    if grain == "month":
        y, m = int(key[:4]), int(key[5:7])
        return f"{key}-01", f"{key}-{calendar.monthrange(y, m)[1]:02d}"
    raise ValueError(f"unknown grain: {grain}")


def _days(first: str, last: str) -> int:
    """Inclusive day count, clamped at 0 (``last`` before ``first`` → 0)."""
    n = (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    return max(n, 0)


def _all_dates(cache: dict) -> list[str]:
    """Every date the data touches — measured records AND flagged sessions, so a
    period carried only by an unmeasurable source still appears in the report."""
    dates = [r["date"] for r in cache["records"]]
    for fl in cache.get("flagged", []):
        dates.extend(fl.get("dates", []))
    return dates


# --- one period ------------------------------------------------------------

def _edge(cache: dict) -> str:
    """The last date the data reaches, across every source. Sources that run to
    this edge have not stopped — the record simply ends there."""
    lasts = [c["last"] for c in cache["coverage"].values() if c.get("last")]
    return max(lasts) if lasts else ""


def _joiners(cache: dict, since: str, until: str, edge: str) -> list[str]:
    """Sources whose coverage begins or ends inside this period. A period where a
    source arrived mid-way is not like-for-like with its neighbours, and the
    reader is told so rather than left to infer it from a step in the numbers.

    A source running to the dataset's own trailing edge is *not* reported as
    ending — that would read as a source going quiet when the data merely stops.
    """
    notes = []
    for src, c in sorted(cache["coverage"].items()):
        if c.get("first") and since <= c["first"] <= until:
            notes.append(f"{src} joined {c['first'][5:]}")
        if (c.get("last") and since <= c["last"] <= until
                and edge and _days(c["last"], edge) - 1 > QUIET_DAYS):
            notes.append(f"{src} stops {c['last'][5:]}")
    return notes


def _period(cache: dict, key: str, grain: str, today: str, edge: str) -> dict:
    since, until = bounds(key, grain)
    win = ledger.window(cache, since, until)
    net = ledger.net_position(win)
    tot = net["totals"]

    active = sorted({r["date"] for r in win["records"]})
    in_progress = until > today
    elapsed = _days(since, min(until, today))
    measured = bool(win["records"])
    # Value only compares like-for-like as a rate: a 28-day-in month against a
    # finished one, or a 92-day quarter against a 90-day one.
    per_day = tot["value"] / elapsed if measured and elapsed else None
    unknown = sorted(n for n, d in net["providers"].items() if not d["value_measurable"])

    return {
        "key": key,
        "grain": grain,
        "since": since,
        "until": until,
        "spend": tot["spend"],
        "value": tot["value"],
        # net is a floor whenever any provider's value is unmeasurable.
        "net": tot["net"],
        "net_is_floor": bool(unknown),
        "unmeasured_providers": unknown,
        "calls": len(win["records"]),
        "active_days": len(active),
        "elapsed_days": elapsed,
        "span_days": _days(since, until),
        "in_progress": in_progress,
        "measured": measured,
        "value_per_day": per_day,
        # A period is a baseline member only if it is finished AND actually has
        # measured value. Averaging an in-progress or pre-data period would
        # understate the comparator every other period is judged against.
        "in_baseline": measured and not in_progress,
        "flagged": [{"source": f["source"], "sessions": f["sessions"]}
                    for f in win.get("flagged", [])],
        "notes": _joiners(cache, since, until, edge),
    }


# --- the report ------------------------------------------------------------

def _empty_keys(cache: dict, keys: list[str], grain: str) -> list[str]:
    """Calendar periods inside the reported span that have no data at all. They
    are omitted from the table, so their absence is reported as a number here
    rather than silently closing the gap."""
    if not keys:
        return []
    first, _ = bounds(keys[0], grain)
    _, last = bounds(keys[-1], grain)
    seen = set(keys)
    spanned = {key_of(f"{m}-01", grain) for m in ledger.months_between(first, last)}
    return sorted(spanned - seen)


def summarize(cache: dict, grain: str, today: str | None = None) -> dict:
    """Every observed period at ``grain``, plus the baseline they compare against.

    The baseline is the mean over *complete, measured* periods only, and its
    size is reported: a mean of one period is not an average, and the report
    says so instead of presenting it as one.
    """
    if grain not in GRAINS:
        raise ValueError(f"unknown grain: {grain}")
    today = today or datetime.now(timezone.utc).date().isoformat()

    keys = sorted({key_of(d, grain) for d in _all_dates(cache)})
    edge = _edge(cache)
    periods = [_period(cache, k, grain, today, edge) for k in keys]
    base = [p for p in periods if p["in_baseline"]]

    n = len(base)
    mean = {
        "n": n,
        "value": sum(p["value"] for p in base) / n if n else None,
        "spend": sum(p["spend"] for p in base) / n if n else None,
        "net": sum(p["net"] for p in base) / n if n else None,
        "value_per_day": sum(p["value_per_day"] for p in base) / n if n else None,
        "keys": [p["key"] for p in base],
    }
    if n == 0:
        mean["note"] = f"no complete measured {grain} yet — no baseline to compare against"
    elif n == 1:
        mean["note"] = (f"baseline is a single {grain} ({base[0]['key']}) — a comparator, "
                        "not yet an average")
    else:
        mean["note"] = f"mean of {n} complete measured {grain}s: {', '.join(mean['keys'])}"

    # Deltas are on the daily rate, so a part-elapsed period is compared fairly.
    # A lone baseline member is not given a delta: it would be comparing the
    # period against itself, which always reads +0% and means nothing.
    for p in periods:
        r, m = p["value_per_day"], mean["value_per_day"]
        alone = n == 1 and p["in_baseline"]
        p["vs_avg"] = (r / m - 1.0) if (r is not None and m and not alone) else None

    return {
        "grain": grain,
        "today": today,
        "periods": periods,
        "baseline": mean,
        "empty": _empty_keys(cache, keys, grain),
    }
