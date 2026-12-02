import subprocess
from app.search_cli import search_repositories


def test_search_literal_case_insensitive(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    (repo / "sample.txt").write_text("prefix CUSTOMER.ID <tag>\ncustomerXid\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    assert search_repositories([("service", repo)], "customer.id", tmp_path) == 0
    output = capsys.readouterr().out
    assert "Coincidencias: 1" in output
    report = next(tmp_path.glob("search-*.html")).read_text(encoding="utf-8")
    assert "&lt;tag&gt;" in report
    assert "customerXid" not in report
