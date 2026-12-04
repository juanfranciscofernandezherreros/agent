import json
import pytest
from app.agent_core import AgentCore
from app.agent_team import investigate_team

class FakeClient:
    def __init__(self, replies):
        self.replies = iter(replies)
    def complete_text(self, system, user):
        return next(self.replies)

def test_team(tmp_path):
    (tmp_path / "main.py").write_text("x = 1", encoding="utf-8")
    client = FakeClient([json.dumps({"action":"read","path":"main.py"}),
                         json.dumps({"action":"done","message":"main.py:1"}),
                         json.dumps({"action":"done","message":"No runtime proof"}),
                         "Combined report"])
    result = investigate_team(AgentCore(tmp_path),client,"inspect",["review","testing"])
    assert result["model_calls"] == 4
    assert result["reports"][0]["tools"][0]["path"] == "main.py"
    assert result["status"] == "completed"

def test_team_blocks_write(tmp_path):
    client = FakeClient([json.dumps({"action":"write","path":"main.py","content":"bad"})])
    result = investigate_team(AgentCore(tmp_path,allow_write=True),client,"inspect",["repair"],max_steps=1)
    assert result["status"] == "partial"
    assert not (tmp_path / "main.py").exists()

def test_team_limits(tmp_path):
    with pytest.raises(ValueError):
        investigate_team(AgentCore(tmp_path),None,"inspect",["review","review"])
