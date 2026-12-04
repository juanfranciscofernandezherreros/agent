import pytest
from app.studio_review import scan_findings, preview_patch

def test_findings_scope_and_redaction(tmp_path):
    (tmp_path / "main.py").write_text("password = 'example-secret-123'\n# TODO: test\n", encoding="utf-8")
    (tmp_path / ".env").write_text("password = 'ignored-secret'\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_main.py").write_text("# TODO: test\n", encoding="utf-8")
    result = scan_findings(tmp_path)
    assert result["files_scanned"] == 2
    assert {f["scope"] for f in result["findings"]} == {"test", "production"}
    secret = next(f for f in result["findings"] if f["code"] == "BUG006")
    assert secret["excerpt"] == "[REDACTED]"
    assert all(f["file"] != ".env" for f in result["findings"])

def test_preview_never_writes(tmp_path):
    source = tmp_path / "main.py"
    source.write_text("x = 1\n", encoding="utf-8")
    result = preview_patch(tmp_path, "main.py", "x = 2\n")
    assert result["applied"] is False
    assert result["changed"] is True
    assert "+x = 2" in result["diff"]
    assert source.read_text(encoding="utf-8") == "x = 1\n"
    with pytest.raises(ValueError):
        preview_patch(tmp_path, "../outside.py", "x = 3")
