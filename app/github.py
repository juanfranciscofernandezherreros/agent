"""Read-only GitHub repository discovery, including private repositories visible to a PAT."""
import os
import re
from urllib.parse import urlparse

import httpx

MAX_PAGES = 100
ALL = "~all"
SHARED = "~shared"
PERSONAL = "~personal"
MANUAL = "~url"


def github_settings():
    base = os.getenv("GITHUB_BASE_URL", "https://github.com").rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise ValueError("GITHUB_BASE_URL debe ser una URL HTTPS sin ruta ni credenciales.")
    default_api = "https://api.github.com" if parsed.netloc.lower() == "github.com" else base + "/api/v3"
    api = os.getenv("GITHUB_API_URL", "").strip().rstrip("/") or default_api
    # Do not send the PAT to an unrelated API host.
    if api != default_api:
        raise ValueError("GITHUB_API_URL debe corresponder al servidor GitHub configurado.")
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Falta GITHUB_TOKEN. Configura el token en .env.")
    return api, token, parsed.netloc.lower()


def github_client():
    _, token, _ = github_settings()
    return httpx.Client(timeout=30, follow_redirects=False, headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})


def get(client, path, params=None):
    api, _, _ = github_settings()
    response = client.get(api + path, params=params)
    if response.status_code in (401, 403, 404, 429):
        raise RuntimeError(f"GitHub: acceso no disponible ({response.status_code}); revisa token, permisos o límite de API.")
    response.raise_for_status()
    return response.json()


def paged(client, path, params=None, max_pages=MAX_PAGES):
    items = []
    for page in range(1, max_pages + 1):
        batch = get(client, path, {**(params or {}), "per_page": 100, "page": page})
        if not isinstance(batch, list):
            raise RuntimeError("Respuesta inesperada de GitHub.")
        items.extend(batch)
        if len(batch) < 100:
            return items, False
    return items, True


def normalize(raw, host):
    name, url, pid = raw.get("full_name"), raw.get("clone_url"), raw.get("id")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name) or not isinstance(pid, int) or pid <= 0 or not isinstance(url, str):
        return None
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.netloc.lower() != host or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path.casefold() != ("/" + name + ".git").casefold()
            or raw.get("archived") or raw.get("disabled")):
        return None
    return {"name": name, "git_url": url, "github_repository_id": pid,
            "default_branch": raw.get("default_branch"), "private": bool(raw.get("private"))}


def _catalog(client, affiliation="owner,collaborator,organization_member"):
    _, _, host = github_settings()
    raw, truncated = paged(client, "/user/repos", {"affiliation": affiliation, "sort": "full_name"})
    if truncated:
        raise RuntimeError("GitHub: catálogo supera el límite de 10.000 repositorios.")
    items = {}
    for entry in raw:
        item = normalize(entry, host)
        if item:
            items[item["github_repository_id"]] = item
    return sorted(items.values(), key=lambda p: p["name"].casefold())


def list_accessible_owners():
    with github_client() as client:
        user = get(client, "/user")["login"]
        repos = _catalog(client)
    owners = {p["name"].split("/", 1)[0].casefold(): p["name"].split("/", 1)[0] for p in repos}
    owners[user.casefold()] = user
    configured = os.getenv("GITHUB_OWNER", "").strip()
    if configured and not configured.startswith("~"):
        owners[configured.casefold()] = configured
    rows = [{"id": ALL, "name": "Todos los accesibles", "full_path": "Todos los accesibles"},
            {"id": PERSONAL, "name": "Mis repositorios", "full_path": "Mis repositorios"},
            {"id": SHARED, "name": "Compartidos conmigo", "full_path": "Compartidos conmigo"},
            {"id": MANUAL, "name": "Introducir repositorio", "full_path": "Introducir repositorio (owner/repo)"}]
    return rows + [{"id": v, "name": v, "full_path": v} for v in sorted(owners.values(), key=str.casefold)]


def list_owner_repositories(owner, allow_empty=False):
    owner = str(owner).strip()
    if owner.startswith("~repo:"):
        parts = owner.split(":")
        if len(parts) != 3 or not re.fullmatch(r"[A-Za-z0-9-]{1,100}", parts[1]) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", parts[2]) or parts[2] in {".", ".."}:
            raise ValueError("Repositorio inválido; usa owner/repo.")
        _, _, host = github_settings()
        with github_client() as client:
            item = normalize(get(client, "/repos/" + parts[1] + "/" + parts[2]), host)
        if not item:
            raise ValueError("Repositorio no accesible o archivado.")
        return [item]
    if owner not in {ALL, PERSONAL, SHARED} and not re.fullmatch(r"[A-Za-z0-9-]{1,100}", owner):
        raise ValueError("Owner GitHub inválido: usa el login de usuario u organización.")
    with github_client() as client:
        affiliation = {PERSONAL: "owner", SHARED: "collaborator"}.get(owner, "owner,collaborator,organization_member")
        projects = _catalog(client, affiliation)
    if owner not in {ALL, PERSONAL, SHARED}:
        projects = [p for p in projects if p["name"].split("/", 1)[0].casefold() == owner.casefold()]
    if not projects and not allow_empty:
        raise RuntimeError("No hay repositorios activos accesibles para ese owner y token.")
    return projects


def manual_scope(value):
    """Turn an HTTPS URL on the configured host or owner/repo into a catalog scope."""
    value = value.strip()
    if "://" in value:
        _, _, host = github_settings()
        parsed = urlparse(value)
        if parsed.scheme != "https" or parsed.netloc.lower() != host or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("URL GitHub no válida para el servidor configurado.")
        value = parsed.path.strip("/")
        if value.endswith(".git"):
            value = value[:-4]
    if not re.fullmatch(r"[A-Za-z0-9-]{1,100}/[A-Za-z0-9_.-]{1,100}", value) or value.split("/")[1] in {".", ".."}:
        raise ValueError("Introduce owner/repo o la URL HTTPS del repositorio.")
    return "~repo:" + value.replace("/", ":")


def get_selected_repositories(ids):
    _, _, host = github_settings()
    result = []
    with github_client() as client:
        for pid in ids:
            if not isinstance(pid, int) or pid <= 0:
                raise ValueError("ID de repositorio inválido.")
            item = normalize(get(client, "/repositories/" + str(pid)), host)
            if not item or item["github_repository_id"] != pid:
                raise ValueError("Repositorio no accesible.")
            result.append(item)
    return result
