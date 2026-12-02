"""Download GitLab repositories without running analysis."""
import argparse
import re
import sys
import uuid
from datetime import datetime

from .config import WORKSPACES_DIR
from .engines import clone_repository
from .gitlab import gitlab_settings, list_accessible_groups, list_group_projects


def download_group(group_id, search=False, text=""):
    _, token, host = gitlab_settings()
    projects = list_group_projects(group_id)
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
    parser.add_argument("--group", default="")
    parser.add_argument("--default-group", default="")
    parser.add_argument("--search", action="store_true")
    parser.add_argument("--text", default="")
    args = parser.parse_args()
    group = args.group
    try:
        if not group:
            groups = list_accessible_groups()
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
        return download_group(group, search=args.search or bool(args.text), text=args.text)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
