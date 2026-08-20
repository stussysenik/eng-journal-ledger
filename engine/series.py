"""Per-provider time-series payload for the HTML dashboard.

Pure and dependency-free. Every number is produced through the ledger's own
:func:`classify_record`, so the dashboard reconciles record-for-record with
:func:`ledger.net_position` — it is the same truth drawn over time, never a
second accounting. The integrity gate that guards the ledger therefore guards
this too.
"""

from __future__ import annotations

from collections import defaultdict

from . import config, ledger

GRANS = ["day", "week", "month"]
NAMED = 7  # providers that get their own categorical color; the tail folds into "Other"
OTHER = "Other"

# Validated categorical palette (dataviz reference instance): (light, dark) per
# slot, assigned in fixed importance order. "Other" wears muted ink, never a hue.
_HUES = [
    ("#2a78d6", "#3987e5"),  # blue
    ("#1baf7a", "#199e70"),  # aqua
    ("#eda100", "#c98500"),  # yellow
    ("#4a3aa7", "#9085e9"),  # violet
    ("#e34948", "#e66767"),  # red
    ("#e87ba4", "#d55181"),  # magenta
    ("#eb6834", "#d95926"),  # orange
]
_OTHER_HUE = ("#898781", "#898781")  # muted


def _provider_totals(records: list[dict], rates: dict[str, float]) -> dict[str, dict]:
    tot: dict[str, dict] = defaultdict(
        lambda: {"value": 0.0, "spend": 0.0, "tokens": 0, "calls": 0, "unmeasured": 0}
    )
    for r in records:
        v, ms, _ = ledger.classify_record(r, rates)
        d = tot[ledger.provider_of(r)]
        d["calls"] += 1
        d["spend"] += ms
        d["tokens"] += ledger.total_tokens(r)
        if v is None:
            d["unmeasured"] += ledger.total_tokens(r)
        else:
            d["value"] += v
    return dict(tot)


def _roster(totals: dict[str, dict]) -> list[str]:
    """Fixed display order and which providers earn a color. A provider is named
    if it ranks in the top :data:`NAMED` by its share of *either* total value or
    total tokens — so a large free-tier token user is never hidden merely for a
    low dollar figure. The rest collapse into a single "Other" series."""
    tv = sum(d["value"] for d in totals.values()) or 1.0
    tk = sum(d["tokens"] for d in totals.values()) or 1
    score = {p: max(d["value"] / tv, d["tokens"] / tk) for p, d in totals.items()}
    ranked = sorted(totals, key=lambda p: (-score[p], p))
    return ranked[:NAMED]


def _bucketed(records: list[dict], rates: dict[str, float], gran: str,
              label: dict[str, str]) -> dict:
    """One granularity: ordered bucket keys, per-provider aligned metric arrays,
    and the aggregate value/spend arrays the net-position chart reads."""
    keys: list[str] = sorted({ledger._bucket_key(r, gran) for r in records})
    idx = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    metrics = ("value", "spend", "tokens", "calls")
    series: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: {m: [0.0] * n for m in metrics}
    )
    agg_value = [0.0] * n
    agg_spend = [0.0] * n

    for r in records:
        v, ms, _ = ledger.classify_record(r, rates)
        i = idx[ledger._bucket_key(r, gran)]
        name = label[ledger.provider_of(r)]
        s = series[name]
        s["calls"][i] += 1
        s["spend"][i] += ms
        s["tokens"][i] += ledger.total_tokens(r)
        agg_spend[i] += ms
        if v is not None:
            s["value"][i] += v
            agg_value[i] += v

    return {
        "keys": keys,
        "series": {name: dict(m) for name, m in series.items()},
        "net": {"value": agg_value, "spend": agg_spend},
    }


def build(cache: dict) -> dict:
    """The complete dashboard payload: provider roster with colors, three
    granularities of per-provider series, headline totals, and the flagged
    (unmeasurable) sources shown honestly rather than as silent zeros."""
    records = cache["records"]
    rates = ledger.blended_rates(records)
    totals = _provider_totals(records, rates)
    named = _roster(totals)
    label = {p: (p if p in named else OTHER) for p in totals}
    order = named + ([OTHER] if any(v == OTHER for v in label.values()) else [])

    colors: dict[str, dict[str, str]] = {}
    for i, name in enumerate(order):
        light, dark = _OTHER_HUE if name == OTHER else _HUES[i]
        colors[name] = {"light": light, "dark": dark}

    # Roll the tail into one "Other" row for the summary table / hero tiles.
    summary: dict[str, dict] = {name: {"value": 0.0, "spend": 0.0, "tokens": 0,
                                       "calls": 0, "unmeasured": 0} for name in order}
    for p, d in totals.items():
        s = summary[label[p]]
        for k in ("value", "spend", "tokens", "calls", "unmeasured"):
            s[k] += d[k]
    providers = [{"name": name, "color": colors[name], **summary[name],
                  "net": summary[name]["value"] - summary[name]["spend"]}
                 for name in order]

    net = ledger.net_position(cache)

    # Subscription-only sources (Codex) have spend but no per-call series. They
    # still belong in the table, or it would not sum to the spend tile.
    for name, d in net["providers"].items():
        if name in summary:
            continue
        providers.append({"name": name, "color": {"light": _OTHER_HUE[0], "dark": _OTHER_HUE[1]},
                          "value": 0.0, "spend": d["spend"], "tokens": 0,
                          "calls": d["records"], "unmeasured": 0, "net": None})

    sub = {name: net["providers"][name]["spend_basis"]
           for name in config.SUBSCRIPTIONS if name in net["providers"]}
    return {
        "order": order,
        "colors": colors,
        "grans": {g: _bucketed(records, rates, g, label) for g in GRANS},
        "providers": providers,
        "totals": net["totals"],
        "flagged": [{"source": f["source"], "sessions": f["sessions"],
                     "first": f["first_date"], "last": f["last_date"],
                     "note": f["note"]} for f in net["flagged"]],
        "coverage": cache["coverage"],
        "subscription": sub,
        "headline": ledger.headline(net),
    }
