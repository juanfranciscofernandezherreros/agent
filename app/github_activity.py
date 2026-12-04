"""GitHub activity with bounded requests and explicit coverage limitations."""
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx

from .github import github_client, get, paged
from .activity_analysis import activity_days, _parse, _ranking, TOP

MAX_BRANCHES = 100
MAX_COMMITS = 5000
MAX_REQUESTS = 150


def analyze_github_activity(repository_id, days=None, client=None, now=None):
    days = days or activity_days()
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    base = "/repositories/" + str(int(repository_id))
    own = client is None
    client = client or github_client()
    errors = []
    result = {"source": "github_api", "window_days": days, "since": since.date().isoformat(),
              "until": now.date().isoformat(), "branches": {"total": 0, "recent": 0, "recent_branches": [], "truncated": False},
              "commits": {"total": 0, "authors": 0, "by_author": [], "last_commit_at": None, "truncated": False},
              "pushes": {"total": 0, "users": 0, "by_user": [], "top_user": None, "truncated": True, "available": False}}
    try:
        # Resolve the canonical repo path once. Subsequent requests stay on configured API.
        meta = get(client, base)
        from urllib.parse import quote
        base = "/repos/" + quote(meta["full_name"], safe="/")
        refs = []
        branches_partial = False
        try:
            branches, branches_partial = paged(client, base + "/branches", max_pages=1)
            recent = []
            for branch in branches[:MAX_BRANCHES]:
                sha = branch.get("commit", {}).get("sha")
                if not sha:
                    branches_partial = True
                    continue
                refs.append(sha)
                try:
                    commit = get(client, base + "/commits/" + quote(sha, safe="")).get("commit", {})
                    when = _parse((commit.get("committer") or {}).get("date"))
                    if when and since <= when <= now:
                        recent.append({"name": branch["name"], "last_commit_at": when.isoformat(),
                            "last_author": (commit.get("author") or {}).get("name"),
                            "default": branch["name"] == meta.get("default_branch"), "merged": None})
                except (RuntimeError, httpx.HTTPError):
                    branches_partial = True
            recent.sort(key=lambda x: x["last_commit_at"], reverse=True)
            result["branches"] = {"total": len(branches), "recent": len(recent), "recent_branches": recent[:TOP], "truncated": branches_partial}
        except (RuntimeError, httpx.HTTPError) as exc:
            branches_partial = True
            errors.append("Ramas: " + str(exc))
        # Deduplicate commit SHAs across all observed branch tips, bounded by a global budget.
        commits, partial, requests = {}, branches_partial, 0
        try:
            for ref in dict.fromkeys([meta.get("default_branch")] + refs):
                if not ref:
                    continue
                for page in range(1, 51):
                    if requests >= MAX_REQUESTS or len(commits) >= MAX_COMMITS:
                        partial = True
                        break
                    requests += 1
                    try:
                        batch = get(client, base + "/commits", {"sha": ref, "since": since.isoformat(), "until": now.isoformat(), "per_page": 100, "page": page})
                    except (RuntimeError, httpx.HTTPError) as exc:
                        partial = True
                        errors.append("Commits: " + str(exc))
                        break
                    for row in batch:
                        if row.get("sha"):
                            commits[row["sha"]] = row.get("commit") or {}
                    if len(batch) < 100:
                        break
                    if page == 50:
                        partial = True
                if requests >= MAX_REQUESTS or len(commits) >= MAX_COMMITS:
                    partial = True
                    break
            values = list(commits.values())[:MAX_COMMITS]
            authors = Counter((c.get("author") or {}).get("name") or "desconocido" for c in values)
            dates = [d for d in (_parse((c.get("committer") or {}).get("date")) for c in values) if d]
            result["commits"] = {"total": len(values), "authors": len(authors), "by_author": _ranking(authors),
                "last_commit_at": max(dates).isoformat() if dates else None, "truncated": partial}
        except (RuntimeError, httpx.HTTPError) as exc:
            errors.append("Commits: " + str(exc))
        try:
            events, truncated = paged(client, base + "/events", max_pages=3)
            users, names, counts, unknown = Counter(), {}, Counter(), set()
            seen = set()
            for event in events:
                when = _parse(event.get("created_at"))
                if event.get("type") != "PushEvent" or not when or not since <= when <= now:
                    continue
                eid = event.get("id")
                if eid and eid in seen:
                    continue
                if eid:
                    seen.add(eid)
                actor = (event.get("actor") or {}).get("login") or "desconocido"
                users[actor] += 1
                size = (event.get("payload") or {}).get("size")
                if isinstance(size, int):
                    counts[actor] += size
                else:
                    unknown.add(actor)
            for actor in users:
                names[actor] = {"display_name": actor, "commits_pushed": None if actor in unknown else counts[actor]}
            ranking = _ranking(users, names, key="user")
            result["pushes"] = {"total": sum(users.values()), "users": len(users), "by_user": ranking,
                "top_user": ranking[0] if ranking else None, "truncated": True, "available": True}
        except (RuntimeError, httpx.HTTPError) as exc:
            errors.append("Pushes: " + str(exc))
    finally:
        if own:
            client.close()
    if len(errors) >= 3 and not result["branches"]["total"] and not result["commits"]["total"] and not result["pushes"]["available"]:
        raise RuntimeError("GitHub no devolvió actividad: " + " | ".join(errors))
    if any(e.startswith("Ramas:") for e in errors):
        result["branches"]["truncated"] = True
    if any(e.startswith("Commits:") for e in errors):
        result["commits"]["truncated"] = True
    result["errors"] = errors
    result["limitations"] = [
        f"Ventana solicitada: {days} días. GitHub solo devuelve eventos visibles y recientes; los pushes son siempre una cobertura parcial, no un total histórico.",
        "Ramas: hasta 100; commits: hasta 5.000 SHA únicos y 150 páginas. No se incluyen ramas borradas; el estado fusionado no se calcula.",
        "Los eventos de GitHub pueden omitir el número de commits de cada push; se muestra como desconocido.",
        "Los permisos y límites de API pueden reducir los datos disponibles.",
    ]
    return result
