from app import download_cli


def test_download_group_continues_after_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(download_cli, "WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(download_cli, "gitlab_settings", lambda: ("https://gitlab.com", "token", "gitlab.com"))
    monkeypatch.setattr(download_cli, "list_group_projects", lambda group: [
        {"name": "group/a", "git_url": "https://gitlab.com/group/a.git"},
        {"name": "group/b", "git_url": "https://gitlab.com/group/b.git"},
    ])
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
