"""Read-only remote repository explorer for GitHub; output matches Studio contracts."""
import base64
import re
from datetime import date
from pathlib import PurePosixPath
from urllib.parse import quote

from .github import github_client, github_settings, get, get_selected_repositories
from .studio_tools import _safe_path, _ref, TEXT_SUFFIXES
from .codegen import _redact


def _commit(item):
    c = item.get("commit") or {}
    sha = item.get("sha") or ""
    message = str(c.get("message") or "")
    return {"id": sha, "short_id": sha[:8], "author_name": (c.get("author") or {}).get("name"),
        "committed_date": (c.get("committer") or {}).get("date"),
        "parent_ids": [p.get("sha") for p in item.get("parents", [])],
        "title": _redact(message.split("\n", 1)[0]), "message": _redact(message[:8000]), "stats": item.get("stats")}


def _diff(item):
    old = item.get("previous_filename") or item.get("filename")
    new = item.get("filename")
    allowed = True
    try:
        _safe_path(old)
        _safe_path(new)
    except (ValueError, TypeError):
        allowed = False
    patch = item.get("patch")
    return {"old_path": old if allowed else "[ruta excluida]", "new_path": new if allowed else "[ruta excluida]",
        "new_file": item.get("status") == "added", "deleted_file": item.get("status") == "removed",
        "renamed_file": item.get("status") == "renamed",
        "diff": _redact(str(patch or "")[:20000]) if allowed else "[contenido excluido]",
        "truncated": not allowed or patch is None or len(str(patch)) > 20000}


