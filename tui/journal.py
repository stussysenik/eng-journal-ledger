"""`journal` — the terminal readout. rich is confined to this layer.

    journal                 net-position ledger (default)
    journal --by month      re-bucket views by second|minute|hour|day|week|month
    journal --view trend     per-provider sparklines
    journal --view periods   month/quarter/year rollups vs their baseline average
    journal --view provenance  drill an aggregate down to contributing records
    journal --view sources   source enumeration + measurability
    journal --view dashboard write a self-contained HTML dashboard (--open to launch)
    journal --sync           force a fresh ingest before rendering
    journal --verify         run only the integrity gate (exit non-zero on leak)
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich import box

from engine import ingest, ledger, integrity, activity
from engine import periods as ledger_periods

REPO_ROOT = Path(__file__).resolve().parent.parent
console = Console()

_SPARK = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float]) -> str:
    if not values:
        return ""
    hi = max(values)
    if hi <= 0:
        return _SPARK[0] * len(values)
    return "".join(_SPARK[min(len(_SPARK) - 1, int(v / hi * (len(_SPARK) - 1)))] for v in values)


def _money(x: float | None) -> str:
    if x is None:
        return "—"
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def _coverage_header(cache: dict) -> None:
    parts = []
    for src, c in sorted(cache["coverage"].items()):
        span = f"{c['first']}→{c['last']}" if c["first"] else "no data"
        tag = "" if c.get("measured") else " ⚠"
        parts.append(f"{src}: {span} ({c['count']}){tag}")
    console.print(f"[dim]Coverage — {'  |  '.join(parts)}[/dim]")


def _ledger_view(cache: dict) -> None:
    net = ledger.net_position(cache)
    console.print(f"[bold]{ledger.headline(net)}[/bold]\n")
    _coverage_header(cache)

    t = Table(box=box.SIMPLE_HEAVY, title="Net position by provider")
    t.add_column("provider")
    t.add_column("spend", justify="right")
    t.add_column("value", justify="right")
    t.add_column("net", justify="right")
    t.add_column("calls", justify="right")
    t.add_column("note", style="dim")

    for name, d in sorted(net["providers"].items(), key=lambda kv: -kv[1]["value"]):
        note = ""
        if not d["spend_set"]:
            note = "set subscription in config.py"
        elif not d["value_measurable"]:
            note = f"⚠ value unmeasured — {d['spend_basis']}"
        elif d["has_unmeasured"]:
            note = f"⚠ {d['unmeasured_tokens']:,} tok unmeasured"
        elif d["spend_basis"].startswith("subscription"):
            note = d["spend_basis"]
        net_str = _money(d["net"])
        net_style = "green" if (d["net"] or 0) > 0 else "red"
        t.add_row(name, _money(d["spend"]), _money(d["value"]),
                  f"[{net_style}]{net_str}[/{net_style}]", str(d["records"]), note)

    tot = net["totals"]
    unknown = [n for n, d in net["providers"].items() if not d["value_measurable"]]
    foot = f"net is a floor — {', '.join(unknown)} value unmeasured" if unknown else "measurable only"
    t.add_section()
    t.add_row("[bold]AGGREGATE[/bold]", _money(tot["spend"]), _money(tot["value"]),
              f"[bold]{_money(tot['net'])}[/bold]", "", foot)
    console.print(t)

    for fl in net["flagged"]:
        span = f"{fl['first_date']}→{fl['last_date']}" if fl["first_date"] else "no dates"
        console.print(
            f"[yellow]⚠ {fl['source']}[/yellow]: {fl['sessions']} sessions, {span} — "
            f"cost [yellow]unmeasured[/yellow]. {fl['note']}"
        )


def _trend_view(cache: dict, gran: str) -> None:
    _coverage_header(cache)
    records = cache["records"]
    console.print(f"[bold]Value trend by {gran}[/bold]\n")
    by_provider: dict[str, list[dict]] = {}
    for r in records:
        by_provider.setdefault(ledger.provider_of(r), []).append(r)

    t = Table(box=box.SIMPLE)
    t.add_column("provider")
    t.add_column(f"value / {gran}")
    t.add_column("buckets", justify="right")
    t.add_column("total value", justify="right")
    for name, recs in sorted(by_provider.items(),
                             key=lambda kv: -sum(b["value"] for b in ledger.rollup(kv[1], gran).values())):
        buckets = ledger.rollup(recs, gran)
        vals = [b["value"] for b in buckets.values()]
        t.add_row(name, _sparkline(vals), str(len(buckets)), _money(sum(vals)))
    console.print(t)


def _provenance_view(cache: dict, provider: str | None) -> None:
    _coverage_header(cache)
    records = cache["records"]
    rows = [r for r in records if provider is None or ledger.provider_of(r) == provider]
    rows.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
    rates = ledger.blended_rates(records)

    title = f"Contributing records{f' — {provider}' if provider else ''} (latest 40)"
    t = Table(box=box.SIMPLE, title=title)
    for col in ("date", "time", "source", "model", "tokens", "value", "basis"):
        t.add_column(col, justify="right" if col in ("tokens", "value") else "left")
    for r in rows[:40]:
        v, _ms, basis = ledger.classify_record(r, rates)
        t.add_row(r["date"], r["time"], r["source"], r["model"],
                  f"{ledger.total_tokens(r):,}",
                  "⚠" if v is None else _money(v), basis)
    console.print(t)
    console.print(f"[dim]{len(rows)} records match; showing latest 40.[/dim]")


def _pct(x: float | None) -> str:
    if x is None:
        return "—"
    style = "green" if x >= 0 else "red"
    return f"[{style}]{x:+.0%}[/{style}]"


def _periods_table(summary: dict) -> Table:
    grain = summary["grain"]
    base = summary["baseline"]
    t = Table(box=box.SIMPLE, title=f"By {grain}")
    t.add_column(grain)
    t.add_column("days", justify="right")
    t.add_column("calls", justify="right")
    t.add_column("spend", justify="right")
    t.add_column("value", justify="right")
    t.add_column("net", justify="right")
    t.add_column("val/day", justify="right")
    t.add_column("vs avg", justify="right")
    t.add_column("note", style="dim")

    for p in summary["periods"]:
        notes = list(p["notes"])
        if p["in_progress"]:
            notes.insert(0, "in progress — full plan billed, value accrued to date")
        for f in p["flagged"]:
            notes.append(f"{f['source']} {f['sessions']} sessions ⚠")

        if p["measured"]:
            value = _money(p["value"])
            # A floor, not a figure, whenever a provider's value is unknowable.
            net = ("≥" if p["net_is_floor"] else "") + _money(p["net"])
            per_day = _money(p["value_per_day"])
        else:
            value, net, per_day = "[yellow]⚠ unmeasured[/yellow]", "—", "—"
            notes.append(f"no measured source active in this {grain}")

        t.add_row(
            f"[bold]{p['key']}[/bold]",
            f"{p['active_days']}/{p['elapsed_days']}",
            f"{p['calls']:,}" if p["calls"] else "—",
            _money(p["spend"]),
            value, net, per_day,
            _pct(p["vs_avg"]),
            "; ".join(notes),
        )

    if base["n"]:
        t.add_section()
        t.add_row("[bold]AVERAGE[/bold]", "", "", _money(base["spend"]), _money(base["value"]),
                  _money(base["net"]), _money(base["value_per_day"]), "", base["note"])
    return t


def _periods_view(cache: dict, grains: list[str]) -> None:
    _coverage_header(cache)
    console.print(
        "[dim]'vs avg' compares value per elapsed day against the mean of complete, "
        "measured periods only — an in-progress period, or one predating the measured "
        "data, is shown but never averaged in.[/dim]\n"
    )
    for grain in grains:
        s = ledger_periods.summarize(cache, grain)
        console.print(_periods_table(s))
        if not s["baseline"]["n"]:
            console.print(f"[yellow]⚠[/yellow] {s['baseline']['note']}")
        if s["empty"]:
            console.print(f"[dim]{len(s['empty'])} {grain}(s) with no recorded activity "
                          f"omitted: {', '.join(s['empty'])}[/dim]")
        console.print()


def _sources_view(cache: dict) -> None:
    t = Table(box=box.SIMPLE, title="Sources")
    for col in ("source", "measurable", "coverage", "count"):
        t.add_column(col)
    for s in cache["sources"]:
        c = cache["coverage"].get(s["source"], {})
        span = f"{c.get('first')}→{c.get('last')}" if c.get("first") else "—"
        t.add_row(s["source"], "yes" if s["measurable"] else "no ⚠", span, str(c.get("count", 0)))
    console.print(t)


def _activity_view(cache: dict, gran: str, since: str | None, until: str | None,
                   last: int | None) -> None:
    if last:
        today = datetime.now(timezone.utc).date()
        since, until = (today - timedelta(days=last)).isoformat(), today.isoformat()
    out = activity.summarize(cache, gran=gran, since=since, until=until)
    _coverage_header({"coverage": out["coverage"]})
    console.print(
        f"[dim]span = measured first→last per session "
        f"({out['session_gap_min']}-min gap); "
        f"active = estimated inter-event gaps ≤ {out['active_gap_min']} min. "
        f"Flagged sources contribute session counts, never minutes.[/dim]\n"
    )

    t = Table(box=box.SIMPLE_HEAVY, title=f"What we did — by {gran}")
    # Flagged counts and the time basis live in the all-time line and narrative,
    # so the table stays readable on an 80-column terminal
    widths = {gran: 9, "sessions": 8, "calls": 9, "tokens": 14, "span min": 9,
              "active min": 10}
    for col, width in widths.items():
        t.add_column(col, min_width=width, no_wrap=True,
                     justify="right" if col in
                     ("sessions", "calls", "tokens", "span min", "active min", "flagged")
                     else "left")
    for key, b in out["buckets"].items():
        t.add_row(
            f"[bold]{key}[/bold]", str(b["sessions"]), f"{b['calls']:,}",
            f"{b['tokens']:,}", f"{b['span_minutes']:.0f}",
            f"~{b['active_minutes']:.0f}",
        )
    console.print(t)

    all_time = activity.summarize(cache, gran="all", since=since, until=until)["totals"]
    console.print(
        f"[bold]All-time in window — {all_time['calls']:,} calls · "
        f"{all_time['tokens']:,} tokens · {all_time['sessions']} sessions · "
        f"{all_time['span_minutes']:.0f} min span measured · "
        f"~{all_time['active_minutes']:.0f} min active estimated · "
        f"{all_time['flagged_sessions']} flagged sessions[/bold]\n"
    )

    console.print("[bold]Per-bucket narrative[/bold]")
    for key, b in out["buckets"].items():
        console.print(f"  {key} — {activity.narrative(b)}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="journal", description="Inference ledger.")
    p.add_argument("--by", dest="gran", default="month", choices=ledger.GRANULARITIES,
                   help="granularity for trend/rollup views")
    p.add_argument("--view", default="ledger",
                   choices=["ledger", "trend", "periods", "provenance", "sources",
                            "dashboard", "activity"])
    p.add_argument("--activity-by", dest="activity_by", default="week",
                   choices=["day", "week", "month"], help="bucket for the activity view")
    p.add_argument("--last", type=int, default=None, metavar="DAYS",
                   help="limit the activity view to the last DAYS")
    p.add_argument("--source", default=None,
                   help="filter the activity view to one harness (claude, opencode, …)")
    p.add_argument("--grain", default=None, choices=ledger_periods.GRAINS,
                   help="restrict the periods view to one grain (default: all three)")
    p.add_argument("--provider", default=None, help="filter provenance to one provider")
    p.add_argument("--sync", action="store_true", help="force a fresh ingest first")
    p.add_argument("--verify", action="store_true", help="run only the integrity gate")
    p.add_argument("--open", action="store_true",
                   help="open the dashboard in a browser after writing it")
    p.add_argument("--period", default="all", choices=["month", "year", "all"],
                   help="restrict the report to this calendar month / year to date")
    p.add_argument("--since", default=None, metavar="YYYY-MM-DD")
    p.add_argument("--until", default=None, metavar="YYYY-MM-DD")
    p.add_argument("--export", action="store_true",
                   help="write out/journal.{html,md,png,pdf} (implied by --sync)")
    p.add_argument("--init-key", action="store_true",
                   help="create the local 32-byte encryption key (0600), refuse overwrite")
    p.add_argument("--export-encrypted", action="store_true",
                   help="write out/ledger.enc.json — full cache + activity, AES-GCM encrypted")
    p.add_argument("--decrypt", action="store_true",
                   help="read out/ledger.enc.json back with the local key and prove the round trip")
    args = p.parse_args(argv)

    if args.init_key:
        from engine import crypto
        console.print(f"[green]✓[/green] wrote key → [bold]{crypto.init_key()}[/bold]")
        return 0
    if args.decrypt:
        from engine import crypto
        dest = REPO_ROOT / "out" / "ledger.enc.json"
        payload = crypto.decrypt(dest.read_bytes())
        n = len(payload["cache"]["records"])
        console.print(f"[green]✓[/green] decrypted {dest} — {n:,} records, "
                      f"{payload['activity']['totals']['calls']:,} activity calls")
        return 0

    cache = ingest.load(force_sync=args.sync)

    if args.export_encrypted:
        from engine import crypto
        payload = {
            "generated": datetime.now(timezone.utc).date().isoformat(),
            "cache": cache,
            "activity": activity.summarize(cache, gran="all"),
        }
        dest = REPO_ROOT / "out" / "ledger.enc.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(crypto.encrypt(payload))
        console.print(f"[green]✓[/green] encrypted artifact → [bold]{dest}[/bold] "
                      f"({dest.stat().st_size:,} bytes; key stays local)")
        return 0

    # Integrity preflight guards *money* figures. The activity view reports time
    # and counts from raw timestamps — no pricing involved — so an unpriced model
    # must not block it. Money views and exports still fail before any number shows.
    money_view = (args.view in ("ledger", "trend", "periods", "provenance",
                               "sources", "dashboard") or args.export)
    fails = integrity.check(cache) if money_view or args.verify else []
    if args.verify:
        if fails:
            console.print("[red]INTEGRITY FAILED[/red]")
            for f in fails:
                console.print(f"  [red]✗[/red] {f}")
            return 1
        console.print("[green]✓ integrity OK[/green] — every model priced-or-flagged, "
                      "totals reconcile, coverage recorded.")
        return 0
    if fails:
        console.print("[red]INTEGRITY FAILED — refusing to report possibly-wrong numbers:[/red]")
        for f in fails:
            console.print(f"  [red]✗[/red] {f}")
        return 2

    # Exports run against the FULL history — they carry their own month/year
    # sections — and are written before any window narrows the view.
    if args.export or args.sync:
        from tui import export
        written, problems = export.write_all(cache)
        for path in written:
            console.print(f"[green]✓[/green] wrote [bold]{path}[/bold]")
        for problem in problems:
            console.print(f"[yellow]⚠[/yellow] {problem}")

    today = datetime.now(timezone.utc).date().isoformat()
    since, until = args.since, args.until
    if args.period == "month":
        since, until = since or today[:7] + "-01", until or today
    elif args.period == "year":
        since, until = since or today[:4] + "-01-01", until or today
    if since or until:
        cache = ledger.window(cache, since, until)
        console.print(f"[dim]Window — {since or 'start'} → {until or 'now'}[/dim]")

    if args.view == "ledger":
        _ledger_view(cache)
    elif args.view == "trend":
        _trend_view(cache, args.gran)
    elif args.view == "periods":
        _periods_view(cache, [args.grain] if args.grain else ledger_periods.GRAINS)
    elif args.view == "provenance":
        _provenance_view(cache, args.provider)
    elif args.view == "sources":
        _sources_view(cache)
    elif args.view == "dashboard":
        from tui import dashboard
        path = dashboard.write(cache)
        console.print(f"[green]✓[/green] wrote dashboard → [bold]{path}[/bold]")
        if args.open:
            import webbrowser
            webbrowser.open(path.as_uri())
    elif args.view == "activity":
        if args.source:
            cache = {**cache,
                     "records": [r for r in cache["records"] if r["source"] == args.source],
                     "flagged": [f for f in cache["flagged"] if f["source"] == args.source]}
        _activity_view(cache, args.activity_by, args.since, args.until, args.last)
    return 0


if __name__ == "__main__":
    sys.exit(main())
