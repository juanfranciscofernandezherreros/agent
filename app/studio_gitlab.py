"""GitLab browsing and static analysis of explicitly selected projects."""
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from .gitlab import gitlab_settings, list_accessible_groups, list_group_projects, search_group_projects, get_selected_group_projects
from .engines import validate_git_url, _git_env
from .repository_provider import RepositoryProvider
from .studio_sdd import run_analysis
from .llm import agents_enabled
from .config import MAX_CLONE_SECONDS

def groups(provider="gitlab"):
    if provider == "github":
        return RepositoryProvider(provider).owners()
    return sorted(list_accessible_groups(), key=lambda g: g["full_path"].casefold())

def projects(group_id, provider="gitlab"):
    if provider == "github":
        return [{"id": p["github_repository_id"], "name": p["name"]}
                for p in RepositoryProvider(provider).repositories(group_id, allow_empty=True)]
    return [{"id":p["gitlab_project_id"],"name":p["name"]}
            for p in list_group_projects(str(group_id),allow_empty=True)
            if isinstance(p.get("gitlab_project_id"),int)]

def analyze_selected(group_id, project_ids, use_llm=False, consent=False, bug_hunter=False, progress=None, specialty=None, task="", provider="gitlab"):
    if use_llm and (not consent or not agents_enabled()):
        raise ValueError("LLM requiere configuración y consentimiento")
    if not project_ids or len(project_ids)>20 or len(set(project_ids))!=len(project_ids):
        raise ValueError("Selecciona entre 1 y 20 repositorios distintos")
    if provider == "github":
        adapter = RepositoryProvider(provider)
        _, token, host = adapter.settings()
        items = adapter.selected(project_ids) if group_id is None else adapter.repositories(group_id, allow_empty=True)
        available = {p[adapter.id_key]: p for p in items}
    else:
        _, token, host = gitlab_settings()
        available = {p["gitlab_project_id"]:p for p in (get_selected_group_projects(project_ids) if group_id is None else list_group_projects(str(group_id),allow_empty=True))}
    if any(pid not in available for pid in project_ids):
        raise ValueError("Repositorio no accesible en el grupo seleccionado")
    reports = []
    def emit(pid, state, **extra):
        if progress is not None:
            progress({"id":pid,"name":available[pid]["name"],"status":state,**extra})
    for pid in project_ids:
        emit(pid,"PENDING")
    for pid in project_ids:
        project = available[pid]
        emit(pid,"CLONING")
        try:
            url = project["git_url"]
            validate_git_url(url)
            if urlparse(url).netloc.lower()!=host:
                raise ValueError("Host no permitido")
            with tempfile.TemporaryDirectory(prefix="studio-"+provider+"-") as directory:
                dest = Path(directory)/"source"
                env = _git_env(url,token,host)
                for key in list(env):
                    if key.startswith("GIT_") and key not in {"GIT_CONFIG_COUNT","GIT_CONFIG_KEY_0","GIT_CONFIG_VALUE_0","GIT_CONFIG_KEY_1","GIT_CONFIG_VALUE_1","GIT_TERMINAL_PROMPT"}:
                        env.pop(key)
                env["GIT_CONFIG_NOSYSTEM"]="1"
                env["GIT_CONFIG_GLOBAL"]=os.devnull
                subprocess.run(["git","-c","core.hooksPath="+os.devnull,"-c","http.followRedirects=false",
                                "-c","protocol.file.allow=never","-c","core.symlinks=false",
                                "clone","--depth","1","--no-recurse-submodules","--",url,str(dest)],
                               env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,check=True,timeout=MAX_CLONE_SECONDS)
                emit(pid,"RUNNING")
                def on_steps(steps):
                    emit(pid,"RUNNING",steps=steps)
                if specialty:
                    from .studio_tools import analyze_special
                    result = analyze_special(dest,specialty,task,progress=on_steps)
                elif bug_hunter:
                    from .studio_bug_hunter import hunt
                    result = hunt(dest,project["name"],progress=on_steps)
                else:
                    result = run_analysis(dest,use_llm,consent,progress=on_steps)
                result["repository"] = project["name"]
                reports.append({"id":pid,"name":project["name"],"status":result["status"],"report":result})
                emit(pid,result["status"],steps=result.get("steps",[]))
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            reports.append({"id":pid,"name":project["name"],"status":"FAILED","error":"No se pudo clonar o analizar el repositorio."})
            emit(pid,"FAILED",error="No se pudo clonar o analizar el repositorio.")
    return {"group_id":group_id,"repositories":reports,
            "status":"COMPLETED" if all(r["status"]=="COMPLETED" for r in reports) else "FAILED" if all(r["status"]=="FAILED" for r in reports) else "PARTIAL",
            "runtime_validation":"NOT_PERFORMED",
            "limitations":["Análisis individual por repositorio; no realiza correlación global entre servicios.",
                           "Clones temporales de la rama por defecto; no modifica repositorios remotos."]}


