"""The v2 adapter reads opencode's current session_message storage."""

import json
import sqlite3

from engine import opencode_v2


def make_db(tmp_path):
    db = tmp_path / "opencode.db"
    con = sqlite3.connect(db)
    con.executescript("""
        create table project (id text, name text);
        create table session_v2 (id text, project_id text, directory text);
        create table session_message (id text, session_id text, type text,
            time_created integer, data text);
    """)
    con.execute("insert into project values ('p1','eng-journal')")
    con.execute("insert into session_v2 values ('s1','p1','/Users/x/eng-journal')")
    msg = {
        "time": {"created": 1795908250036},
        "model": {"id": "hy4-flash-free", "providerID": "opencode"},
        "tokens": {"input": 100, "output": 20, "reasoning": 5,
                   "cache": {"read": 30, "write": 0}},
        "cost": 0.0,
    }
    con.execute("insert into session_message values (?,?,?,?,?)",
                ("m1", "s1", "assistant", 1795908250036, json.dumps(msg)))
    con.execute("insert into session_message values (?,?,?,?,?)",
                ("m2", "s1", "user", 1795908251000, "{}"))
    con.commit()
    con.close()
    return db


def test_v2_records_are_normalized(tmp_path, monkeypatch):
    monkeypatch.setattr(opencode_v2, "DB", make_db(tmp_path))
    _events, records = opencode_v2.sync()
    assert len(records) == 1  # user messages are not calls
    r = records[0]
    assert r["source"] == "opencode"
    assert r["project"] == "eng-journal"
    assert r["model"] == "hy4-flash-free"
    assert r["input_tokens"] == 100 and r["cache_read"] == 30
    assert r["cost"] == 0.0


def test_v2_cursor_is_incremental(tmp_path, monkeypatch):
    monkeypatch.setattr(opencode_v2, "DB", make_db(tmp_path))
    state = {}
    opencode_v2.sync(state)
    assert state["v2_last_time_created"] == 1795908250036
    _events, again = opencode_v2.sync(state)
    assert again == []
