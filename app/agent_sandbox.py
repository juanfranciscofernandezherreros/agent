"""Opt-in Docker isolation for tests; requires a trusted preinstalled image."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from .agent_core import iter_files, MAX_FILE
from .codegen import _redact

MAX_COPY_BYTES = 64 * 1024 * 1024

def sandbox_command(image, container, argv, directory):
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("Se requiere ID inmutable de imagen Docker local")
    if not isinstance(argv, list) or not argv or len(argv) > 64 or any(type(a) is not str or len(a)>4096 or "\x00" in a for a in argv):
        raise ValueError("Comando inválido")
    directory = Path(directory).resolve()
    if "," in str(directory):
        raise ValueError("Ruta no compatible con Docker mount")
    return ["docker", "run", "--rm", "--name", container, "--pull=never",
            "--network=none", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--pids-limit=128",
            "--memory=512m", "--cpus=1", "--user=65534:65534",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
            "--mount", f"type=bind,source={directory},target=/workspace,readonly",
            "--workdir=/workspace", "--env=HOME=/tmp", "--env=PYTHONDONTWRITEBYTECODE=1",
            "--entrypoint", argv[0], image, *argv[1:]]

def run_sandbox(root, image, argv, approve):
    import uuid
    if not shutil.which("docker"):
        raise RuntimeError("Docker no disponible")
    container = "agent-test-" + uuid.uuid4().hex
    if not approve("Ejecutar en Docker sin red, sobre copia parcial: " + repr(argv) + " imagen " + image):
        return {"status": "denied"}
    with tempfile.TemporaryDirectory(prefix="agent-sandbox-") as directory:
        target = Path(directory)
        total = 0
        count = 0
        target.chmod(0o755)
        for file in iter_files(root):
            size = file.stat().st_size
            if size > MAX_FILE:
                continue
            total += size
            if total > MAX_COPY_BYTES:
                raise ValueError("Workspace demasiado grande")
            dest = target / file.relative_to(root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
            dest.chmod(0o644)
            count += 1
        command = sandbox_command(image, container, argv, target)
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
            return {"exit": result.returncode, "output": _redact(result.stdout[-16000:].decode(errors="replace")),
                    "files_copied": count, "workspace": "partial_read_only"}
        except subprocess.TimeoutExpired:
            return {"exit": None, "timeout": True}
        finally:
            subprocess.run(["docker", "rm", "-f", container], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=15, check=False)
