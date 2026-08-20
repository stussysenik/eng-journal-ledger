"""Value / spend / net-position model + any-granularity rollup + narration.

No pricing table lives here. The numbers come from three honest places:
  * metered spend/value — opencode's own stored per-call cost, and cc-config's
    Claude pricing (the single source of truth);
  * free-tier value — DERIVED from the user's own paid usage of the same model
    in the same data (a blended $/token rate), never a guessed list price;
  * everything else — flagged unmeasured, never silently priced at $0.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from . import config

GRANULARITIES = ["second", "minute", "hour", "day", "week", "month"]

# value_basis values a record may legitimately carry (integrity gate checks this)
KNOWN_BASES = {"claude-api-priced", "metered", "no-usage", "unmeasured-free"}


def total_tokens(r: dict) -> int:
    return (r["input_tokens"] + r["output_tokens"] + r["cache_read"]
            + r.get("cache_write_5m", 0) + r.get("cache_write_1h", 0))


def canonical_model(model: str) -> str:
    """Collapse a model id to its paid-API canonical form: drop org prefix,
    casefold, strip a ``-free`` suffix and quantisation/format tags. Used only
    to match a free/self-hosted record to a metered sibling that ACTUALLY
    exists in the data — under-matching just flags, it never mis-prices."""
    m = model.split("/")[-1].lower()
    if m.endswith("-free"):
        m = m[:-5]
    for tag in ("-fp8", "-int8", "-int4"):
        if m.endswith(tag):
            m = m[: -len(tag)]
    return m


def blended_rates(records: list[dict]) -> dict[str, float]:
    """USD per token, per canonical model, computed from METERED records only
    (cost > 0 and tokens > 0). This is the user's own effective paid rate."""
    cost: dict[str, float] = defaultdict(float)
    toks: dict[str, int] = defaultdict(int)
    for r in records:
        if r["cost"] > 0 and total_tokens(r) > 0:
            c = canonical_model(r["model"])
            cost[c] += r["cost"]
            toks[c] += total_tokens(r)
    return {c: cost[c] / toks[c] for c in cost if toks[c] > 0}


def classify_record(r: dict, rates: dict[str, float]) -> tuple[float | None, float, str]:
    """Return ``(value, metered_spend, value_basis)``.

    value is ``None`` when unmeasurable (flagged, excluded from totals)."""
    if r["source"] == "claude":
        # Priced by cc-config's Claude table; spend is subscription, handled per
        # provider, so per-record metered_spend is 0.
        return r["cost"], 0.0, "claude-api-priced"

    # opencode
    if r["cost"] > 0:
        return r["cost"], r["cost"], "metered"

    tt = total_tokens(r)
    if tt == 0:
        return 0.0, 0.0, "no-usage"

    canon = canonical_model(r["model"])
    if canon in rates:
        return tt * rates[canon], 0.0, f"free-derived({canon})"
    return None, 0.0, "unmeasured-free"


def months_between(first: str | None, last: str | None) -> list[str]:
    """Inclusive ``YYYY-MM`` list spanning two ``YYYY-MM-DD`` dates ([] if unknown)."""
    if not first or not last:
        return []
    y, m = int(first[:4]), int(first[5:7])
    ly, lm = int(last[:4]), int(last[5:7])
    out = []
    while (y, m) <= (ly, lm):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def window(cache: dict, since: str | None = None, until: str | None = None) -> dict:
    """A cache restricted to ``[since, until]`` (inclusive ``YYYY-MM-DD`` dates).

    Records, coverage and flagged spans are all clipped together, so a windowed
    report states the dates it actually covers rather than the full history's.
    """
    if since is None and until is None:
        return cache

    def keep(d: str) -> bool:
        return (since is None or d >= since) and (until is None or d <= until)

    records = [r for r in cache["records"] if keep(r["date"])]

    # Flagged sources carry one date per session (see ingest._flagged), so the
    # in-range sessions are recounted rather than inherited from the full history.
    flagged = []
    for fl in cache.get("flagged", []):
        dates = [d for d in fl.get("dates", []) if keep(d)]
        if not dates:
            continue
        flagged.append({**fl, "dates": dates, "sessions": len(dates),
                        "first_date": dates[0], "last_date": dates[-1]})

    # Coverage is rebuilt from what actually survived the clip — a source with
    # nothing in range drops out rather than reporting the whole-history span.
    coverage = {}
    for src, c in cache["coverage"].items():
        dates = sorted(r["date"] for r in records if r["source"] == src)
        if dates:
            coverage[src] = {**c, "first": dates[0], "last": dates[-1], "count": len(dates)}
    for fl in flagged:
        c = cache["coverage"].get(fl["source"], {"measured": False})
        coverage[fl["source"]] = {**c, "first": fl["first_date"],
                                  "last": fl["last_date"], "count": fl["sessions"]}

    return {**cache, "records": records, "coverage": coverage, "flagged": flagged}


def provider_of(r: dict) -> str:
    """Coarse provider/family row label."""
    s = r["source"]
    if s in ("claude", "gemini", "codex"):
        return s
    canon = canonical_model(r["model"])
    base = canon.split(":")[0].split("-")[0]
    return base or "opencode"


