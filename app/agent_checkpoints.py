"""In-memory checkpoints for agent-owned file edits, never a global git reset."""
from dataclasses import dataclass
from pathlib import Path
import os
import tempfile
from .agent_core import safe_path, MAX_FILE

@dataclass(frozen=True)
class Checkpoint:
    path: str
    before: bytes | None
    after: bytes

class Checkpoints:
    def __init__(self, root: Path, limit=20):
        self.root = root.resolve()
        self.limit = limit
        self.entries = []

    def record(self, path, before, after):
        safe_path(self.root, path)
        if len(self.entries) >= self.limit:
            raise ValueError("Límite de checkpoints alcanzado")
        if len(after) > MAX_FILE or before is not None and len(before) > MAX_FILE:
            raise ValueError("Checkpoint demasiado grande")
        self.entries.append(Checkpoint(path, before, after))

    def undo(self, approve):
        if not self.entries:
            return {"status": "empty"}
        entry = self.entries[-1]
        path = safe_path(self.root, entry.path)
        if not path.is_file() or path.stat().st_size > MAX_FILE or path.read_bytes() != entry.after:
            raise ValueError("Conflicto: el archivo cambió fuera del agente")
        if not approve("Restaurar cambio del agente: " + entry.path):
            return {"status": "denied"}
        path = safe_path(self.root, entry.path)
        if not path.is_file() or path.stat().st_size > MAX_FILE or path.read_bytes() != entry.after:
            raise ValueError("Conflicto durante aprobación")
        if entry.before is None:
            path.unlink()
        else:
            mode = path.stat().st_mode
            fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".agent-undo-")
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(entry.before)
                os.chmod(temp, mode)
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
        self.entries.pop()
        return {"status": "restored", "path": entry.path}
