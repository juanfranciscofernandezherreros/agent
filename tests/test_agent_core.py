from pathlib import Path
import pytest
from app.agent_core import AgentCore, validate_action, safe_path
from app.agent_sessions import SessionStore
from app.agent_runtime import check_development


def test_read_search_and_permissions(tmp_path):
    (tmp_path / "main.py").write_text("first\nneedle\n", encoding="utf-8")
    (tmp_path / ".env").write_text("needle", encoding="utf-8")
    core = AgentCore(tmp_path)
    assert core.execute({"action":"read","path":"main.py","start":2})["lines"][0]["line"] == 2
    assert len(core.execute({"action":"search","query":"needle"})["matches"]) == 1
    with pytest.raises(PermissionError):
        core.execute({"action":"write","path":"main.py","content":"new"})
    with pytest.raises(PermissionError):
        core.execute({"action":"command","argv":["git","status"]})


def test_write_approval(tmp_path):
    action = {"action":"write","path":"main.py","content":"print(1)\n"}
    assert AgentCore(tmp_path, allow_write=True).execute(action)["status"] == "denied"
    assert not (tmp_path / "main.py").exists()
    core = AgentCore(tmp_path, allow_write=True, approve=lambda _: True)
    assert core.execute(action)["status"] == "written"
    assert (tmp_path / "main.py").read_text() == action["content"]


@pytest.mark.parametrize("name", ["../outside.py", ".env", ".ssh/key", "secret.json", ".git/config"])
def test_blocked_paths(tmp_path, name):
    with pytest.raises(ValueError):
        safe_path(tmp_path, name)


def test_validation():
    with pytest.raises(ValueError):
        validate_action({"action":"read","path":123})
    with pytest.raises(ValueError):
        validate_action({"action":"command","argv":["git", 1]})


def test_sessions(tmp_path):
    store = SessionStore(tmp_path / "sessions.db")
    sid = store.open(tmp_path)
    store.append(sid, "task", {"task":"inspect"})
    assert store.open(tmp_path, sid) == sid
    assert store.recent(sid)[0]["payload"]["task"] == "inspect"
    with pytest.raises(ValueError):
        store.open(tmp_path / "other", sid)


def test_runtime_blocks_production(tmp_path, monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    (tmp_path / ".env").write_text("APP_ENV=production\nDB_CONNECTION=sqlite\nDB_DATABASE=:memory:\n")
    with pytest.raises(PermissionError):
        check_development(tmp_path)
