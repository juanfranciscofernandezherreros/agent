import threading
from app import studio_jobs

def test_live_progress_and_result():
    ready, proceed, finished = threading.Event(),threading.Event(),threading.Event()
    def run(progress):
        progress({"id":7,"name":"team/service","status":"RUNNING","steps":[{"agent":"inventory","status":"RUNNING","detail":"not for progress"}]})
        ready.set()
        assert proceed.wait(5)
        progress({"id":7,"name":"team/service","status":"COMPLETED","steps":[{"agent":"inventory","status":"COMPLETED","evidence_count":2}]})
        return {"status":"COMPLETED","repositories":[]}
    ident=studio_jobs.start([7],run,finished.set)
    try:
        assert ready.wait(5)
        snapshot=studio_jobs.snapshot(ident)
        assert snapshot["finished"]==0
        assert snapshot["repositories"][0]["steps"]==[{"agent":"inventory","status":"RUNNING"}]
        assert "result" not in snapshot
    finally:
        proceed.set()
        assert finished.wait(5)
    result=studio_jobs.snapshot(ident,True)
    assert result["finished"]==1
    assert result["status"]=="COMPLETED"
    assert result["result"]["status"]=="COMPLETED"

def test_job_failure_releases_lock():
    finished=threading.Event()
    def fail(progress):
        raise RuntimeError("private diagnostic")
    ident=studio_jobs.start([8],fail,finished.set)
    assert finished.wait(5)
    snapshot=studio_jobs.snapshot(ident,True)
    assert snapshot["status"]=="FAILED"
    assert snapshot["finished"]==1
    assert "private diagnostic" not in str(snapshot)
    assert snapshot["result"] is None
