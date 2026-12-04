"""Bounded indexed GitHub code search restricted to the authenticated catalog."""
from urllib.parse import quote
import httpx
from .github import github_client, github_settings, list_owner_repositories
from .codegen import _redact
from .studio_tools import _safe_path

MAX_PROJECTS = 100
MAX_RESULTS = 500


def search_content(query):
    query = query.strip()
    if not 1 <= len(query) <= 500 or any(ord(c) < 32 for c in query):
        raise ValueError("Introduce entre 1 y 500 caracteres.")
    # Quote literal terms; never let a user-supplied repo qualifier broaden scope.
    term = query.replace('"', ' ').replace('\\', ' ').strip()
    if not term:
        raise ValueError("Consulta sin términos buscables.")
    catalog = list_owner_repositories("~all", allow_empty=True)
    matches, seen, failed, checked = [], set(), 0, 0
    api, _, host = github_settings()
    with github_client() as client:
        for repo in catalog[:MAX_PROJECTS]:
            if len(matches) >= MAX_RESULTS:
                break
            checked += 1
            try:
                for page in range(1, 6):
                    response = client.get(api + "/search/code",
                        headers={"Accept": "application/vnd.github.text-match+json"},
                        params={"q": '"' + term + '" repo:' + repo["name"], "per_page": 100, "page": page})
                    if response.status_code in (403, 429):
                        failed += 1
                        return _result(matches, checked, failed)
                    response.raise_for_status()
                    data = response.json()
                    batch = data.get("items", [])
                    for row in batch:
                        if (row.get("repository") or {}).get("id") != repo["github_repository_id"]:
                            continue
                        path = row.get("path")
                        try:
                            _safe_path(path)
                        except (ValueError, TypeError):
                            continue
                        key = (repo["github_repository_id"], path)
                        if key in seen or len(matches) >= MAX_RESULTS:
                            continue
                        seen.add(key)
                        ref = repo.get("default_branch") or "HEAD"
                        snippet = "\n".join(str(m.get("fragment") or "") for m in row.get("text_matches", []) if m.get("property") == "content")
                        matches.append({"id": key[0], "name": repo["name"], "file": path, "ref": ref, "start_line": None,
                            "snippet": _redact(snippet[:4000]), "url": "https://" + host + "/" + repo["name"] + "/blob/" + quote(ref, safe="") + "/" + quote(path, safe="/")})
                    if len(batch) < 100 or len(matches) >= MAX_RESULTS:
                        break
            except (httpx.HTTPError, ValueError, RuntimeError):
                failed += 1
    return _result(matches, checked, failed)


def _result(matches, checked, failed):
    return {"matches": matches, "method": "project_fallback", "partial": True,
        "projects_checked": checked, "projects_failed": failed,
        "limitations": ["GitHub usa un índice de código de la rama por defecto; no equivale a una búsqueda literal exhaustiva.",
                        "Máximo 100 repositorios, 5 páginas por repositorio y 500 coincidencias; el rate limit puede interrumpir la búsqueda."]}


def impact_search(ids, query):
    from .github import get_selected_repositories
    chosen = get_selected_repositories(ids)
    data = search_content(query)
    return {"status": "PARTIAL", "query": query, "selected": [p["name"] for p in chosen],
        "references_in_selection": [x for x in data["matches"] if x["id"] in ids],
        "references_elsewhere": [x for x in data["matches"] if x["id"] not in ids],
        "coverage": {k:v for k,v in data.items() if k != "matches"},
        "limitations": ["Referencias textuales potenciales; no prueban dependencias en ejecución."]}
