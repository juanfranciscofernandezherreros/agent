"""Studio review primitives: no writes or code execution."""
import difflib
from .agent_core import iter_files, safe_path, _read, MAX_FILE, TEXT_SUFFIXES
from .quality_analysis import PATTERNS, SOURCE_SUFFIXES, _analyze_sql_injection
from .codegen import _redact

def scan_findings(root):
    findings, scanned, skipped, total = [], 0, 0, 0
    partial = False
    for path in iter_files(root):
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if scanned + skipped >= 1000 or total >= 16_000_000 or len(findings) >= 500:
            partial = True
            break
        try:
            source = _read(path)
        except (OSError, ValueError):
            skipped += 1
            continue
        scanned += 1
        total += len(source.encode("utf-8"))
        rel = path.relative_to(root).as_posix()
        scope = "test" if any(p.lower() in {"test","tests","spec","specs"} for p in path.relative_to(root).parts) or path.name.startswith("test_") else "production"
        for number, line in enumerate(source.splitlines(), 1):
            for code, severity, title, pattern, description in PATTERNS:
                if pattern.search(line):
                    findings.append({"code":code,"severity":severity,"title":title,"description":description,
                                     "file":rel,"line":number,"scope":scope,"confidence":"heuristic_candidate",
                                     "excerpt":"[REDACTED]" if code=="BUG006" else _redact(line[:300])})
                    break
            if len(findings) >= 500:
                partial = True
                break
        if len(findings) < 500:
            for candidate in _analyze_sql_injection(source, rel):
                for hit in candidate["occurrences"]:
                    if len(findings) >= 500:
                        partial = True
                        break
                    findings.append({"code":candidate["code"],"severity":candidate["severity"],
                                     "title":candidate["title"],"description":candidate["description"],
                                     "file":rel,"line":hit["line"],"scope":scope,
                                     "confidence":"heuristic_candidate","excerpt":_redact(hit["excerpt"])})
    return {"findings":findings,"files_scanned":scanned,"files_skipped":skipped,
            "partial":partial or bool(skipped), "limitations":["Heurísticas estáticas, no fallos confirmados.",
            "Exploración acotada; no garantiza cobertura completa."]}

def preview_patch(root, name, proposed):
    path = safe_path(root, name)
    if path.suffix.lower() not in TEXT_SUFFIXES or len(proposed.encode("utf-8")) > MAX_FILE or "\x00" in proposed:
        raise ValueError("Contenido o tipo de archivo inválido")
    original = _read(path)
    diff = "".join(difflib.unified_diff(original.splitlines(True), proposed.splitlines(True),
                                       fromfile=name, tofile=name, n=3))
    return {"path":name,"diff":_redact(diff[:48000]),"truncated":len(diff)>48000,
            "changed":original!=proposed,"applied":False}
