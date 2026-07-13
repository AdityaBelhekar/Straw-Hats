"""The Helm — Ship configuration (v0.2 schema).

The v0.2 config file is ``helm.yaml`` (see ``SHIP_PRD_V2.md`` §19). It replaces
the v0.1 ``crew.yaml`` and re-centers configuration around the harness:
providers, Captain/judge selection, routing, the Council engine, and the cost
engine. The messaging-channel blocks from v0.1 are gone.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel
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
    captain_model: str = "gpt-4o-mini"  # fallback model for the Captain


class CaptainConfig(BaseModel):
    """Who leads the ship. ``auto`` = highest-profiled model; ``pinned`` = fixed."""

    mode: Literal["auto", "pinned"] = "auto"
    pinned: str | None = None  # e.g. "claude-opus-4-8" when mode == "pinned"


class JudgeConfig(BaseModel):
    """Who writes the final synthesis in a Council. Defaults to the Captain."""

    mode: Literal["captain", "pinned"] = "captain"
    pinned: str | None = None


class RoutingConfig(BaseModel):
    """Captain routing + task-difficulty → model mapping."""

    auto_classify: bool = True          # Captain classifies quick / crew / council
    quick_model: str | None = None      # cheap model for the Quick Path
    difficulty_map: dict[str, str] = {}  # trivial|simple|moderate|hard|critical -> model


class CouncilConfig(BaseModel):
    """Council engine defaults (SHIP_PRD_V2 §8.7)."""

    auto_trigger: bool = True
    participants: Literal["all", "top_n", "under_cost", "manual"] = "top_n"
    top_n: int = 4
    anonymize_reports: bool = True
    debate_rounds: int = 1
    max_debate_rounds: int = 3           # ceiling incl. a verification round
    early_stop_on_consensus: bool = True
    anti_sycophancy: bool = True         # verify a sudden consensus isn't caving
    vote_weighting: Literal["equal", "capability"] = "capability"
    judge: str = "captain"              # "captain" | "<model-id>"
    show_debate_by_default: bool = False
    max_cost_per_council: float = 2.00  # hard USD cap


class CostConfig(BaseModel):
    """Cost & efficiency engine controls (SHIP_PRD_V2 §10.4)."""

    monthly_budget: float | None = 50.00   # soft ceiling with warnings
    per_council_cap: float = 2.00           # hard cap per council
    prefer_cheap_when_equal: bool = True
    free_first: bool = True                  # local/free models for trivial work
    show_estimates: bool = True


class MemoryConfig(BaseModel):
    enabled: bool = True
    agent_memory: bool = True
    team_memory: bool = True
    council_memory: bool = True
    vector_index: bool = True
    external_provider: str | None = None


class FogOfWarConfig(BaseModel):
    enabled: bool = True
    scopes: dict[str, list[str]] = {}  # role -> list of glob patterns


class ShoreLeaveConfig(BaseModel):
    enabled: bool = True
    max_tasks_per_agent: int = 3


class MutinyConfig(BaseModel):
    enabled: bool = True
    vote_threshold: float = 0.6


class SOSConfig(BaseModel):
    enabled: bool = True
    loop_threshold: int = 5


class DockerExecConfig(BaseModel):
    image: str = "python:3.11-slim"
    readonly_root: bool = True


class ExecutionConfig(BaseModel):
    backend: Literal["local", "docker"] = "local"
    docker: DockerExecConfig = DockerExecConfig()


class MCPServerConfig(BaseModel):
    """A Model Context Protocol server the harness can connect to (§14)."""

    name: str
    transport: Literal["stdio", "sse", "http"] = "stdio"
    command: str = ""            # for stdio: the executable, e.g. "npx"
    args: list[str] = []         # for stdio: command args
    url: str | None = None       # for sse/http transports
    enabled: bool = True


class MCPConfig(BaseModel):
    servers: list[MCPServerConfig] = []


class ToolsConfig(BaseModel):
    """Per-role tool permissions (§13).

    ``permissions`` maps a tool name → the agent roles allowed to use it.
    A tool absent from the map, or mapped to an empty list, is available to
    **all** roles (matching the registry's "None = all" default).
    """

    permissions: dict[str, list[str]] = {}


class SecurityConfig(BaseModel):
    memory_scanning: bool = True
    skill_vetting: bool = True
    inter_agent_validation: bool = True
    encrypted_keystore: bool = True
    bind_localhost: bool = True


class StrawHatsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STRAW_HATS_",
        env_nested_delimiter="__",
        env_file=".env",
        env_ignore_empty=True,
    )

    name: str = "The Ship"
    version: str = "0.2"
    theme: str = "skeleton"          # skeleton | dark | nautical | custom
    debug: bool = False
    base_dir: Path = Path.home() / ".straw_hats"

    providers: list[ProviderConfig] = []
    crew: CrewConfig = CrewConfig()
    captain: CaptainConfig = CaptainConfig()
    judge: JudgeConfig = JudgeConfig()
    routing: RoutingConfig = RoutingConfig()
    council: CouncilConfig = CouncilConfig()
    cost: CostConfig = CostConfig()
    memory: MemoryConfig = MemoryConfig()
    execution: ExecutionConfig = ExecutionConfig()
    security: SecurityConfig = SecurityConfig()
    tools: ToolsConfig = ToolsConfig()
    mcp: MCPConfig = MCPConfig()

    @property
    def ship_dir(self) -> Path:
        """Alias for base_dir — used by gateway and session store."""
        return self.base_dir

    @property
    def resolved_captain_model(self) -> str | None:
        """The model that should act as Captain.

        A pinned Captain wins; otherwise fall back to the crew default, then to
        the first model of the first enabled provider. Returns ``None`` when no
        model is configured at all.
        """
        if self.captain.mode == "pinned" and self.captain.pinned:
            return self.captain.pinned
        if self.crew.captain_model:
            return self.crew.captain_model
        for provider in self.providers:
            if provider.enabled and provider.models:
                return provider.models[0]
        return None


# Alias for backward compatibility with Phase 1 code
ShipSettings = StrawHatsSettings


def get_config_path() -> Path:
    """Path to the Helm config file (``helm.yaml`` in the ship directory)."""
    return Path.home() / ".straw_hats" / "helm.yaml"


def load_config() -> StrawHatsSettings:
    """Load settings from ``helm.yaml`` if present, else return defaults.

    Environment variables (``STRAW_HATS_*``) and the process ``.env`` still
    override file values, matching pydantic-settings precedence.
    """
    base_dir = Path.home() / ".straw_hats"
    base_dir.mkdir(parents=True, exist_ok=True)

    config_path = get_config_path()
    if config_path.exists():
        try:
            import yaml  # deferred — pyyaml is a runtime dependency

            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            if isinstance(data, dict):
                return StrawHatsSettings(**data)
        except Exception:  # noqa: BLE001 — bad config must not crash startup
            # Fall back to defaults; the caller/logging surfaces the problem.
            pass

    return StrawHatsSettings()


def save_config(settings: StrawHatsSettings, path: Path | None = None) -> None:
    """Serialize *settings* to ``helm.yaml`` (or *path*)."""
    import yaml

    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    data = settings.model_dump(mode="json", exclude={"base_dir"})
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
