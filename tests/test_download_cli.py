from app import download_cli


def test_download_group_continues_after_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(download_cli, "WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(download_cli, "gitlab_settings", lambda: ("https://gitlab.com", "token", "gitlab.com"))
    monkeypatch.setattr(download_cli, "list_group_projects", lambda group: [
        {"name": "group/a", "git_url": "https://gitlab.com/group/a.git"},
        {"name": "group/b", "git_url": "https://gitlab.com/group/b.git"},
    ])
    monkeypatch.setattr("builtins.input", lambda _: "A")
    calls = []

    def clone(project_id, url, **kwargs):
        calls.append((project_id, url, kwargs))
        if len(calls) == 1:
            raise RuntimeError("clone failed")

    monkeypatch.setattr(download_cli, "clone_repository", clone)
    assert download_cli.download_group("42") == 1
    assert len(calls) == 2
    assert calls[1][0].endswith("/2-group-b")
    assert calls[1][2] == {"auth_token": "token", "auth_host": "gitlab.com"}


def test_select_projects_lists_before_input_and_deduplicates(monkeypatch, capsys):
    projects = [{"name": "alpha"}, {"name": "beta"}, {"name": "gamma"}]
    choices = iter(["", "9", "3,1,3"])

    def choose(_):
        output = capsys.readouterr().out
        if not getattr(choose, "called", False):
            assert all(p["name"] in output for p in projects)
            choose.called = True
        return next(choices)

    monkeypatch.setattr("builtins.input", choose)
    assert download_cli.select_projects(projects) == [projects[2], projects[0]]


def test_download_only_selected(monkeypatch, tmp_path):
    monkeypatch.setattr(download_cli, "WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(download_cli, "gitlab_settings", lambda: ("https://gitlab.com", "token", "gitlab.com"))
    projects = [{"name": name, "git_url": f"https://gitlab.com/g/{name}.git"} for name in ("a", "b", "c")]
    monkeypatch.setattr(download_cli, "list_group_projects", lambda group: projects)
    calls = []
    monkeypatch.setattr(download_cli, "clone_repository", lambda project_id, url, **kwargs: calls.append(url))
    monkeypatch.setattr("builtins.input", lambda _: "2")
    assert download_cli.download_group("42") == 0
    assert calls == [projects[1]["git_url"]]


def test_cancel_before_clone(monkeypatch, tmp_path):
    monkeypatch.setattr(download_cli, "WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(download_cli, "gitlab_settings", lambda: ("https://gitlab.com", "token", "gitlab.com"))
    monkeypatch.setattr(download_cli, "list_group_projects", lambda group: [{"name": "a"}])
    monkeypatch.setattr("builtins.input", lambda _: "0")
    assert download_cli.download_group("42") == 0
    assert list(tmp_path.iterdir()) == []
