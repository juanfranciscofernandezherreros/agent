import pytest
from app.custom_agent_cli import safe_path, tinker_command


def test_path_scope(tmp_path):
    assert safe_path(tmp_path, "app.py") == tmp_path / "app.py"
    for path in ("../outside", ".env", ".git/config", "private.pem"):
        with pytest.raises(ValueError):
            safe_path(tmp_path, path)


def test_tinker_modes(tmp_path):
    with pytest.raises(ValueError):
        tinker_command(tmp_path)
    (tmp_path / "artisan").touch()
    assert tinker_command(tmp_path) == ["php", "artisan", "tinker"]
    assert tinker_command(tmp_path, "app") == ["docker", "compose", "exec", "app", "php", "artisan", "tinker"]
    (tmp_path / "vendor/bin").mkdir(parents=True)
    (tmp_path / "vendor/bin/sail").touch()
    assert tinker_command(tmp_path) == ["bash", "vendor/bin/sail", "artisan", "tinker"]
