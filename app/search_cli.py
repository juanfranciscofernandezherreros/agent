"""Literal, case-insensitive search of tracked text files, without executing code."""
import html
import subprocess
import uuid
from pathlib import Path


def search_repositories(repositories, text, folder):
    if not text.strip():
        raise ValueError("El texto de búsqueda no puede estar vacío.")
    report = Path(folder) / ("search-" + uuid.uuid4().hex[:8] + ".html")
    errors = 0
    total = 0
    esc = html.escape
    with report.open("w", encoding="utf-8") as out:
        out.write('<!doctype html><html lang="es"><meta charset="utf-8"><title>Buscador global</title>'
                  '<style>body{font:16px system-ui;margin:2rem}table{width:100%;border-collapse:collapse}'
                  'td,th{padding:.5rem;border:1px solid #aaa;text-align:left}td{overflow-wrap:anywhere}'
                  'pre{white-space:pre-wrap;margin:0}</style><h1>Buscador global</h1>'
                  f'<p>Texto: <strong>{esc(text)}</strong></p><table><thead><tr>'
                  '<th>Microservicio</th><th>Archivo y línea</th><th>Coincidencia</th></tr></thead><tbody>')
        for name, source in repositories:
            print(f"Buscando en {name}...", flush=True)
            try:
                result = subprocess.run(
                    ["git", "-C", str(source), "grep", "--no-color", "-I", "-n", "-z", "-i", "-F", "-e", text, "--"],
                    capture_output=True, timeout=180, check=False,
                )
                if result.returncode not in (0, 1):
                    raise RuntimeError("git grep no pudo completar la búsqueda.")
                for row in result.stdout.split(b"\n"):
                    if not row:
                        continue
                    parts = row.split(b"\0", 2)
                    if len(parts) != 3:
                        continue
                    path, line, snippet = (part.decode("utf-8", errors="replace") for part in parts)
                    total += 1
                    print(f"{name} | {path}:{line} | {snippet}")
                    out.write(f"<tr><td>{esc(name)}</td><td>{esc(path)}:{esc(line)}</td>"
                              f"<td><pre>{esc(snippet)}</pre></td></tr>")
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                errors += 1
                print(f"ERROR: {name}: {exc}")
                out.write(f'<tr><td>{esc(name)}</td><td colspan="2">Error de búsqueda</td></tr>')
        out.write(f"</tbody></table><p>Líneas coincidentes: {total}. Repositorios con error: {errors}.</p></html>")
    print(f"Coincidencias: {total}. Informe: {report}")
    return errors
