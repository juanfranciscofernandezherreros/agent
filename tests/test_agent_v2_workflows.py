import pytest
from app.agent_planning import Plan
from app.agent_checkpoints import Checkpoints
from app.agent_sandbox import sandbox_command


def test_plan():
    plan = Plan(["Inspect", "Verify"])
    plan.complete(0, "main.py:1")
    assert plan.status()[0]["status"] == "reported_complete"
    with pytest.raises(ValueError):
        plan.complete(2, "missing")
    with pytest.raises(ValueError):
        Plan([])


def test_checkpoint_restore(tmp_path):
    p = tmp_path / "main.py"
    p.write_bytes(b"after")
    checkpoints = Checkpoints(tmp_path)
    checkpoints.record("main.py", b"before", b"after")
    assert checkpoints.undo(lambda _: False)["status"] == "denied"
    assert p.read_bytes() == b"after"
    assert checkpoints.undo(lambda _: True)["status"] == "restored"
    assert p.read_bytes() == b"before"


def test_checkpoint_conflict(tmp_path):
    p = tmp_path / "main.py"
    p.write_bytes(b"external")
    checkpoints = Checkpoints(tmp_path)
    checkpoints.record("main.py", b"before", b"after")
    with pytest.raises(ValueError):
        checkpoints.undo(lambda _: True)
    assert p.read_bytes() == b"external"


def test_checkpoint_new_file(tmp_path):
    p = tmp_path / "main.py"
    p.write_bytes(b"new")
    checkpoints = Checkpoints(tmp_path)
    checkpoints.record("main.py", None, b"new")
    checkpoints.undo(lambda _: True)
    assert not p.exists()


def test_sandbox_flags(tmp_path):
    cmd = sandbox_command("sha256:" + "a" * 64, "test", ["python", "-m", "pytest"], tmp_path)
    for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never", "--user=65534:65534"):
        assert flag in cmd
    assert any("target=/workspace,readonly" in arg for arg in cmd)
    with pytest.raises(ValueError):
        sandbox_command("python:latest", "test", ["python"], tmp_path)
