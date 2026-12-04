"""Read-only code search using GitLab API; never clones repositories."""
from urllib.parse import quote, urlparse
import httpx
from .gitlab import gitlab_settings, _group_project
from .codegen import _redact

MAX_PROJECTS = 100
MAX_RESULTS = 500
MAX_PAGES = 5

def search_content(query):
    query = query.strip()
    if not 1 <= len(query) <= 500:
        raise ValueError("Introduce entre 1 y 500 caracteres")
    base, token, host = gitlab_settings()
    headers = {"PRIVATE-TOKEN": token}
    matches, seen, metadata = [], set(), {}
    partial = False
    failed = 0

    with httpx.Client(timeout=15.0, follow_redirects=False, headers=headers) as client:
        def project(pid):
            if pid not in metadata:
                response = client.get(base+"/api/v4/projects/"+str(pid))
                if response.status_code in (403,404):
                    metadata[pid] = None
                else:
                    response.raise_for_status()
                    raw = response.json()
                    item = _group_project(raw,host)
                    metadata[pid] = (item,raw) if item else None
            return metadata[pid]

        def collect(batch, default_pid=None):
            nonlocal partial
            if not isinstance(batch,list):
                raise RuntimeError("Respuesta inesperada de GitLab")
            for row in batch:
                pid = row.get("project_id",default_pid)
                if not isinstance(pid,int) or pid<=0:
                    continue
                info = project(pid)
                if not info:
                    continue
                item, raw = info
                path = row.get("path") or row.get("filename")
                ref = row.get("ref") or raw.get("default_branch")
                line = row.get("startline")
                if not isinstance(path,str) or not path or not isinstance(ref,str) or not ref:
                    continue
                key = (pid,path,ref,line,row.get("data"))
                if key in seen:
                    continue
                seen.add(key)
                if len(matches)>=MAX_RESULTS:
                    partial=True
                    return
                url = base+"/"+quote(item["name"],safe="/")+"/-/blob/"+quote(ref,safe="")+"/"+quote(path,safe="/")
                if isinstance(line,int) and line>0:
                    url += "#L"+str(line)
                matches.append({"id":pid,"name":item["name"],"file":path,"ref":ref,
                                "start_line":line,"snippet":_redact(str(row.get("data") or "")[:4000]),"url":url})

        params = {"scope":"blobs","search":query,"per_page":100}
        response = client.get(base+"/api/v4/search",params={**params,"page":1})
        if response.status_code not in (400,403,404,422):
            response.raise_for_status()
            batch = response.json()
            collect(batch)
            for page in range(2,MAX_PAGES+1):
                if len(batch)<100 or len(matches)>=MAX_RESULTS:
                    break
                response = client.get(base+"/api/v4/search",params={**params,"page":page})
                response.raise_for_status()
                batch=response.json()
                collect(batch)
            partial = partial or len(batch)>=100 or len(matches)>=MAX_RESULTS
            return {"matches":matches,"method":"global","partial":partial,"projects_failed":0}
        # Basic search may be enabled only at project level.
        catalog=[]
        for page in range(1,MAX_PAGES+1):
            response=client.get(base+"/api/v4/projects",params={"membership":"true","archived":"false","per_page":100,"page":page})
            response.raise_for_status()
            batch=response.json()
            for raw in batch:
                item=_group_project(raw,host)
                if item:
                    pid=item["gitlab_project_id"]
                    metadata[pid]=(item,raw)
                    if pid not in catalog:
                        catalog.append(pid)
            if len(batch)<100 or len(catalog)>MAX_PROJECTS:
                break
        partial = len(catalog)>MAX_PROJECTS or len(batch)>=100
        checked=0
        for pid in catalog[:MAX_PROJECTS]:
            if len(matches)>=MAX_RESULTS:
                partial=True
                break
            checked+=1
            try:
                for page in range(1,MAX_PAGES+1):
                    response=client.get(base+"/api/v4/projects/"+str(pid)+"/search",params={**params,"page":page})
                    response.raise_for_status()
                    batch=response.json()
                    collect(batch,pid)
                    if len(batch)<100:
                        break
                    if page==MAX_PAGES or len(matches)>=MAX_RESULTS:
                        partial=True
                        break
            except (httpx.HTTPError,RuntimeError,ValueError):
                failed+=1
        return {"matches":matches,"method":"project_fallback","partial":True,
                "projects_checked":checked,"projects_failed":failed,
                "limitations":["La búsqueda global no está disponible. Alternativa limitada a 100 proyectos de los que eres miembro."]}
