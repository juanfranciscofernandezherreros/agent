"""Download GitLab repositories without running analysis."""
import argparse
import re
import sys
import uuid
from datetime import datetime

from .config import WORKSPACES_DIR
from .engines import clone_repository
from .gitlab import gitlab_settings, list_accessible_groups, list_group_projects
from .repository_provider import RepositoryProvider


def select_projects(projects):
    print(f"\nRepositorios disponibles: {len(projects)}")
    for index, project in enumerate(projects, 1):
        print(f"  {index}. {project['name']} [ID: {project.get('github_repository_id', project.get('gitlab_project_id', '-'))}]")
    print("  A. Todos")
    print("  0. Cancelar")
    while True:
        choice = input("Selecciona repositorios (ej. 1,3,5 o A): ").strip()
        if choice == "0":
            return []
        if choice.casefold() in ("a", "todos"):
            return projects
        parts = re.split(r"[,;\s]+", choice)
        if choice and all(p.isascii() and p.isdigit() and 1 <= int(p) <= len(projects) for p in parts):
            return [projects[i - 1] for i in dict.fromkeys(map(int, parts))]
        print("Seleccion no valida. Introduce numeros, A para todos o 0 para cancelar.")


def download_group(group_id, search=False, text="", provider="gitlab"):
    if provider == "github":
        adapter = RepositoryProvider(provider)
        _, token, host = adapter.settings()
        projects = select_projects(adapter.repositories(group_id))
    else:
        _, token, host = gitlab_settings()
        projects = select_projects(list_group_projects(group_id))
    if not projects:
        print("Operacion cancelada. No se ha descargado nada.")
        return 0
    print(f"Repositorios seleccionados: {len(projects)}")
    folder = WORKSPACES_DIR / ("downloads-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True, exist_ok=False)
    failed = 0
    downloaded = []
    for index, project in enumerate(projects, 1):
        name = project["name"]
        safe = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-")[:100] or "repo"
        print(f"[{index}/{len(projects)}] {name}", flush=True)
        try:
            source = clone_repository(f"{folder.name}/{index}-{safe}", project["git_url"], auth_token=token, auth_host=host)
            downloaded.append((name, source))
        except Exception as exc:
            failed += 1
            print(f"  ERROR: {str(exc).replace(token, '[REDACTED]')}", flush=True)
    print(f"Descargados: {len(projects)-failed}/{len(projects)}. Errores: {failed}")
    print(f"Carpeta: {folder}")
    if search and downloaded:
        args_text_once = bool(text)
        from .search_cli import search_repositories
        while True:
            if not text:
                text = input("Texto a buscar (Enter para salir): ").strip()
            if not text:
                break
            if search_repositories(downloaded, text, folder):
                failed += 1
            if args_text_once:
                break
            text = ""
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("gitlab", "github"), default="gitlab")
    parser.add_argument("--group", default="")
    parser.add_argument("--default-group", default="")
    parser.add_argument("--search", action="store_true")
    parser.add_argument("--text", default="")
    args = parser.parse_args()
    group = args.group
    try:
        if not group:
            groups = RepositoryProvider("github").owners() if args.provider == "github" else list_accessible_groups()
            if not groups:
                raise RuntimeError("No hay grupos accesibles.")
            for i, item in enumerate(groups, 1):
                print(f"{i}. {item['full_path']} [ID: {item['id']}]")
            choice = input("Numero del grupo que quieres descargar (Enter para usar .env): ").strip()
            if not choice and args.default_group:
                group = args.default_group
            elif choice.isdigit() and 1 <= int(choice) <= len(groups):
                group = str(groups[int(choice)-1]["id"])
            else:
                raise ValueError("Seleccion de grupo no valida.")
        if args.provider == "github" and group == "~url":
            from .github import manual_scope
            value = input("URL HTTPS de GitHub u owner/repo (Enter para cancelar): ").strip()
            if not value:
                return 0
            group = manual_scope(value)
        return download_group(group, search=args.search or bool(args.text), text=args.text, provider=args.provider)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
