import json, sqlite3
from pathlib import Path

DB = Path(__file__).with_name("krishi.db")


def _run(sql, args=()):
    con = sqlite3.connect(DB)
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, data TEXT, updated TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS seq(n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT)")
        rows = con.execute(sql, args).fetchall()
    con.close()
    return rows


def load(sid):
    rows = _run("SELECT data FROM reports WHERE id=?", (sid,))
    return json.loads(rows[0][0]) if rows else None


def save(sid, data):
    _run("INSERT OR REPLACE INTO reports VALUES(?,?,datetime('now','localtime'))", (sid, json.dumps(data, ensure_ascii=False)))


def history():
    return [dict(json.loads(d), id=i, updated=u) for i, d, u in _run("SELECT id,data,updated FROM reports ORDER BY updated DESC")]


def next_ref():
    n = _run("INSERT INTO seq(id) VALUES('r') RETURNING n")[0][0]
    return f"KV-{n:05d}"
