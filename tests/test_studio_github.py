from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.agent_studio import router
from app import studio_gitlab
from app import github_tools
from app.repository_provider import RepositoryProvider


def test_studio_github_catalog_requires_local_auth(monkeypatch):
    monkeypatch.setenv("AGENT_STUDIO_TOKEN","local-token-at-least-24-characters")
    monkeypatch.setattr(RepositoryProvider,"owners",lambda self:[{"id":"alice","name":"alice","full_path":"alice"}])
    monkeypatch.setattr(RepositoryProvider,"repositories",lambda self,owner,allow_empty=False:[{"github_repository_id":7,"name":"alice/app"}])
    app=FastAPI()
    app.include_router(router)
    client=TestClient(app,base_url="http://localhost",client=("127.0.0.1",12345))
    auth={"Authorization":"Bearer local-token-at-least-24-characters"}
    assert client.get("/studio/api/github/groups").status_code==401
    assert client.get("/studio/api/github/groups",headers=auth).json()["groups"][0]["id"]=="alice"
    assert client.get("/studio/api/github/groups/alice/projects",headers=auth).json()["projects"]==[{"id":7,"name":"alice/app"}]


def test_github_diff_redacts_sensitive_paths():
    result=github_tools._diff({"filename":".env","patch":"SECRET=abc"})
    assert result["truncated"]
    assert "SECRET" not in result["diff"]


def test_github_studio_revalidates_selection(monkeypatch):
    import pytest
    monkeypatch.setattr(RepositoryProvider,"settings",lambda self:("https://api.github.com","token","github.com"))
    monkeypatch.setattr(RepositoryProvider,"selected",lambda self,ids:[{"github_repository_id":7,"name":"alice/app"}])
    with pytest.raises(ValueError):
        studio_gitlab.analyze_selected(None,[8],provider="github")


def test_remote_sdd_dispatch_and_local_regression(monkeypatch, tmp_path):
    from app import agent_studio, studio_sdd
    monkeypatch.setattr(studio_gitlab, "analyze_selected", lambda *a, **kw: {"provider":kw["provider"]})
    result=agent_studio.studio_gitlab_sdd("github",agent_studio.GitLabSDDRequest(project_ids=[7]))
    assert result=={"provider":"github"}
    class Core:
        root=tmp_path
    monkeypatch.setattr(agent_studio,"core_for",lambda i:Core())
    monkeypatch.setattr(studio_sdd,"run_analysis",lambda root,use_llm,consent:{"local":True})
    assert agent_studio.sdd_run(agent_studio.SDDRequest(workspace=0))=={"local":True}
