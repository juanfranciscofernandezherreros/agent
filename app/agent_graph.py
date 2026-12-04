"""Static, evidence-bearing Python graph; unresolved names remain candidates."""
from __future__ import annotations
import ast
from pathlib import Path
from .agent_core import iter_files, _read, safe_path

MAX_NODES = 20000
MAX_EDGES = 40000

def build_graph(root: Path, max_files=1000):
    root = root.resolve(strict=True)
    nodes, edges, errors = [], [], []
    modules = {}
    count = 0
    truncated = False
    for path in iter_files(root):
        if path.suffix != ".py":
            continue
        if count >= max_files or len(nodes) >= MAX_NODES or len(edges) >= MAX_EDGES:
            truncated = True
            break
        count += 1
        rel = path.relative_to(root).as_posix()
        module = rel[:-3].replace("/", ".")
        if module.endswith(".__init__"):
            module = module[:-9]
        try:
            tree = ast.parse(_read(path), filename=rel)
        except (OSError, ValueError, SyntaxError, RecursionError) as exc:
            errors.append({"file": rel, "error": type(exc).__name__})
            continue
        modules.setdefault(module, []).append(rel)
        nodes.append({"id": rel, "kind": "module", "name": module, "file": rel, "line": 1})
        stack = [(tree, rel, "")]
        while stack:
            if len(nodes) >= MAX_NODES or len(edges) >= MAX_EDGES:
                truncated = True
                break
            node, owner, prefix = stack.pop()
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                qualified = prefix + node.name
                ident = f"{rel}:{node.lineno}:{qualified}"
                nodes.append({"id": ident, "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                              "name": qualified, "file": rel, "line": node.lineno})
                edges.append({"source": owner, "target": ident, "kind": "contains", "file": rel,
                              "line": node.lineno, "confidence": "observed_static"})
                owner, prefix = ident, qualified + "."
            if isinstance(node, ast.Import):
                for alias in node.names:
                    edges.append({"source": owner, "target": alias.name, "kind": "imports",
                                  "file": rel, "line": node.lineno, "confidence": "observed_static"})
            elif isinstance(node, ast.ImportFrom):
                edges.append({"source": owner, "target": "." * node.level + (node.module or ""),
                              "kind": "imports", "file": rel, "line": node.lineno,
                              "confidence": "observed_static"})
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                else:
                    name = None
                if name:
                    edges.append({"source": owner, "target": name, "kind": "calls_candidate",
                                  "file": rel, "line": node.lineno, "confidence": "heuristic_candidate"})
            stack.extend((child, owner, prefix) for child in reversed(list(ast.iter_child_nodes(node))))
    for edge in edges:
        if edge["kind"] == "imports" and len(modules.get(edge["target"], [])) == 1:
            edge["resolved_file"] = modules[edge["target"]][0]
    return {"schema_version": 1, "language": "Python", "nodes": nodes[:MAX_NODES],
            "edges": edges[:MAX_EDGES], "errors": errors, "files_scanned": count,
            "truncated": truncated or len(edges) > MAX_EDGES,
            "limitations": ["Relative imports and call targets are not resolved", "No runtime verification"]}

def impact(graph, path):
    """Direct importers and transitive importers via uniquely resolved absolute imports."""
    reverse = {}
    for edge in graph["edges"]:
        if edge["kind"] == "imports" and edge.get("resolved_file"):
            reverse.setdefault(edge["resolved_file"], []).append(edge)
    queue = [path]
    seen = {path}
    evidence = []
    while queue and len(evidence) < 500:
        current = queue.pop(0)
        for edge in reverse.get(current, []):
            evidence.append(edge)
            if edge["file"] not in seen:
                seen.add(edge["file"])
                queue.append(edge["file"])
            if len(evidence) >= 500:
                break
    return {"path": path, "potentially_affected": sorted(seen - {path}),
            "evidence": evidence, "partial": graph["truncated"] or bool(graph["errors"]) or len(evidence) >= 500,
            "limitations": graph["limitations"]}