def download_selected(group_id, project_ids, query=None, destination=None, provider="gitlab"):
    """Persist explicit clones; optional literal search of safe text files."""
    import uuid
    from .config import WORKSPACES_DIR
    from .agent_core import AgentCore
    if not project_ids or len(project_ids)>100 or len(set(project_ids))!=len(project_ids):
        raise ValueError("Selecciona entre 1 y 100 repositorios distintos")
    if query is not None and (not query.strip() or len(query)>500):
        raise ValueError("Consulta inválida")
    if provider == "github":
        adapter = RepositoryProvider(provider)
        _, token, host = adapter.settings()
        items = adapter.selected(project_ids) if group_id is None else adapter.repositories(group_id, allow_empty=True)
        available = {p[adapter.id_key]: p for p in items}
    else:
        _, token, host = gitlab_settings()
        available = {p["gitlab_project_id"]:p for p in (get_selected_group_projects(project_ids) if group_id is None else list_group_projects(str(group_id),allow_empty=True))}
    if any(pid not in available for pid in project_ids):
        raise ValueError("Repositorio no accesible")
    base = Path(destination).resolve(strict=True) if destination is not None else WORKSPACES_DIR
    if not base.is_dir():
        raise ValueError("La carpeta de destino no existe")
    folder = base / ("studio-download-"+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    results = []
    for pid in project_ids:
        project = available[pid]
        try:
            url = project["git_url"]
            validate_git_url(url)
            if urlparse(url).netloc.lower()!=host:
                raise ValueError("Host no permitido")
            import re
            name = re.sub(r"[^A-Za-z0-9_-]+", "-", project["name"].split("/")[-1]).strip("-_")[:80] or "repo"
            dest = folder / (str(pid)+"-"+name)
            env = _git_env(url,token,host)
            for key in list(env):
                if key.startswith("GIT_") and key not in {"GIT_CONFIG_COUNT","GIT_CONFIG_KEY_0","GIT_CONFIG_VALUE_0","GIT_CONFIG_KEY_1","GIT_CONFIG_VALUE_1","GIT_TERMINAL_PROMPT"}:
                    env.pop(key)
            env["GIT_CONFIG_NOSYSTEM"]="1"
            env["GIT_CONFIG_GLOBAL"]=os.devnull
            subprocess.run(["git","-c","core.hooksPath="+os.devnull,"-c","http.followRedirects=false",
                            "-c","protocol.file.allow=never","-c","core.symlinks=false",
                            "clone","--depth","1","--no-recurse-submodules","--",url,str(dest)],
                           env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,check=True,timeout=MAX_CLONE_SECONDS)
            item = {"id":pid,"name":project["name"],"status":"DOWNLOADED","path":str(dest)}
            if query is not None:
                item["search"] = AgentCore(dest).execute({"action":"search","query":query})
            results.append(item)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            results.append({"id":pid,"name":project["name"],"status":"FAILED"})
    return {"repositories":results,"folder":str(folder),"status":"COMPLETED" if all(x["status"]=="DOWNLOADED" for x in results) else "PARTIAL"}


def search_projects(query, provider="gitlab"):
    if provider == "github":
        q = query.strip().casefold()
        if not 2 <= len(q) <= 500:
            raise ValueError("Introduce entre 2 y 500 caracteres.")
        projects = RepositoryProvider(provider).repositories("~all", allow_empty=True)
        matches = [{"id": p["github_repository_id"], "name": p["name"]} for p in projects if q in p["name"].casefold()]
        return {"projects": matches[:500], "truncated": len(matches) > 500}
    items,truncated = search_group_projects(query)
    return {"projects":[{"id":p["gitlab_project_id"],"name":p["name"]} for p in items],"truncated":truncated}
