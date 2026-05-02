from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProviderConfig(BaseModel):
    name: str
    enabled: bool = True
    models: list[str] = []
    api_key: str | None = None
    endpoint: str | None = None


class CrewRoleConfig(BaseModel):
    role: str
    enabled: bool = True


class CrewConfig(BaseModel):
    mode: Literal["captain_decides", "preset", "custom", "solo"] = "captain_decides"
    roles: dict[str, str] = {}  # role_name -> model_name
    captain_model: str = "gpt-4o-mini"  # default model for the Captain


class ChannelConfig(BaseModel):
    type: str  # telegram | discord | slack | cli
    enabled: bool = True
    sos: bool = False


class MemoryConfig(BaseModel):
    enabled: bool = True
    external_provider: str | None = None


class FogOfWarConfig(BaseModel):
    enabled: bool = True
    scopes: dict[str, list[str]] = {}  # role -> list of glob patterns


class ShoreLeaveConfig(BaseModel):
    enabled: bool = True
    notify_channel: str | None = None


class MutinyConfig(BaseModel):
    enabled: bool = True
    vote_threshold: float = 0.6


class SOSConfig(BaseModel):
    enabled: bool = True
    loop_threshold: int = 5


class SecurityConfig(BaseModel):
    memory_scanning: bool = True
    bind_localhost: bool = True


class StrawHatsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STRAW_HATS_",
        env_nested_delimiter="__",
        env_file=".env",
        env_ignore_empty=True,
    )

    name: str = "The Ship"
    debug: bool = False
    base_dir: Path = Path.home() / ".straw_hats"

    crew: CrewConfig = CrewConfig()
    memory: MemoryConfig = MemoryConfig()
    security: SecurityConfig = SecurityConfig()
    channels: list[ChannelConfig] = []
    providers: list[ProviderConfig] = []

    @property
    def ship_dir(self) -> Path:
        """Alias for base_dir — used by gateway and session store."""
        return self.base_dir


# Alias for backward compatibility with Phase 1 code
ShipSettings = StrawHatsSettings


def get_config_path() -> Path:
    return Path.home() / ".straw_hats" / "crew.yaml"


def load_config() -> StrawHatsSettings:
    base_dir = Path.home() / ".straw_hats"
    base_dir.mkdir(parents=True, exist_ok=True)

    # In full implementation, we'd parse YAML and pass kwargs here or use a custom settings source
    return StrawHatsSettings()


def save_config(settings: StrawHatsSettings, path: Path) -> None:
    # Requires pyyaml or similar to dump to valid YAML
    pass