def net_position(cache: dict) -> dict:
    """Per-provider and aggregate spend / value / net. Unmeasurable sources are
    listed but contribute $0 to the numeric totals."""
    records = cache["records"]
    rates = blended_rates(records)

    prov: dict[str, dict] = defaultdict(lambda: {
        "value": 0.0, "spend": 0.0, "records": 0,
        "unmeasured_tokens": 0, "has_unmeasured": False,
        "spend_basis": "metered/free", "spend_set": True, "value_measurable": True,
    })
    derived: dict[str, dict] = defaultdict(lambda: {"value": 0.0, "tokens": 0, "records": 0})

    for r in records:
        v, ms, basis = classify_record(r, rates)
        p = provider_of(r)
        row = prov[p]
        row["records"] += 1
        row["spend"] += ms
        if v is None:
            row["has_unmeasured"] = True
            row["unmeasured_tokens"] += total_tokens(r)
        else:
            row["value"] += v
        if basis.startswith("free-derived"):
            canon = basis[len("free-derived("):-1]
            derived[canon]["value"] += v
            derived[canon]["tokens"] += total_tokens(r)
            derived[canon]["records"] += 1

    # Subscription spend for flat-plan sources. Claude has priced records, so it
    # bills over the months it was actually used. Codex logs activity but no
    # usage, so it can only ever contribute spend — its value stays flagged.
    claude_months = sorted({r["date"][:7] for r in records if r["source"] == "claude"})
    if "claude" in prov:
        amount, basis = config.subscription_spend("claude", claude_months)
        if amount is None:
            prov["claude"]["spend_basis"] = basis
            prov["claude"]["spend_set"] = False
        else:
            prov["claude"]["spend"] += amount
            prov["claude"]["spend_basis"] = basis

    for fl in cache.get("flagged", []):
        src = fl["source"]
        if src not in config.SUBSCRIPTIONS or src == "claude":
            continue
        amount, basis = config.subscription_spend(src, months_between(fl["first_date"], fl["last_date"]))
        if amount is None:
            continue
        row = prov[src]
        row["records"] += fl["sessions"]
        row["spend"] += amount
        row["spend_basis"] = basis
        row["has_unmeasured"] = True  # sessions carry no usage — value unknowable
        row["value_measurable"] = False

    # finalise net + totals. A provider nets out only when BOTH sides are known;
    # its spend still counts toward the aggregate, so the total net is a floor.
    tot_value = tot_spend = 0.0
    for name, d in prov.items():
        known = d["spend_set"] and d["value_measurable"]
        d["net"] = d["value"] - d["spend"] if known else None
        tot_value += d["value"]
        tot_spend += d["spend"]

    return {
        "providers": dict(prov),
        "flagged": cache.get("flagged", []),
        "derived": dict(derived),
        "rates": rates,
        "totals": {
            "value": tot_value,
            "spend": tot_spend,
            "net": tot_value - tot_spend,
        },
    }


# --- granularity rollup ----------------------------------------------------

def _bucket_key(r: dict, gran: str) -> str:
    d, t = r["date"], r["time"]
    if gran == "second":
        return f"{d} {t}"
    if gran == "minute":
        return f"{d} {t[:5]}"
    if gran == "hour":
        return f"{d} {t[:2]}:00"
    if gran == "day":
        return d
    if gran == "week":
        y, w, _ = datetime.fromisoformat(f"{d}T{t}").isocalendar()
        return f"{y}-W{w:02d}"
    if gran == "month":
        return d[:7]
    raise ValueError(f"unknown granularity: {gran}")


def rollup(records: list[dict], gran: str) -> dict[str, dict]:
    """Bucket records by granularity. second/minute keep individual calls;
    hour and coarser aggregate. Returns an ordered dict keyed by bucket."""
    rates = blended_rates(records)
    buckets: dict[str, dict] = defaultdict(lambda: {"value": 0.0, "spend": 0.0, "count": 0})
    for r in records:
        v, ms, _ = classify_record(r, rates)
        b = buckets[_bucket_key(r, gran)]
        b["count"] += 1
        b["spend"] += ms
        if v:
            b["value"] += v
    return dict(sorted(buckets.items()))


# --- insight-first narration -----------------------------------------------

def headline(net: dict) -> str:
    """One sentence stating the report's finding, shown before any table."""
    derived = net["derived"]
    if derived:
        canon, d = max(derived.items(), key=lambda kv: kv[1]["value"])
        return (f"{canon} captured ${d['value']:,.2f} of API-equivalent value at "
                f"$0 metered spend across {d['tokens']:,} tokens of free/self-hosted use.")
    provs = net["providers"]
    measurable = {n: d for n, d in provs.items() if d["net"] is not None}
    if measurable:
        n, d = max(measurable.items(), key=lambda kv: kv[1]["net"])
        return f"{n} leads on net position at ${d['net']:,.2f} (value ${d['value']:,.2f} - spend ${d['spend']:,.2f})."
    return "No measurable net position yet — set subscription amounts in engine/config.py."
