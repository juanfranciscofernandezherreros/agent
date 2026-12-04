"""Shared tool registry for local agent sessions. Read-only unless explicitly enabled."""
from __future__ import annotations

import difflib
import hashlib
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .codegen import _redact

EXCLUDED = {".git", ".ssh", ".aws", ".azure", ".venv", "venv", "vendor",
            "node_modules", "storage", "secrets", "__pycache__", "build", "dist",
            "reports", "workspaces", "logs", "target", ".next", "data"}
MAX_FILE = 256_000
MAX_FILES = 10_000
MAX_RESULTS = 100
TEXT_SUFFIXES = {".py", ".php", ".java", ".kt", ".js", ".jsx", ".ts", ".tsx",
                 ".go", ".rs", ".cs", ".rb", ".sql", ".md", ".txt", ".json",
                 ".yaml", ".yml", ".xml", ".toml", ".ini", ".cfg", ".html",
                 ".css", ".sh", ".ps1", ".proto", ".avsc", ".properties"}
SECRET_NAMES = re.compile(r"(?i)(credential|secret|password|token|^id_rsa|^id_ed25519)")


def safe_path(root: Path, name: str) -> Path:
    root = root.resolve(strict=True)
    rel = Path(name)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts or rel.drive:
        raise ValueError("Ruta no permitida")
    current = root
    for part in rel.parts:
        lower = part.lower()
        if (lower in EXCLUDED or lower.startswith(".") or SECRET_NAMES.search(lower)
                or lower.endswith((".pem", ".key", ".pfx", ".p12", ".jks", ".db", ".sqlite"))):
            raise ValueError("Ruta excluida")
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise ValueError("Enlace no permitido")
    current.resolve().relative_to(root)
    return current


def _read(path: Path) -> str:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE:
        raise ValueError("Archivo no regular o demasiado grande")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE or b"\x00" in raw:
        raise ValueError("Archivo binario o demasiado grande")
    return raw.decode("utf-8")


def iter_files(root: Path):
    seen = 0
    for folder, dirs, names in os.walk(root, followlinks=False):
        allowed = []
        for name in sorted(dirs):
            try:
                safe_path(root, str((Path(folder) / name).relative_to(root)))
                allowed.append(name)
            except ValueError:
                pass
        dirs[:] = allowed
        for name in sorted(names):
            seen += 1
            if seen > MAX_FILES:
                return
            try:
                path = safe_path(root, str((Path(folder) / name).relative_to(root)))
                if path.suffix.lower() in TEXT_SUFFIXES and path.is_file():
                    yield path
            except (OSError, ValueError):
                continue


@dataclass(frozen=True)
class ToolSpec:
    fields: dict[str, type]
    optional: dict[str, type]
    permission: str
    description: str


TOOLS = {
    "symbols": ToolSpec({"query": str}, {}, "read", "Buscar símbolos Python mediante AST"),
    "impact": ToolSpec({"path": str}, {}, "read", "Importadores Python potencialmente afectados"),
    "list": ToolSpec({}, {}, "read", "Listar archivos de código"),
    "read": ToolSpec({"path": str}, {"start": int, "end": int}, "read", "Leer líneas con numeración"),
    "search": ToolSpec({"query": str}, {}, "read", "Búsqueda literal en código"),
    "write": ToolSpec({"path": str, "content": str}, {}, "write", "Proponer reemplazo con diff"),
    "command": ToolSpec({"argv": list}, {}, "runtime", "Ejecutar comando autorizado"),
    "tinker": ToolSpec({"code": str}, {}, "runtime", "Ejecutar PHP en entorno autorizado"),
    "done": ToolSpec({"message": str}, {}, "read", "Resumen final"),
}


def validate_action(action: dict) -> dict:
    if not isinstance(action, dict) or not isinstance(action.get("action"), str):
        raise ValueError("Se requiere un objeto con action")
    spec = TOOLS.get(action["action"])
    if spec is None or set(action) - {"action"} - spec.fields.keys() - spec.optional.keys():
        raise ValueError("Herramienta o parámetros desconocidos")
    for field, kind in {**spec.fields, **spec.optional}.items():
        if field not in action:
            if field in spec.fields:
                raise ValueError("Falta " + field)
            continue
        value = action[field]
        if type(value) is not kind or isinstance(value, str) and len(value) > MAX_FILE:
            raise ValueError("Parámetro inválido: " + field)
    if action["action"] == "command":
        argv = action["argv"]
        if not argv or len(argv) > 64 or any(type(x) is not str or len(x) > 4096 or "\x00" in x for x in argv):
            raise ValueError("Argumentos de comando inválidos")
    return action


