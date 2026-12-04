import httpx
from app import gitlab_content_search as search

def test_global_content(monkeypatch):
    monkeypatch.setattr(search,"gitlab_settings",lambda:("https://gitlab.example","fake","gitlab.example"))
    def handler(request):
        assert request.headers["PRIVATE-TOKEN"]=="fake"
        if request.url.path=="/api/v4/search":
            assert request.url.params["scope"]=="blobs"
            return httpx.Response(200,json=[{"project_id":7,"path":"src/A.java","ref":"main","startline":8,"data":"PaymentService"}])
        return httpx.Response(200,json={"id":7,"namespace":{"kind":"group"},"path_with_namespace":"team/service","http_url_to_repo":"https://gitlab.example/team/service.git","default_branch":"main"})
    real_client=httpx.Client
    monkeypatch.setattr(search.httpx,"Client",lambda **kw:real_client(transport=httpx.MockTransport(handler),**kw))
    result=search.search_content("PaymentService")
    assert result["method"]=="global"
    assert result["matches"][0]["url"]=="https://gitlab.example/team/service/-/blob/main/src/A.java#L8"

def test_project_fallback(monkeypatch):
    monkeypatch.setattr(search,"gitlab_settings",lambda:("https://gitlab.example","fake","gitlab.example"))
    def handler(request):
        if request.url.path=="/api/v4/search":
            return httpx.Response(400)
        if request.url.path=="/api/v4/projects":
            return httpx.Response(200,json=[{"id":7,"namespace":{"kind":"group"},"path_with_namespace":"team/service","http_url_to_repo":"https://gitlab.example/team/service.git","default_branch":"main"}])
        return httpx.Response(200,json=[{"path":"A.java","startline":4,"data":"text"}])
    real_client=httpx.Client
    monkeypatch.setattr(search.httpx,"Client",lambda **kw:real_client(transport=httpx.MockTransport(handler),**kw))
    result=search.search_content("text")
    assert result["method"]=="project_fallback"
    assert result["partial"] is True
    assert result["projects_checked"]==1
    assert result["matches"][0]["id"]==7
