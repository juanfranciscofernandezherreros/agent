import pytest
from app.studio_sdd import describe, run_analysis

def test_static_plan():
    names = [s["agent"] for s in describe()]
    assert names == ["inventory","deep_analysis","functional_analysis","java_analysis","quality_analysis","cross_validation","repository_report"]
    assert not any(n.startswith("llm_") for n in names)
    assert "llm_bug_hunter" in [s["agent"] for s in describe(True)]

def test_llm_requires_consent(tmp_path):
    with pytest.raises(ValueError):
        run_analysis(tmp_path,use_llm=True,consent=False)

def test_static_workflow_preserves_source(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_AGENTS_ENABLED","true")
    source = tmp_path / "example.py"
    source.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    before = source.read_bytes()
    report = run_analysis(tmp_path)
    assert report["status"] == "COMPLETED"
    assert report["runtime_validation"] == "NOT_PERFORMED"
    assert "inventory" in report["results"]
    assert "cross_validation" in report["results"]
    assert not any(n.startswith("llm_") for n in report["results"])
    assert source.read_bytes() == before
    assert list(tmp_path.iterdir()) == [source]
