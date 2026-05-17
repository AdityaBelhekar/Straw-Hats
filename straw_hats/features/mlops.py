"""MLOps — trajectory export and batch processing."""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime
from pydantic import BaseModel, Field
from straw_hats.core.session import SessionStore
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.mlops")

class TrajectoryEntry(BaseModel):
    """Single turn in a trajectory (ShareGPT format)."""
    from_: str = Field(alias="from")  # "human", "gpt", "system"
    value: str

class TrajectoryExporter:
    """Export sessions as training data in ShareGPT format."""

    def __init__(self, session_store: SessionStore) -> None:
        self.store = session_store

    async def export_session(self, session_id: str) -> list[dict]:
        """Export a single session as ShareGPT conversation."""
        session = await self.store.get_session(session_id)
        if not session:
            return []

        conversations = []
        for msg in session.messages:
            role_map = {"user": "human", "assistant": "gpt", "system": "system"}
            conversations.append({
                "from": role_map.get(msg.role, "human"),
                "value": msg.content,
            })
        return conversations

    async def export_all(self, output_path: Path, format: str = "sharegpt") -> int:
        """Export all sessions to a JSONL file."""
        # This is a stub — full implementation queries all sessions
        output_path.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with open(output_path, "w", encoding="utf-8") as f:
            # TODO: iterate all sessions from DB
            pass
        log.info(f"Exported {count} trajectories to {output_path}")
        return count

    async def export_crew_trajectory(self, session_id: str) -> dict:
        """Export full multi-agent session — all crew interactions + reasoning.
        
        This is richer than standard ShareGPT: captures inter-agent messages,
        mutiny events, bounty assignments, tool calls, and decision reasoning.
        """
        session = await self.store.get_session(session_id)
        if not session:
            return {}
        return {
            "session_id": session_id,
            "messages": [m.model_dump() for m in session.messages],
            "format": "crew_trajectory",
            "version": "1.0",
        }

class BatchProcessor:
    """Run the crew across hundreds of prompts for evaluation/training data."""

    async def run(
        self, prompts_file: Path, output_dir: Path,
        workers: int = 10, checkpoint_every: int = 100,
    ) -> None:
        """Process a JSONL file of prompts in parallel.
        
        Each line: {"prompt": "...", "id": "..."}
        Output: one result file per prompt in output_dir.
        """
        # Read prompts
        # Create worker pool with asyncio.Semaphore(workers)
        # Process each prompt through Gateway.handle_message()
        # Save results as JSONL
        # Checkpoint every N completions
        pass
