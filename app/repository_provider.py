"""Provider interface for catalog, read-only credentials and repository activity."""
from . import github, gitlab


class RepositoryProvider:
    def __init__(self, name):
        self.name = name.lower()
        if self.name not in {"github", "gitlab"}:
            raise ValueError("Proveedor no válido: GitLab o GitHub.")
        self.id_key = "github_repository_id" if self.name == "github" else "gitlab_project_id"
        self.module = github if self.name == "github" else gitlab

    def settings(self):
        return self.module.github_settings() if self.name == "github" else self.module.gitlab_settings()

    def owners(self):
        return self.module.list_accessible_owners() if self.name == "github" else self.module.list_accessible_groups()

    def repositories(self, owner, allow_empty=False):
        method = self.module.list_owner_repositories if self.name == "github" else self.module.list_group_projects
        return method(owner, allow_empty=allow_empty)

    def selected(self, ids):
        method = self.module.get_selected_repositories if self.name == "github" else self.module.get_selected_group_projects
        return method(ids)
