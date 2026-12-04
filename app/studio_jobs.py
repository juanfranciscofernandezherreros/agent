"""Local analysis job registry. One active job; terminal results retained until next run."""
import threading
import time
import uuid
from copy import deepcopy

_TERMINAL = {"COMPLETED","PARTIAL","FAILED","SKIPPED"}
_guard = threading.Lock()
_jobs = {}

def start(project_ids, run, release):
    ident = uuid.uuid4().hex
    job = {"id":ident,"status":"RUNNING","started_at":time.time(),"finished_at":None,
           "repositories":[{"id":pid,"name":str(pid),"status":"PENDING","steps":[]} for pid in project_ids],
           "result":None,"error":None}
    with _guard:
        _jobs.clear()
        _jobs[ident] = job
    def progress(event):
        with _guard:
            for item in job["repositories"]:
                if item["id"] == event["id"]:
                    # Only allow progress metadata; never send excerpts or raw errors here.
                    item.update({k:event[k] for k in ("name","status","error") if k in event})
                    if "steps" in event:
                        item["steps"] = [{k:s[k] for k in ("agent","label","status","duration_ms","evidence_count","error_count") if k in s} for s in event["steps"]]
                    break
    def worker():
        try:
            result = run(progress)
            with _guard:
                job["result"] = result
                job["status"] = result.get("status","FAILED")
        except Exception:
            with _guard:
                job["status"]="FAILED"
                job["error"]="No se pudo completar el análisis. Comprueba permisos y configuración."
        finally:
            with _guard:
                for item in job["repositories"]:
                    if item["status"] not in _TERMINAL:
                        item["status"]="FAILED" if item["status"]!="PENDING" else "SKIPPED"
                    for step in item["steps"]:
                        if step.get("status") not in _TERMINAL:
                            step["status"]="SKIPPED" if step.get("status")=="PENDING" else "FAILED"
                job["finished_at"]=time.time()
            release()
    try:
        threading.Thread(target=worker,daemon=True,name="studio-analysis").start()
    except Exception:
        with _guard:
            _jobs.pop(ident,None)
        raise
    return ident

def snapshot(ident, include_result=False):
    with _guard:
        job = _jobs.get(ident)
        if job is None:
            return None
        result = deepcopy({k:v for k,v in job.items() if k!="result"})
        if include_result:
            result["result"]=deepcopy(job["result"])
    result["elapsed_seconds"]=round((result["finished_at"] or time.time())-result["started_at"],1)
    result["total"]=len(result["repositories"])
    result["finished"]=sum(r["status"] in _TERMINAL for r in result["repositories"])
    return result
