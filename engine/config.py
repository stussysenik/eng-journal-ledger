"""Spend model — payment basis per source.

Subscription amounts are USER-SUPPLIED (they are not derivable from any log)
and each carries a provenance note. Until an amount is set it renders as unset
rather than a guessed figure: the integrity contract forbids invented numbers.

Plans change month to month, so the amount is a **schedule**, not a constant:
``by_month`` pins the exact figure for a given ``YYYY-MM`` and ``default_usd``
covers every other active month. Edit either — that dict is the dial.
"""

from __future__ import annotations

SUBSCRIPTIONS: dict[str, dict] = {
    "claude": {
        # user-supplied 2026-07-28: "this month is $100".
        "default_usd": 100.0,
        "by_month": {
            "2026-07": 100.0,
        },
        "provenance": (
            "user-supplied: your Claude plan $/mo. 2026-07 stated as $100 by the "
            "user; other active months fall back to default_usd."
        ),
    },
    "codex": {
        # user-supplied 2026-07-28: "same here u can assume" — the Codex logs
        # carry a 'pro' plan string, and ChatGPT Pro lists at $200/mo.
        "default_usd": 200.0,
        "by_month": {},
        "provenance": (
            "user-assumed: ChatGPT Pro $200/mo, matching the 'pro' plan string "
            "detected in the Codex logs. Not read from any log figure."
        ),
    },
}


def monthly_usd(source: str, month: str) -> float | None:
    """The plan cost for ``source`` in ``month`` (``YYYY-MM``), or None if unset."""
    plan = SUBSCRIPTIONS.get(source)
    if plan is None:
        return None
    if month in plan["by_month"]:
        return plan["by_month"][month]
    return plan["default_usd"]


def subscription_spend(source: str, months: list[str]) -> tuple[float | None, str]:
    """Total plan cost across the given active months, plus a provenance string.

    Returns ``(None, reason)`` when any month has no amount set — a partial sum
    would understate the bill, which the integrity contract forbids.
    """
    if not months:
        return 0.0, "no active months"
    amounts = {m: monthly_usd(source, m) for m in sorted(months)}
    if any(v is None for v in amounts.values()):
        return None, "subscription unset"
    total = sum(amounts.values())  # type: ignore[arg-type]
    distinct = sorted(set(amounts.values()))
    if len(distinct) == 1:
        basis = f"subscription ${distinct[0]:,.0f}/mo x {len(months)} mo"
    else:
        basis = "subscription " + " + ".join(
            f"{m} ${v:,.0f}" for m, v in amounts.items()  # type: ignore[str-format]
        )
    return total, basis
