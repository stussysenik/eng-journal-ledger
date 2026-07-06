"""Integrity gate — the checks that make the numbers trustworthy.

Fails the build/run if any ingested model would be silently mis-priced, if a
Claude model isn't explicitly in the pricing table (i.e. would fall through to
cc-config's ``default`` fallback), if totals don't reconcile to the underlying
records, or if date coverage was not recorded.
"""

from __future__ import annotations

from . import loader  # noqa: F401  (side effect: cc-config on sys.path)
import cc_shared

from . import ledger


def check(cache: dict) -> list[str]:
    """Return a list of failures. Empty list means the ledger is trustworthy."""
    fails: list[str] = []
    records = cache["records"]
    rates = ledger.blended_rates(records)
    claude_priced = set(cc_shared.COST_PER_1M.keys())

    for r in records:
        _v, _ms, basis = ledger.classify_record(r, rates)

        # 1. Every record resolves to an explicit basis — no silent fallthrough.
        if basis not in ledger.KNOWN_BASES and not basis.startswith("free-derived"):
            fails.append(f"unclassified record ({basis}): {r['source']}/{r['model']}")

        # 2. Claude models must be explicitly priced, never the default fallback.
        if r["source"] == "claude" and r["model"] not in claude_priced:
            fails.append(
                f"claude model not explicitly priced (would hit default $): {r['model']}"
            )

    # 3. Reconciliation: provider value sum == aggregate total (no silent drop/dup).
    net = ledger.net_position(cache)
    recomputed = sum(d["value"] for d in net["providers"].values())
    if abs(recomputed - net["totals"]["value"]) > 0.01:
        fails.append(
            f"reconciliation: provider value sum {recomputed:.4f} != total "
            f"{net['totals']['value']:.4f}"
        )

    # 4. Date coverage must be present for every source.
    if not cache.get("coverage"):
        fails.append("no date coverage recorded")

    return fails
