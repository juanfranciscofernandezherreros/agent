"""Trusted development runtime. Not a sandbox."""
import os
import re
import subprocess
from pathlib import Path
from .codegen import _redact


def tinker_command(root: Path, service=""):
    if not (root / "artisan").is_file():
        raise ValueError("No se encontró artisan")
    if service:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}", service):
            raise ValueError("Servicio Compose inválido")
        return ["docker", "compose", "exec", service, "php", "artisan", "tinker"]
    if (root / "vendor/bin/sail").is_file():
        return ["bash", "vendor/bin/sail", "artisan", "tinker"]
    return ["php", "artisan", "tinker"]


def check_development(root):
    env_file = root / ".env"
    if not env_file.is_file() or env_file.is_symlink() or env_file.stat().st_size > 128000:
        raise PermissionError("Se requiere .env local de desarrollo")
    values = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("'").strip('"')
    if values.get("APP_ENV") not in {"local", "testing"} or os.getenv("APP_ENV", "local") not in {"local", "testing"}:
        raise PermissionError("APP_ENV debe ser local o testing")
    if (root / "bootstrap/cache/config.php").exists():
        raise PermissionError("Configuración cacheada: comprobar entorno antes de ejecutar")
    if any(values.get(k) or os.environ.get(k) for k in ("DB_URL", "DATABASE_URL")):
        raise PermissionError("URL DB no admitida")
    if values.get("DB_CONNECTION") != "sqlite":
        raise PermissionError("Modo agente requiere SQLite de pruebas")
    for key in ("DB_CONNECTION", "DB_DATABASE"):
        if key in os.environ and os.environ[key] != values.get(key):
            raise PermissionError("Configuración DB del proceso distinta del proyecto")
    database = values.get("DB_DATABASE")
    if database != ":memory:":
        if not database:
            raise PermissionError("DB_DATABASE debe ser explícita")
        candidate = (root / database).resolve()
        candidate.relative_to(root.resolve())
        if candidate.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise PermissionError("Archivo SQLite no reconocido")


def run_bounded(argv, root, timeout=90):
    # Output memory is not bounded during execution; this is a trusted runtime.
    try:
        result = subprocess.run(argv, cwd=root, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"exit": None, "timeout": True, "output": ""}
    raw = result.stdout
    return {"exit": result.returncode, "timeout": False,
            "output": _redact(raw[-16000:].decode("utf-8", errors="replace")),
            "truncated": len(raw) > 16000}


class TrustedRuntime:
    def __init__(self, root, approve, service=""):
        self.root, self.approve, self.service = root, approve, service

    def __call__(self, action):
        if action["action"] == "tinker":
            check_development(self.root)
            if self.service or (self.root / "vendor/bin/sail").is_file():
                raise PermissionError("Tinker automatizado en contenedor pendiente de verificación del entorno efectivo")
            argv = tinker_command(self.root) + ["--execute=" + action["code"]]
        else:
            argv = action["argv"]
        if not self.approve("Ejecutar sin sandbox en proyecto de confianza: " + repr(argv)):
            return {"status": "denied"}
        return run_bounded(argv, self.root)
