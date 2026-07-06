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
        "spend_basis": "metered/free", "spend_set": True,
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

    # Subscription spend for flat-plan sources (Claude has records; Codex does not).
    months = len({r["date"][:7] for r in records if r["source"] == "claude"})
    sub = config.SUBSCRIPTIONS["claude"]["monthly_usd"]
    if "claude" in prov:
        if sub is not None:
            prov["claude"]["spend"] += sub * months
            prov["claude"]["spend_basis"] = f"subscription ${sub}/mo x {months} mo"
        else:
            prov["claude"]["spend_basis"] = "subscription unset"
            prov["claude"]["spend_set"] = False

    # finalise net + totals (measurable providers only)
    tot_value = tot_spend = 0.0
    for name, d in prov.items():
        d["net"] = d["value"] - d["spend"] if d["spend_set"] else None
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
