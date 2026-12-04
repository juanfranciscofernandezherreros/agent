import pytest
from app import studio_gitlab as gl

def test_groups_and_projects(monkeypatch):
    monkeypatch.setattr(gl,"list_accessible_groups",lambda:[{"id":2,"full_path":"z","name":"Z"},{"id":1,"full_path":"a","name":"A"}])
    monkeypatch.setattr(gl,"list_group_projects",lambda group_id,allow_empty=False:[{"gitlab_project_id":3,"name":"a/service","git_url":"https://gitlab.example/a/service.git"}])
    assert [g["id"] for g in gl.groups()]==[1,2]
    assert gl.projects(1)==[{"id":3,"name":"a/service"}]

def test_reject_unlisted_project(monkeypatch):
    monkeypatch.setattr(gl,"gitlab_settings",lambda:("https://gitlab.example","fake","gitlab.example"))
    monkeypatch.setattr(gl,"list_group_projects",lambda *a,**kw:[{"gitlab_project_id":3}])
    with pytest.raises(ValueError):
        gl.analyze_selected(1,[4])

def test_requires_llm_consent():
    with pytest.raises(ValueError):
        gl.analyze_selected(1,[3],True,False)


def test_global_search_mapping(monkeypatch):
    monkeypatch.setattr(gl,"search_group_projects",lambda q:([{"gitlab_project_id":3,"name":"a/service"},{"gitlab_project_id":7,"name":"b/service"}],False))
    assert gl.search_projects("service")=={"projects":[{"id":3,"name":"a/service"},{"id":7,"name":"b/service"}],"truncated":False}

def test_global_selection_revalidated(monkeypatch):
    monkeypatch.setattr(gl,"gitlab_settings",lambda:("https://gitlab.example","fake","gitlab.example"))
    monkeypatch.setattr(gl,"get_selected_group_projects",lambda ids:[{"gitlab_project_id":3}])
    with pytest.raises(ValueError):
        gl.analyze_selected(None,[3,7])
