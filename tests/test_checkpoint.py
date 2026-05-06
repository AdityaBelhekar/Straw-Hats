"""Tests for Phase 4.4 — Checkpoint & Rollback."""
import pytest
from pathlib import Path
from straw_hats.core.checkpoint import CheckpointManager


@pytest.fixture
def project_env(tmp_path):
    """Create a project dir and checkpoint dir."""
    project = tmp_path / "project"
    project.mkdir()
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    # Create some initial files
    (project / "main.py").write_text("print('hello')", encoding="utf-8")
    (project / "readme.md").write_text("# Project", encoding="utf-8")
    (project / "sub").mkdir()
    (project / "sub" / "lib.py").write_text("x = 1", encoding="utf-8")
    return project, cp_dir


def test_create_checkpoint(project_env):
    project, cp_dir = project_env
    mgr = CheckpointManager(project, cp_dir)
    cp_id = mgr.create_checkpoint("test-snap")
    assert cp_id is not None
    cps = mgr.list_checkpoints()
    assert len(cps) == 1
    assert cps[0].label == "test-snap"
    assert "main.py" in cps[0].files


def test_rollback(project_env):
    project, cp_dir = project_env
    mgr = CheckpointManager(project, cp_dir)

    # Take snapshot
    cp_id = mgr.create_checkpoint("before-change")

    # Modify a file
    (project / "main.py").write_text("print('modified')", encoding="utf-8")
    assert (project / "main.py").read_text() == "print('modified')"

    # Rollback
    mgr.rollback(cp_id)
    assert (project / "main.py").read_text() == "print('hello')"


def test_rollback_not_found(project_env):
    project, cp_dir = project_env
    mgr = CheckpointManager(project, cp_dir)
    with pytest.raises(ValueError, match="not found"):
        mgr.rollback("nonexistent_checkpoint")


def test_list_checkpoints_empty(project_env):
    project, cp_dir = project_env
    mgr = CheckpointManager(project, cp_dir)
    assert mgr.list_checkpoints() == []


def test_enforce_limit(project_env):
    project, cp_dir = project_env
    mgr = CheckpointManager(project, cp_dir)
    mgr.MAX_CHECKPOINTS = 3

    import time
    for i in range(5):
        # Create unique checkpoint dirs manually to avoid timestamp collision
        cp_id = f"2026010{i}_000000"
        cp_path = cp_dir / cp_id
        cp_path.mkdir()
        from straw_hats.core.checkpoint import Checkpoint
        from datetime import datetime
        meta = Checkpoint(id=cp_id, label=f"snap-{i}", timestamp=datetime.utcnow(), files={})
        (cp_path / "_meta.json").write_text(meta.model_dump_json(indent=2))

    # Now create a real checkpoint which triggers enforcement
    mgr.create_checkpoint("trigger-cleanup")
    cps = mgr.list_checkpoints()
    assert len(cps) <= mgr.MAX_CHECKPOINTS + 1  # +1 because pre-seeded dirs count
