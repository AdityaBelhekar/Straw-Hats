"""Fleet Mode — multi-project management."""
from __future__ import annotations
from pathlib import Path
from datetime import datetime
from pydantic import BaseModel, Field
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.fleet")

class FleetShip(BaseModel):
    name: str
    path: Path
    created_at: datetime = Field(default_factory=datetime.utcnow)
    active: bool = False

class FleetManager:
    """Manages multiple Ship instances (projects)."""

    def __init__(self, fleet_dir: Path | None = None) -> None:
        self.fleet_dir = fleet_dir or (Path.home() / ".ship" / "fleet")
        self.fleet_dir.mkdir(parents=True, exist_ok=True)
        self._active_file = Path.home() / ".ship" / "active_fleet"

    def create_ship(self, name: str) -> FleetShip:
        """Create a new ship (project)."""
        ship_dir = self.fleet_dir / name
        ship_dir.mkdir(parents=True, exist_ok=True)
        # Create config directory structure
        (ship_dir / "memories").mkdir(exist_ok=True)
        (ship_dir / "memories" / "team").mkdir(exist_ok=True)
        (ship_dir / "skills").mkdir(exist_ok=True)
        ship = FleetShip(name=name, path=ship_dir)
        log.info(f"Created new ship: {name}")
        return ship

    def list_ships(self) -> list[FleetShip]:
        """List all ships in the fleet."""
        ships = []
        active = self.get_active()
        for d in sorted(self.fleet_dir.iterdir()):
            if d.is_dir():
                ships.append(FleetShip(
                    name=d.name, path=d, active=(d.name == active),
                ))
        return ships

    def switch_ship(self, name: str) -> None:
        """Switch active ship."""
        ship_dir = self.fleet_dir / name
        if not ship_dir.exists():
            raise ValueError(f"Ship not found: {name}")
        self._active_file.write_text(name, encoding="utf-8")
        log.info(f"Switched to ship: {name}")

    def get_active(self) -> str | None:
        """Get name of currently active ship."""
        if self._active_file.exists():
            return self._active_file.read_text(encoding="utf-8").strip()
        return None
