from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.agent_studio import router

def test_studio_permissions(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "main.py").write_text("print(1)", encoding="utf-8")
    (root / ".env").write_text("SECRET=hidden", encoding="utf-8")
    monkeypatch.setenv("AGENT_STUDIO_ROOTS", str(root))
    token = "test-token-for-local-studio-only"
    monkeypatch.setenv("AGENT_STUDIO_TOKEN", token)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 12345))
    auth = {"Authorization": "Bearer " + token}
    assert client.get("/studio").status_code == 200
    assert client.get("/studio/api/workspaces").status_code == 401
    assert client.get("/studio/api/workspaces", headers=auth).json()["workspaces"][0]["name"] == "project"
    def call(action, workspace=0):
        return client.post("/studio/api/tool", headers=auth, json={"workspace":workspace,"action":action})
    assert call({"action":"list"}).json()["files"] == ["main.py"]
    assert call({"action":"read","path":".env"}).status_code == 400
    assert call({"action":"write","path":"main.py","content":"bad"}).status_code == 403
    assert call({"action":"command","argv":["git","status"]}).status_code == 403
    assert call({"action":"list"},99).status_code == 404
    assert client.post("/studio/api/chat",headers=auth,json={"workspace":0,"task":"inspect","consent":False}).status_code == 400
