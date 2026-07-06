"""Spend model — payment basis per source.

Subscription amounts are USER-SUPPLIED (they are not derivable from any log)
and each carries a provenance note. Until an amount is set it renders as unset
rather than a guessed figure: the integrity contract forbids invented numbers.
Edit the ``monthly_usd`` values to match your actual plans.
"""

SUBSCRIPTIONS: dict[str, dict] = {
    "claude": {
        "monthly_usd": None,
        "provenance": (
            "user-supplied: your Claude plan $/mo (e.g. Max). Unset until you "
            "fill it in engine/config.py."
        ),
    },
    "codex": {
        "monthly_usd": None,
        "provenance": (
            "user-supplied: your ChatGPT/Codex plan $/mo (a 'pro' plan is "
            "detected in the logs). Unset until you fill it in."
        ),
    },
}
