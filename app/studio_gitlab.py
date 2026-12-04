"""GitLab browsing and static analysis of explicitly selected projects."""
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from .gitlab import gitlab_settings, list_accessible_groups, list_group_projects
from .engines import validate_git_url, _git_env
from .studio_sdd import run_analysis
from .llm import agents_enabled
from .config import MAX_CLONE_SECONDS

def groups():
    return sorted(list_accessible_groups(), key=lambda g: g["full_path"].casefold())

def projects(group_id):
    return [{"id":p["gitlab_project_id"],"name":p["name"]}
            for p in list_group_projects(str(group_id),allow_empty=True)
            if isinstance(p.get("gitlab_project_id"),int)]

def analyze_selected(group_id, project_ids, use_llm=False, consent=False):
    if use_llm and (not consent or not agents_enabled()):
        raise ValueError("LLM requiere configuración y consentimiento")
    if not project_ids or len(project_ids)>20 or len(set(project_ids))!=len(project_ids):
        raise ValueError("Selecciona entre 1 y 20 repositorios distintos")
    _, token, host = gitlab_settings()
    available = {p["gitlab_project_id"]:p for p in list_group_projects(str(group_id),allow_empty=True)}
    if any(pid not in available for pid in project_ids):
        raise ValueError("Repositorio no accesible en el grupo seleccionado")
    reports = []
    for pid in project_ids:
        project = available[pid]
        try:
            url = project["git_url"]
            validate_git_url(url)
            if urlparse(url).netloc.lower()!=host:
                raise ValueError("Host no permitido")
            with tempfile.TemporaryDirectory(prefix="studio-gitlab-") as directory:
                dest = Path(directory)/"source"
                env = _git_env(url,token,host)
                for key in list(env):
                    if key.startswith("GIT_") and key not in {"GIT_CONFIG_COUNT","GIT_CONFIG_KEY_0","GIT_CONFIG_VALUE_0","GIT_TERMINAL_PROMPT"}:
                        env.pop(key)
                env["GIT_CONFIG_NOSYSTEM"]="1"
                env["GIT_CONFIG_GLOBAL"]=os.devnull
                subprocess.run(["git","-c","core.hooksPath="+os.devnull,"-c","http.followRedirects=false",
                                "-c","protocol.file.allow=never","-c","core.symlinks=false",
                                "clone","--depth","1","--no-recurse-submodules","--",url,str(dest)],
                               env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,check=True,timeout=MAX_CLONE_SECONDS)
                result = run_analysis(dest,use_llm,consent)
                result["repository"] = project["name"]
                reports.append({"id":pid,"name":project["name"],"status":result["status"],"report":result})
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            reports.append({"id":pid,"name":project["name"],"status":"FAILED","error":"No se pudo clonar o analizar el repositorio."})
    return {"group_id":group_id,"repositories":reports,
            "status":"COMPLETED" if all(r["status"]=="COMPLETED" for r in reports) else "PARTIAL",
            "runtime_validation":"NOT_PERFORMED",
            "limitations":["Análisis individual por repositorio; no realiza correlación global entre servicios.",
                           "Clones temporales de la rama por defecto; no modifica repositorios remotos."]}
