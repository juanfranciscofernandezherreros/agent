"""Local session journal. Never stores raw tool output or file contents."""
import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .llm import render


class SessionStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, root TEXT NOT NULL, created TEXT NOT NULL)""")
            con.execute("""CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL,
                kind TEXT NOT NULL, payload TEXT NOT NULL, created TEXT NOT NULL,
                FOREIGN KEY(session) REFERENCES sessions(id))""")

    def connect(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.execute("PRAGMA foreign_keys=ON")
        return con

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def open(self, root: Path, session_id=None):
        root = str(root.resolve())
        with closing(self.connect()) as con, con:
            if session_id:
                row = con.execute("SELECT root FROM sessions WHERE id=?", (session_id,)).fetchone()
                if not row or row[0] != root:
                    raise ValueError("Sesión inexistente o de otro repositorio")
                return session_id
            session_id = str(uuid.uuid4())
            con.execute("INSERT INTO sessions VALUES (?,?,?)", (session_id, root, self.now()))
            return session_id

    def append(self, session_id, kind, payload):
        # Only approved caller-selected metadata and redacted task/summary text.
        clean = render(payload, 8000)
        if len(clean) >= 8000:
            clean = json.dumps({"truncated": True})
        with closing(self.connect()) as con, con:
            con.execute("INSERT INTO events(session,kind,payload,created) VALUES (?,?,?,?)",
                        (session_id, kind, clean, self.now()))

    def recent(self, session_id, limit=20):
        with closing(self.connect()) as con:
            rows = con.execute("SELECT kind,payload FROM events WHERE session=? ORDER BY seq DESC LIMIT ?",
                               (session_id, min(max(limit, 1), 100))).fetchall()
        return [{"kind": k, "payload": json.loads(p)} for k, p in reversed(rows)]

    def list_for(self, root: Path):
        with closing(self.connect()) as con:
            rows = con.execute("SELECT id,created FROM sessions WHERE root=? ORDER BY created DESC LIMIT 100",
                               (str(root.resolve()),)).fetchall()
        return [{"id": sid, "created": created} for sid, created in rows]

    def delete(self, root: Path, session_id: str):
        with closing(self.connect()) as con, con:
            row = con.execute("SELECT root FROM sessions WHERE id=?", (session_id,)).fetchone()
            if not row or row[0] != str(root.resolve()):
                raise ValueError("Sesión inexistente o de otro repositorio")
            con.execute("DELETE FROM events WHERE session=?", (session_id,))
            con.execute("DELETE FROM sessions WHERE id=?", (session_id,))
