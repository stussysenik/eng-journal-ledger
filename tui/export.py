"""Durable exports — HTML, Markdown, PNG, PDF written to ``out/``.

These are artifacts, not a second accounting: every figure comes from
:func:`engine.ledger.net_position` over the same cache the terminal views read,
and the image and PDF are printed from the very dashboard HTML that ships next
to them. Nothing is re-derived, so nothing can disagree.

PNG/PDF are produced by headless Chrome, which is already on the machine — no
new Python dependency, and no network. If Chrome is absent the text exports
still land and the missing ones are reported rather than silently skipped.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from engine import config, ledger, periods
from . import dashboard

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "out"

_CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


def _chrome() -> str | None:
    for c in _CHROMES:
        if Path(c).exists():
            return c
    return shutil.which("google-chrome") or shutil.which("chromium")


def _money(x: float | None) -> str:
    if x is None:
        return "—"
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def _period_rows(cache: dict, since: str | None, until: str | None) -> list[str]:
    win = ledger.window(cache, since, until)
    net = ledger.net_position(win)
    rows = ["| provider | spend | value | net | calls | basis |",
            "|---|---:|---:|---:|---:|---|"]
    for name, d in sorted(net["providers"].items(), key=lambda kv: -kv[1]["value"]):
        basis = d["spend_basis"] if not d["value_measurable"] else (
            f"⚠ {d['unmeasured_tokens']:,} tok unmeasured" if d["has_unmeasured"] else d["spend_basis"])
        rows.append(f"| {name} | {_money(d['spend'])} | {_money(d['value'])} | "
                    f"{_money(d['net'])} | {d['records']:,} | {basis} |")
    t = net["totals"]
    rows.append(f"| **total** | **{_money(t['spend'])}** | **{_money(t['value'])}** | "
                f"**{_money(t['net'])}** | | |")
    return rows


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:+.0%}"


def _periods_rows(cache: dict, grain: str) -> list[str]:
    """One period table: absolute figures, the daily rate, and the delta against
    a baseline whose membership is spelled out beneath the table."""
    s = periods.summarize(cache, grain)
    base = s["baseline"]
    rows = [f"| {grain} | days | calls | spend | value | net | val/day | vs avg | note |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for p in s["periods"]:
        notes = list(p["notes"])
        if p["in_progress"]:
            notes.insert(0, "in progress — full plan billed, value accrued to date")
        notes += [f"{f['source']} {f['sessions']} sessions ⚠" for f in p["flagged"]]
        if p["measured"]:
            value = _money(p["value"])
            net = ("≥" if p["net_is_floor"] else "") + _money(p["net"])
            per_day = _money(p["value_per_day"])
        else:
            value, net, per_day = "⚠ unmeasured", "—", "—"
            notes.append(f"no measured source active in this {grain}")
        rows.append(
            f"| **{p['key']}** | {p['active_days']}/{p['elapsed_days']} | "
            f"{p['calls']:,} | {_money(p['spend'])} | {value} | {net} | {per_day} | "
            f"{_pct(p['vs_avg'])} | {'; '.join(notes)} |"
        )
    if base["n"]:
        rows.append(f"| **average** | | | **{_money(base['spend'])}** | "
                    f"**{_money(base['value'])}** | **{_money(base['net'])}** | "
                    f"**{_money(base['value_per_day'])}** | | {base['note']} |")
    rows += ["", f"_Baseline: {base['note']}._"]
    if s["empty"]:
        rows.append(f"_{len(s['empty'])} {grain}(s) with no recorded activity omitted: "
                    f"{', '.join(s['empty'])}._")
    return rows


def markdown(cache: dict) -> str:
    """Plain-text ledger: this month, this year to date, and all recorded time."""
    today = datetime.now(timezone.utc).date().isoformat()
    month_start = today[:7] + "-01"
    year_start = today[:4] + "-01-01"
    net_all = ledger.net_position(cache)

    lines = [
        "# Inference ledger",
        "",
        f"_Generated {today} · every figure traces to a raw log record or is flagged unmeasured._",
        "",
        f"**{ledger.headline(net_all)}**",
        "",
        "## Coverage",
        "",
    ]
    for src, c in sorted(cache["coverage"].items()):
        span = f"{c['first']} → {c['last']}" if c.get("first") else "no data"
        flag = "" if c.get("measured") else " ⚠ unmeasured"
        lines.append(f"- **{src}** — {span} ({c['count']:,}){flag}")

    for title, since, until in (
        (f"This month ({today[:7]})", month_start, today),
        (f"This year to date ({today[:4]})", year_start, today),
        ("All recorded time", None, None),
    ):
        lines += ["", f"## {title}", ""] + _period_rows(cache, since, until)

    lines += [
        "", "## Period comparison", "",
        "`vs avg` compares **value per elapsed day** against the mean of complete, "
        "measured periods only. A period still in progress, or one predating the "
        "measured data, appears in the table but is never averaged into the "
        "baseline it would otherwise distort.",
    ]
    for grain in periods.GRAINS:
        lines += ["", f"### By {grain}", ""] + _periods_rows(cache, grain)

    lines += ["", "## Subscription basis", ""]
    for src, plan in config.SUBSCRIPTIONS.items():
        default = _money(plan["default_usd"])
        overrides = ", ".join(f"{m} {_money(v)}" for m, v in sorted(plan["by_month"].items()))
        lines.append(f"- **{src}** — {default}/mo default"
                     + (f"; {overrides}" if overrides else "")
                     + f". {plan['provenance']}")

    lines += ["", "## Unmeasurable sources", ""]
    for fl in net_all["flagged"]:
        span = f"{fl['first_date']} → {fl['last_date']}" if fl["first_date"] else "no dates"
        lines.append(f"- **{fl['source']}** — {fl['sessions']:,} sessions, {span}. {fl['note']}")

    return "\n".join(lines) + "\n"


RENDER_TIMEOUT = 120


def _render(chrome: str, html: Path, flag: str, dest: Path) -> bool:
    """Drive headless Chrome once. Returns True if `dest` was actually written.

    The artifact is judged by whether it landed on disk, never by how the
    process ended: headless Chrome routinely writes the file and then fails to
    exit, so a timeout is not evidence of failure. It is also not evidence of
    success — the destination is cleared first, so a stale file from an earlier
    run can never pass itself off as this run's output.
    """
    dest.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            chrome, "--headless", "--disable-gpu", "--no-sandbox",
            f"--user-data-dir={profile}",
            "--virtual-time-budget=4000",
            "--hide-scrollbars",
            f"{flag}={dest}",
            html.as_uri(),
        ]
        if flag == "--screenshot":
            cmd.insert(-1, "--window-size=1400,2400")
        else:
            cmd.insert(-1, "--no-pdf-header-footer")
        try:
            subprocess.run(cmd, capture_output=True, timeout=RENDER_TIMEOUT)
        except subprocess.TimeoutExpired:
            pass  # the file check below is the only verdict that matters
    return dest.exists() and dest.stat().st_size > 0


def write_all(cache: dict) -> tuple[list[Path], list[str]]:
    """Regenerate every artifact. Returns ``(written, problems)``."""
    OUT.mkdir(parents=True, exist_ok=True)
    written = [dashboard.write(cache)]
    problems: list[str] = []

    md = OUT / "journal.md"
    md.write_text(markdown(cache), encoding="utf-8")
    written.append(md)

    chrome = _chrome()
    if chrome is None:
        problems.append("Chrome/Chromium not found — PNG and PDF skipped")
        return written, problems

    html = OUT / "journal.html"
    for flag, name in (("--screenshot", "journal.png"), ("--print-to-pdf", "journal.pdf")):
        dest = OUT / name
        if _render(chrome, html, flag, dest):
            written.append(dest)
        else:
            problems.append(f"{name} was not produced by headless Chrome")
    return written, problems
