"""Opt-in single-file edits. Journal is local and contains original source."""
import hashlib
import sqlite3
import uuid
from contextlib import closing
from .agent_core import AgentCore, safe_path, _read, MAX_FILE
from .studio_review import preview_patch
from .codegen import _redact

def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

class EditJournal:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS edits (
                id TEXT PRIMARY KEY, root TEXT NOT NULL, path TEXT NOT NULL,
                before TEXT NOT NULL, after_hash TEXT NOT NULL, state TEXT NOT NULL)""")

    def apply(self, root, name, proposed, expected, approved):
        if not approved:
            raise PermissionError("Aprobación explícita requerida")
        preview = preview_patch(root, name, proposed)
        old = _read(safe_path(root, name))
        if digest(old) != expected:
            raise ValueError("Archivo modificado desde la vista previa")
        if not preview["changed"]:
            return {"status":"unchanged"}
        if preview["truncated"] or _redact(old) != old or _redact(proposed) != proposed:
            raise ValueError("No se admiten diffs truncados ni contenido con secretos detectados")
        ident = str(uuid.uuid4())
        with closing(sqlite3.connect(self.path)) as con, con:
            if con.execute("SELECT COUNT(*) FROM edits WHERE state IN ('pending','applied')").fetchone()[0] >= 100:
                raise ValueError("Límite de checkpoints alcanzado")
            con.execute("INSERT INTO edits VALUES (?,?,?,?,?,?)",
                        (ident,str(root.resolve()),name,old,digest(proposed),"pending"))
        core = AgentCore(root,allow_write=True,approve=lambda _: _read(safe_path(root,name)) == old)
        result = core.execute({"action":"write","path":name,"content":proposed})
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("UPDATE edits SET state=? WHERE id=?",("applied" if result["status"]=="written" else "cancelled",ident))
        return {**result,"checkpoint":ident}

    def list(self, root):
        with closing(sqlite3.connect(self.path)) as con:
            return [{"id":i,"path":p,"state":s} for i,p,s in con.execute(
                "SELECT id,path,state FROM edits WHERE root=? AND state IN ('pending','applied') ORDER BY rowid DESC LIMIT 100",(str(root.resolve()),))]

    def undo(self, root, ident, approved):
        if not approved:
            raise PermissionError("Aprobación explícita requerida")
        with closing(sqlite3.connect(self.path)) as con:
            row = con.execute("SELECT path,before,after_hash FROM edits WHERE id=? AND root=? AND state IN ('pending','applied')",
                              (ident,str(root.resolve()))).fetchone()
        if not row:
            raise ValueError("Checkpoint inexistente")
        name, before, after = row
        current = _read(safe_path(root,name))
        if digest(current) != after:
            raise ValueError("Conflicto: archivo modificado después del cambio")
        result = AgentCore(root,allow_write=True,approve=lambda _: digest(_read(safe_path(root,name)))==after).execute({"action":"write","path":name,"content":before})
        if result["status"]=="written":
            with closing(sqlite3.connect(self.path)) as con, con:
                con.execute("UPDATE edits SET state='restored',before='' WHERE id=?",(ident,))
        return result