def github_tool(pid, operation, path="", ref="", other_ref="", page=1, since="", until="", all_refs=False):
    project = get_selected_repositories([pid])[0]
    owner, repo = project["name"].split("/", 1)
    prefix = "/repos/" + quote(project["name"], safe="/")
    with github_client() as client:
        def request(endpoint, params=None):
            return get(client, prefix + endpoint, params)
        def file_data():
            _safe_path(path)
            if PurePosixPath(path).suffix.lower() not in TEXT_SUFFIXES:
                raise ValueError("Tipo de archivo no admitido")
            data = request("/contents/" + quote(path, safe="/"), {"ref": _ref(ref or project["default_branch"] or "HEAD")})
            if data.get("type") != "file" or data.get("encoding") != "base64" or data.get("size", 0) > 256000:
                raise ValueError("Archivo no admitido o demasiado grande")
            raw = base64.b64decode(data["content"])
            if len(raw) > 256000 or b"\0" in raw:
                raise ValueError("Archivo binario o demasiado grande")
            return raw.decode("utf-8").splitlines()
        if operation == "refs":
            branches = request("/branches", {"per_page": 100})
            tags = request("/tags", {"per_page": 100})
            return {"name": project["name"], "default_branch": project["default_branch"],
                "branches": [x["name"] for x in branches], "tags": [x["name"] for x in tags],
                "partial": len(branches) >= 100 or len(tags) >= 100}
        if operation == "tree":
            _safe_path(path, True)
            params = {"ref": _ref(ref)} if ref else {}
            data = request("/contents/" + quote(path, safe="/"), params)
            if not isinstance(data, list):
                raise ValueError("La ruta no es una carpeta")
            entries = []
            for item in data:
                try:
                    _safe_path(item["path"])
                except ValueError:
                    continue
                if item.get("type") == "dir" or (item.get("type") == "file" and PurePosixPath(item["path"]).suffix.lower() in TEXT_SUFFIXES):
                    entries.append({"name": item["name"], "path": item["path"], "type": "tree" if item["type"] == "dir" else "blob"})
            start = (page - 1) * 100
            return {"entries": entries[start:start+100], "path": path, "next_page": page+1 if start+100 < len(entries) else None,
                    "partial": len(data) >= 1000}
        if operation == "file":
            lines = file_data()
            start = (page - 1) * 200
            return {"path": path, "ref": ref or project["default_branch"], "total_lines": len(lines),
                "lines": [{"line": i, "text": _redact(line[:2000])} for i,line in enumerate(lines[start:start+200], start+1)],
                "next_page": page+1 if start+200 < len(lines) else None}
        if operation == "history":
            params = {"per_page": 50, "page": page}
            if path: params["path"] = _safe_path(path)
            if since: params["since"] = date.fromisoformat(since).isoformat() + "T00:00:00Z"
            if until: params["until"] = date.fromisoformat(until).isoformat() + "T23:59:59Z"
            if since and until and since > until: raise ValueError("Fechas invertidas")
            if all_refs:
                # A bounded union, stable ordering by date and SHA. Never present it as exhaustive.
                branches = request("/branches", {"per_page":100})
                commits = {}
                refs = [b["commit"]["sha"] for b in branches[:20]]
                if project["default_branch"]:
                    refs.insert(0, project["default_branch"])
                for sha in dict.fromkeys(refs):
                    for row in request("/commits", {**params, "sha": sha, "page": 1, "per_page": 100}):
                        item = _commit(row)
                        commits[item["id"]] = item
                values = sorted(commits.values(), key=lambda x: (x["committed_date"] or "", x["id"]), reverse=True)
                start = (page - 1) * 50
                return {"name":project["name"], "commits":values[start:start+50], "page":page,
                    "next_page":page+1 if start+50<len(values) else None,"all_refs":True,"partial":True,
                    "limitations":["Hasta 20 ramas más la principal y 100 commits por rama; unión parcial."]}
            if ref: params["sha"] = _ref(ref)
            batch = request("/commits", params)
            return {"name":project["name"], "commits":[_commit(x) for x in batch], "page":page,
                "next_page":page+1 if len(batch)==50 else None,"all_refs":False}
        if operation == "commit_diff":
            if not re.fullmatch(r"[a-fA-F0-9]{7,64}", ref): raise ValueError("Hash inválido")
            data = request("/commits/" + ref, {"per_page":50, "page":page})
            batch = data.get("files", [])
            return {"commit":ref, "diffs":[_diff(x) for x in batch],"next_page":page+1 if len(batch)==50 else None,
                "limitations":["GitHub puede limitar los diffs; rutas sensibles excluidas."]}
        if operation == "compare":
            data = request("/compare/" + quote(_ref(ref), safe="") + "..." + quote(_ref(other_ref), safe=""), {"per_page":100,"page":1})
            diffs = [_diff(x) for x in data.get("files", [])[:200]]
            return {"name":project["name"],"from":ref,"to":other_ref,
                "commits":[_commit(x) for x in data.get("commits", [])],"diffs":diffs,
                "partial":data.get("total_commits",0)>100 or len(data.get("files",[]))>=200 or any(d["truncated"] for d in diffs),
                "limitations":["Comparación textual de GitHub (merge base); no demuestra regresiones."]}
        if operation == "blame":
            lines = file_data()
            api, _, _ = github_settings()
            endpoint = api + "/graphql" if api == "https://api.github.com" else api.removesuffix("/api/v3") + "/api/graphql"
            response = client.post(endpoint, json={"query": """
                query($owner:String!,$repo:String!,$ref:String!,$path:String!) {
                  repository(owner:$owner,name:$repo) { object(expression:$ref) {
                    ... on Commit { blame(path:$path) { ranges { startingLine endingLine commit { oid committedDate author { name } } } } }
                  } }
                }""", "variables":{"owner":owner,"repo":repo,"ref":_ref(ref or project["default_branch"] or "HEAD"),"path":path}})
            response.raise_for_status()
            data = response.json()
            if data.get("errors"):
                raise RuntimeError("GitHub no devolvió blame; revisa permisos.")
            ranges = data["data"]["repository"]["object"]["blame"]["ranges"]
            start = (page - 1) * 200 + 1
            result = []
            for r in ranges:
                c = r["commit"]
                for i in range(max(start,r["startingLine"]), min(start+199,r["endingLine"],len(lines))+1):
                    result.append({"line":i,"text":_redact(lines[i-1][:2000]),"commit":c["oid"],
                        "author":(c.get("author") or {}).get("name"),"date":c["committedDate"]})
            return {"path":path,"lines":result,"next_page":page+1 if start+199<len(lines) else None}
    raise ValueError("Operación desconocida")
