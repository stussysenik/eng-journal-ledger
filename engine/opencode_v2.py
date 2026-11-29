"""Adapter for opencode's v2 storage tables.

The pinned cc-config parser reads the legacy ``message`` table, which stopped
receiving writes in October 2026. Current sessions live in ``session_v2`` /
``session_message``: one assistant row per call carrying ``data.tokens``,
``data.model``, ``data.cost`` and a millisecond ``time.created``. This adapter
emits the same normalized record dict as the vendored parsers so the ledger and
activity engine need no changes.

Read-only, incremental by ``time_created``, standard library only.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"
SOURCE = "opencode"


def _record(row: tuple, projects: dict[str, str]) -> dict | None:
    _id, _sid, created, raw, project_id, directory = row
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    tokens = data.get("tokens") or {}
    model = (data.get("model") or {}).get("id") or "unknown"
    ts = (data.get("time") or {}).get("created") or created
    if not ts:
        return None
    dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).astimezone()
    cache = tokens.get("cache") or {}
    cin = int(cache.get("read", 0) or 0)
    cw = int(cache.get("write", 0) or 0)
    cost = float(data.get("cost", 0.0) or 0.0)
    return {
        "source": SOURCE, "date": dt.strftime("%Y-%m-%d"), "time": dt.strftime("%H:%M:%S"),
        "project": projects.get(project_id) or (Path(directory).name if directory else "opencode"),
        "model": model, "model_short": model.split("/")[-1],
        "input_tokens": int(tokens.get("input", 0) or 0),
        "output_tokens": int(tokens.get("output", 0) or 0),
        "cache_read": cin, "cache_write_5m": cw, "cache_write_1h": 0,
        "cost": cost, "cost_without_cache": cost, "cache_savings": 0.0,
        "cache_write": cw,
    }


def sync(state: dict | None = None) -> tuple[list, list[dict]]:
    """Return ``([], records)`` from assistant messages in the v2 tables."""
    if not DB.exists():
        return [], []
    state = state if state is not None else {}
    cursor = int(state.get("v2_last_time_created", 0) or 0)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        projects = {pid: name for pid, name in con.execute("select id, name from project")}
        rows = con.execute(
            "select m.id, m.session_id, m.time_created, m.data, s.project_id, s.directory "
            "from session_message m left join session_v2 s on s.id = m.session_id "
            "where m.type = 'assistant' and m.time_created > ? "
            "order by m.time_created", (cursor,),
        ).fetchall()
        records = [r for row in rows if (r := _record(row, projects)) is not None]
        if rows:
            state["v2_last_time_created"] = max(row[2] for row in rows)
        return [], records
    finally:
        con.close()
