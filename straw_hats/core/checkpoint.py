"""Checkpoint system — snapshot and rollback file state."""
from __future__ import annotations
import hashlib
import shutil
import json
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.checkpoint")


class Checkpoint(BaseModel):
    id: str
    label: str
    timestamp: datetime
    files: dict[str, str]  # relative_path -> sha256 hash


class CheckpointManager:
    MAX_CHECKPOINTS = 20

    def __init__(self, project_root: Path, checkpoint_dir: Path | None = None) -> None:
        self.root = project_root
        self.cp_dir = checkpoint_dir or (Path.home() / ".ship" / "checkpoints")
        self.cp_dir.mkdir(parents=True, exist_ok=True)

    def create_checkpoint(self, label: str = "auto") -> str:
        """Snapshot current file state. Returns checkpoint ID."""
        ts = datetime.now(timezone.utc)
        cp_id = ts.strftime("%Y%m%d_%H%M%S")
        cp_path = self.cp_dir / cp_id
        cp_path.mkdir(parents=True, exist_ok=True)

        files = {}
        for f in self.root.rglob("*"):
            if f.is_file() and ".git" not in f.parts:
                rel = str(f.relative_to(self.root))
                h = hashlib.sha256(f.read_bytes()).hexdigest()
                files[rel] = h
                dest = cp_path / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)

        meta = Checkpoint(id=cp_id, label=label, timestamp=ts, files=files)
        (cp_path / "_meta.json").write_text(meta.model_dump_json(indent=2))
        self._enforce_limit()
        log.info(f"Checkpoint created: {cp_id} ({label})")
        return cp_id

    def rollback(self, checkpoint_id: str) -> None:
        """Restore files from a checkpoint."""
        cp_path = self.cp_dir / checkpoint_id
        if not cp_path.exists():
            raise ValueError(f"Checkpoint not found: {checkpoint_id}")
        meta = Checkpoint.model_validate_json((cp_path / "_meta.json").read_text())
        for rel in meta.files:
            src = cp_path / rel
            dest = self.root / rel
            if src.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
        log.info(f"Rolled back to checkpoint: {checkpoint_id}")

    def list_checkpoints(self) -> list[Checkpoint]:
        result = []
        for d in sorted(self.cp_dir.iterdir()):
            meta_file = d / "_meta.json"
            if meta_file.exists():
                result.append(Checkpoint.model_validate_json(meta_file.read_text()))
        return result

    def _enforce_limit(self) -> None:
        cps = sorted([d for d in self.cp_dir.iterdir() if d.is_dir()])
        while len(cps) > self.MAX_CHECKPOINTS:
            shutil.rmtree(cps.pop(0))