def tool_catalog() -> list[dict]:
    return [{"action": name, "required": {k: v.__name__ for k, v in spec.fields.items()},
             "optional": {k: v.__name__ for k, v in spec.optional.items()},
             "permission": spec.permission, "description": spec.description}
            for name, spec in TOOLS.items()]


class AgentCore:
    def __init__(self, root: Path, *, allow_write=False, allow_runtime=False,
                 approve: Callable[[str], bool] = lambda _: False,
                 runtime: Callable[[dict], object] | None = None):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Se requiere una carpeta")
        self.allow_write = allow_write
        self.allow_runtime = allow_runtime
        self.approve = approve
        self.runtime = runtime

    def execute(self, action: dict):
        action = validate_action(action)
        kind = action["action"]
        permission = TOOLS[kind].permission
        if permission == "write" and not self.allow_write:
            raise PermissionError("Modo solo lectura")
        if permission == "runtime":
            if not self.allow_runtime or self.runtime is None:
                raise PermissionError("Runtime desactivado")
            return self.runtime(action)
        if kind in {"symbols", "impact"}:
            from .agent_graph import build_graph, impact
            graph = build_graph(self.root)
            if kind == "impact":
                path = safe_path(self.root, action["path"]).relative_to(self.root).as_posix()
                return impact(graph, path)
            query = action["query"].casefold()
            if not query or len(query) > 500:
                raise ValueError("Consulta inválida")
            matches = [node for node in graph["nodes"] if query in node["name"].casefold()]
            return {"matches": matches[:100], "truncated": graph["truncated"] or len(matches) > 100,
                    "errors": graph["errors"][:20], "limitations": graph["limitations"]}
        if kind == "list":
            files = [str(p.relative_to(self.root)) for p in iter_files(self.root)]
            return {"files": files[:500], "truncated": len(files) > 500, "scan_limit": MAX_FILES}
        if kind == "search":
            query = action["query"].casefold()
            if not query or len(query) > 500:
                raise ValueError("Consulta inválida")
            matches = []
            for path in iter_files(self.root):
                try:
                    for number, line in enumerate(_read(path).splitlines(), 1):
                        if query in line.casefold():
                            matches.append({"path": str(path.relative_to(self.root)), "line": number,
                                            "text": _redact(line[:500])})
                            if len(matches) >= MAX_RESULTS:
                                return {"matches": matches, "truncated": True}
                except (OSError, ValueError):
                    continue
            return {"matches": matches, "scan_limit": MAX_FILES}
        if kind == "done":
            return action["message"]
        path = safe_path(self.root, action["path"])
        if path.suffix.lower() not in TEXT_SUFFIXES:
            raise ValueError("Tipo de archivo no admitido")
        if kind == "read":
            start, end = action.get("start", 1), action.get("end", action.get("start", 1) + 199)
            if start < 1 or end < start or end - start >= 300:
                raise ValueError("Rango de líneas inválido")
            lines = _read(path).splitlines()
            return {"path": action["path"], "total_lines": len(lines),
                    "lines": [{"line": n, "text": _redact(line[:2000])}
                              for n, line in enumerate(lines[start-1:end], start)]}
        old = _read(path) if path.exists() else None
        new = action["content"]
        if len(new.encode("utf-8")) > MAX_FILE or "\x00" in new:
            raise ValueError("Contenido demasiado grande o binario")
        diff = "".join(difflib.unified_diff((old or "").splitlines(True), new.splitlines(True),
                                            fromfile=action["path"], tofile=action["path"]))
        if old == new:
            return {"status": "unchanged"}
        if not self.approve(diff or "Crear archivo vacío: " + action["path"]):
            return {"status": "denied"}
        path = safe_path(self.root, action["path"])
        if (_read(path) if path.exists() else None) != old:
            raise ValueError("El archivo cambió durante la aprobación")
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".agent-")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(new.encode("utf-8"))
            if path.exists():
                os.chmod(temp, stat.S_IMODE(path.stat().st_mode))
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
        return {"status": "written", "path": action["path"],
                "sha256": hashlib.sha256(new.encode("utf-8")).hexdigest()}
