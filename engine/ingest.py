"""Ingest: enumerate sources, parse measurable ones into TokenRecords, summarise
unmeasurable ones (session counts + dates only, never fabricated tokens/cost),
compute per-source date coverage, and write the normalized record cache the TUI
reads. One command (:func:`sync`) refreshes everything.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import loader  # noqa: F401  (side effect: puts cc-config on sys.path)
from . import opencode_v2
from parsers import claude as claude_parser
from parsers import kimi as kimi_parser
from parsers import opencode as opencode_parser

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE = REPO_ROOT / ".cache" / "records.json"

GEMINI_TMP = Path.home() / ".gemini" / "tmp"
CODEX_SESSIONS = Path.home() / ".codex" / "sessions"

# Authoritative source registry: (name, measurable?). Measurable sources carry
# per-call token/cost data; unmeasurable ones do not and are flagged.
SOURCES = [
    ("claude", True),
    ("opencode", True),
    ("gemini", False),
    ("codex", False),
    ("kimi", True),
]


def enumerate_sources() -> list[dict]:
    return [{"source": n, "measurable": m} for n, m in SOURCES]


# --- measurable sources ----------------------------------------------------

def _parse_measurable() -> list:
    records = []
    for parser in (claude_parser, opencode_parser, kimi_parser, opencode_v2):
        _events, recs = parser.sync({})
        records.extend(recs)
    return records


# --- unmeasurable sources (flagged: counts + dates, no fabricated numbers) --

def _flagged(source: str, sessions: int, dates: list[str], note: str,
             extra: dict | None = None) -> dict:
    out = {
        "source": source,
        "measurable": False,
        "sessions": sessions,
        # EXACTLY one entry per session, so a windowed report can recount the
        # sessions in range instead of reusing the whole-history figure.
        # ``len(dates) == sessions`` is an invariant the ledger relies on.
        "dates": sorted(dates),
        "first_date": min(dates) if dates else None,
        "last_date": max(dates) if dates else None,
        "note": note,
    }
    if extra:
        out.update(extra)
    return out


def _gemini_summary() -> dict:
    """~/.gemini/tmp/*/logs.json holds user prompts only — no tokens/cost/model."""
    # sessionId -> the first day it appears, so each session is dated exactly once.
    sessions: dict[str, str] = {}
    prompts = 0
    for f in sorted(GEMINI_TMP.glob("*/logs.json")):
        try:
            data = json.loads(f.read_text())
        except Exception:
            continue
        if not isinstance(data, list):
            continue
        for e in data:
            if not isinstance(e, dict):
                continue
            sid, ts = e.get("sessionId"), e.get("timestamp")
            if sid and ts:
                day = str(ts)[:10]
                if day < sessions.get(sid, day):
                    sessions[sid] = day
                else:
                    sessions.setdefault(sid, day)
            if e.get("type") == "user":
                prompts += 1
    return _flagged(
        "gemini", len(sessions), sorted(sessions.values()),
        "prompts-only logs; no token/cost/model data (verified). Cost unmeasured.",
        {"prompts": prompts},
    )


def _codex_summary() -> dict:
    """~/.codex/sessions/**/rollout-*.jsonl: rich activity but no usable token
    accounting — token_count events carry rate-limit windows only (info=null),
    and the plan is a flat subscription. Sessions + turns + dates are honest;
    tokens/cost are unmeasured."""
    files = sorted(CODEX_SESSIONS.glob("**/rollout-*.jsonl"))
    dates: list[str] = []
    turns = 0
    for f in files:
        parts = f.parts
        if len(parts) >= 4 and parts[-4].isdigit():
            dates.append(f"{parts[-4]}-{parts[-3]}-{parts[-2]}")
        try:
            for line in f.read_text().splitlines():
                if '"agent_message"' in line:
                    turns += 1
        except Exception:
            continue
    return _flagged(
        "codex", len(files), dates,
        "subscription (pro plan); token_count events are rate-limits only, no "
        "usage. Cost unmeasured.",
        {"agent_turns": turns},
    )


# --- coverage + cache ------------------------------------------------------

def _coverage(records: list, flagged: list[dict]) -> dict:
    cov: dict[str, dict] = {}
    by: dict[str, list[str]] = {}
    for r in records:
        src = r["source"] if isinstance(r, dict) else r.source.value
        day = r["date"] if isinstance(r, dict) else r.date
        by.setdefault(src, []).append(day)
    for src, dates in by.items():
        cov[src] = {"first": min(dates), "last": max(dates),
                    "count": len(dates), "measured": True}
    for fl in flagged:
        cov[fl["source"]] = {"first": fl["first_date"], "last": fl["last_date"],
                             "count": fl["sessions"], "measured": False}
    return cov


def sync() -> dict:
    """Refresh every source and write the normalized record cache."""
    records = _parse_measurable()
    flagged = [_gemini_summary(), _codex_summary()]
    cache = {
        # vendored parsers yield TokenRecord objects; local adapters yield the
        # same normalized dict directly
        "records": [r.to_dict() if hasattr(r, "to_dict") else r for r in records],
        "flagged": flagged,
        "coverage": _coverage(records, flagged),
        "sources": enumerate_sources(),
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=1))
    return cache


def load(force_sync: bool = False) -> dict:
    if force_sync or not CACHE.exists():
        return sync()
    return json.loads(CACHE.read_text())
