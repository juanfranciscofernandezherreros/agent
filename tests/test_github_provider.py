from datetime import datetime, timezone
import httpx
import pytest
from app import github
from app.github_activity import analyze_github_activity
from app.engines import _git_env
import base64

@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("GITHUB_BASE_URL", "https://github.com")
    monkeypatch.delenv("GITHUB_API_URL", raising=False)

def repo(pid=1, name="alice/service", **extra):
    return {"id": pid, "full_name": name, "clone_url": "https://github.com/" + name + ".git", "default_branch": "main", **extra}

def test_catalog_filters_and_owner(monkeypatch):
    def handler(request):
        assert request.headers["Authorization"] == "Bearer test-token"
        return httpx.Response(200, json=[repo(), repo(2, "org/other"), repo(3, "alice/old", archived=True)])
    monkeypatch.setattr(github, "github_client", lambda: httpx.Client(transport=httpx.MockTransport(handler), headers={"Authorization":"Bearer test-token"}))
    assert [r["name"] for r in github.list_owner_repositories("alice")] == ["alice/service"]
    assert len(github.list_owner_repositories("~all")) == 2

def test_auth_host_and_api_validation(monkeypatch):
    env = _git_env("https://github.com/alice/service.git", "test-token", "github.com")
    assert base64.b64decode(env["GIT_CONFIG_VALUE_0"].split()[-1]).decode() == "x-access-token:test-token"
    assert _git_env("https://evil.example/a.git", "test-token", "github.com") is None
    monkeypatch.setenv("GITHUB_API_URL", "https://evil.example")
    with pytest.raises(ValueError):
        github.github_settings()

def test_activity_deduplicates_and_marks_partial():
    when = "2026-11-10T00:00:00Z"
    commit = {"author":{"name":"Ana"}, "committer":{"date":when}}
    def handler(request):
        p = request.url.path
        if p == "/repositories/1": data = repo()
        elif p.endswith("/branches"): data = [{"name":"main","commit":{"sha":"abc"}},{"name":"dev","commit":{"sha":"def"}}]
        elif p.endswith("/commits/abc") or p.endswith("/commits/def"): data = {"commit":commit}
        elif p.endswith("/commits"): data = [{"sha":"abc","commit":commit}]
        elif p.endswith("/events"): data = [{"id":"1","type":"PushEvent","created_at":when,"actor":{"login":"ana"},"payload":{}}]
        else: return httpx.Response(404)
        return httpx.Response(200, json=data)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = analyze_github_activity(1, client=client, now=datetime(2026,11,12,tzinfo=timezone.utc))
    assert result["branches"]["recent"] == 2
    assert result["commits"]["total"] == 1
    assert result["pushes"]["truncated"] and result["pushes"]["total"] == 1
    assert result["pushes"]["top_user"]["commits_pushed"] is None


def test_manual_repo_scope_and_validation():
    assert github.manual_scope("https://github.com/alice/service.git") == "~repo:alice:service"
    assert github.manual_scope("alice/service") == "~repo:alice:service"
    with pytest.raises(ValueError):
        github.manual_scope("https://other.example/alice/service")
