"""Render the inference ledger as a self-contained HTML dashboard.

One file, zero runtime dependencies, nothing leaves the machine: the payload is
embedded as JSON and drawn client-side as inline SVG. The numbers are produced by
:mod:`engine.series`, which classifies every record through the same ledger the
terminal views use — so this dashboard cannot disagree with `journal`'s tables.
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

from engine import series
from .dashboard_assets import CSS, JS

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "out" / "journal.html"


def _money(x: float | None) -> str:
    if x is None:  # unmeasurable side — shown as unknown, never as $0
        return "—"
    if abs(x) < 0.005:  # kill negative-zero from value≈spend rounding
        x = 0.0
    return ("-" if x < 0 else "") + f"${abs(x):,.2f}"


def _tok(x: int) -> str:
    if x >= 1e9:
        return f"{x / 1e9:.1f}B"
    if x >= 1e6:
        return f"{x / 1e6:.1f}M"
    if x >= 1e3:
        return f"{x / 1e3:.0f}K"
    return str(x)


def _hero(payload: dict) -> str:
    tot = payload["totals"]
    net = tot["net"]
    cls = "" if net >= 0 else " neg"
    return f"""
      <div class="card">
        <div class="hero-lbl">Net position — value captured minus spend</div>
        <div class="hero-num{cls}">{_money(net)}</div>
        <div class="hero-note">{html.escape(payload["headline"])}</div>
      </div>"""


def _tiles(payload: dict) -> str:
    tot = payload["totals"]
    provs = payload["providers"]
    tokens = sum(p["tokens"] for p in provs)
    calls = sum(p["calls"] for p in provs)
    unmeasured = sum(p["unmeasured"] for p in provs)
    tiles = [
        (_money(tot["value"]), "API-equivalent value", "what the same calls would cost at list price"),
        (_money(tot["spend"]), "Metered spend", "actually paid, measurable sources"),
        (_tok(tokens), "Tokens", f"{_tok(unmeasured)} free / self-hosted"),
        (f"{calls:,}", "Priced calls", "every one traces to a raw record"),
    ]
    cells = "".join(
        f'<div class="tile"><div class="v">{v}</div>'
        f'<div class="l">{html.escape(l)}</div><div class="s">{html.escape(s)}</div></div>'
        for v, l, s in tiles
    )
    return f'<div class="tiles">{cells}</div>'


def _coverage(payload: dict) -> str:
    parts = []
    for src, c in sorted(payload["coverage"].items()):
        span = f"{c['first']}→{c['last']}" if c.get("first") else "no data"
        warn = "" if c.get("measured") else ' <span class="warn">⚠ unmeasured</span>'
        parts.append(f"{html.escape(src)}: {span} ({c['count']:,}){warn}")
    return '<div class="coverage">Coverage — ' + "  |  ".join(parts) + "</div>"


def _prov_table(payload: dict) -> str:
    rows = ""
    mode_light = True  # summary swatch uses light hue; it sits on a themed surface fine
    for p in payload["providers"]:
        color = p["color"]["light"]
        if p["unmeasured"]:
            note = f'<span class="warn"> ⚠ {_tok(p["unmeasured"])} tok unmeasured</span>'
        elif p["net"] is None:
            note = '<span class="warn"> ⚠ value unmeasured</span>'
        else:
            note = ""
        rows += (
            f'<tr><td><span class="name"><span class="swatch" '
            f'style="background:{color}"></span>{html.escape(p["name"])}</span></td>'
            f'<td>{_money(p["spend"])}</td><td>{_money(p["value"])}</td>'
            f'<td class="pos">{_money(p["net"])}</td>'
            f'<td>{p["calls"]:,}</td><td>{_tok(p["tokens"])}{note}</td></tr>'
        )
    tot = payload["totals"]
    tokens = sum(p["tokens"] for p in payload["providers"])
    calls = sum(p["calls"] for p in payload["providers"])
    foot = (
        f'<tr><td>AGGREGATE</td><td>{_money(tot["spend"])}</td>'
        f'<td>{_money(tot["value"])}</td><td>{_money(tot["net"])}</td>'
        f'<td>{calls:,}</td><td>{_tok(tokens)}</td></tr>'
    )
    return f"""
      <table class="prov">
        <thead><tr><th>Provider</th><th>Spend</th><th>Value</th><th>Net</th>
          <th>Calls</th><th>Tokens</th></tr></thead>
        <tbody>{rows}</tbody>
        <tfoot>{foot}</tfoot>
      </table>"""


def _flagged(payload: dict) -> str:
    if not payload["flagged"]:
        return ""
    items = ""
    for f in payload["flagged"]:
        span = f"{f['first']}→{f['last']}" if f["first"] else "no dates"
        items += (
            f'<div class="flag"><span class="tag">⚠ {html.escape(f["source"])}</span>'
            f'<span>{f["sessions"]:,} sessions · {span} · cost unmeasured — '
            f'{html.escape(f["note"])}</span></div>'
        )
    return f'<div class="flagged">{items}</div>'


def _chart(cid: str, title: str, desc: str, dot_legend: bool) -> str:
    return f"""
      <section class="chart card">
        <h2>{html.escape(title)}</h2>
        <div class="desc">{html.escape(desc)}</div>
        <div class="legend" id="leg-{cid}"></div>
        <div id="chart-{cid}"></div>
        <div class="tip" id="tip-{cid}"></div>
        <details class="data"><summary>Show data table</summary>
          <div id="tbl-{cid}"></div></details>
      </section>"""


def build_html(cache: dict) -> str:
    payload = series.build(cache)
    blob = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    body = f"""
    <div class="wrap">
      <header>
        <div>
          <h1>Inference ledger</h1>
          <p class="sub">Money spent · API-equivalent value captured · net position, over time.</p>
        </div>
        <button class="ghost" id="theme">Theme: auto</button>
      </header>
      {_coverage(payload)}

      <div class="hero">
        {_hero(payload)}
        {_tiles(payload)}
      </div>

      {_prov_table(payload)}

      <div class="controls">
        <div class="seg" role="group" aria-label="Time granularity">
          <button data-gran="day" aria-pressed="false">Day</button>
          <button data-gran="week" aria-pressed="false">Week</button>
          <button data-gran="month" aria-pressed="true">Month</button>
        </div>
        <div class="spacer"></div>
      </div>

      {_chart("net", "Net position over time",
              "API-equivalent value against what you actually paid, per bucket. The gap is the net — spend stays a sliver of value.", False)}
      {_chart("val", "Where the value comes from",
              "API-equivalent value stacked by provider — the mix behind the total.", True)}
      {_chart("tok", "Token usage by provider",
              "Throughput per bucket, stacked by provider. Free / self-hosted volume still shows here even where its dollar value is small.", True)}

      {_flagged(payload)}

      <footer>
        Every figure derives from a raw log record or is flagged ⚠ unmeasured — never a silent $0.
        Value for free / self-hosted models is derived from your own paid usage of the same model, never a guessed list price.
        Generated {generated}. Fully local; nothing left this machine.
      </footer>
    </div>"""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Inference ledger</title>
<style>{CSS}</style>
</head>
<body>
{body}
<script>const DATA={blob};</script>
<script>{JS}</script>
</body>
</html>"""


def write(cache: dict, out: Path = OUT) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_html(cache), encoding="utf-8")
    return out
