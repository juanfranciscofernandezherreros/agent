import pytest
from app.studio_edits import EditJournal, digest

def test_persistent_edit_and_undo(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    source = root / "main.py"
    source.write_bytes(b"x = 1\n")
    database = tmp_path / "journal.db"
    journal = EditJournal(database)
    with pytest.raises(PermissionError):
        journal.apply(root,"main.py","x = 2\n",digest("x = 1\n"),False)
    result = journal.apply(root,"main.py","x = 2\n",digest("x = 1\n"),True)
    assert result["status"] == "written"
    assert source.read_bytes() == b"x = 2\n"
    restarted = EditJournal(database)
    assert restarted.list(root)[0]["id"] == result["checkpoint"]
    assert restarted.undo(root,result["checkpoint"],True)["status"] == "written"
    assert source.read_bytes() == b"x = 1\n"

def test_conflict_and_workspace_boundary(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    source = root / "main.py"
    source.write_bytes(b"x = 1\n")
    journal = EditJournal(tmp_path / "journal.db")
    with pytest.raises(ValueError):
        journal.apply(root,"main.py","x = 3\n",digest("outdated"),True)
    result = journal.apply(root,"main.py","x = 2\n",digest("x = 1\n"),True)
    with pytest.raises(ValueError):
        journal.undo(other,result["checkpoint"],True)
    source.write_bytes(b"x = 4\n")
    with pytest.raises(ValueError):
        journal.undo(root,result["checkpoint"],True)
    assert source.read_bytes() == b"x = 4\n"
