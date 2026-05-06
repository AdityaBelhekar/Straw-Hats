"""Tool registry with trust-level permission enforcement."""
from __future__ import annotations
from pydantic import BaseModel
from straw_hats.core.agent import AgentRole, BaseAgent
from straw_hats.tools.base import BaseTool
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.tools.registry")


class ToolPermission(BaseModel):
    tool_name: str
    min_trust_level: int = 1
    allowed_roles: list[AgentRole] | None = None  # None = all with sufficient trust


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}
        self._permissions: dict[str, ToolPermission] = {}

    def register(self, tool: BaseTool, permission: ToolPermission | None = None) -> None:
        self._tools[tool.name] = tool
        self._permissions[tool.name] = permission or ToolPermission(tool_name=tool.name)
        log.info(f"Registered tool: {tool.name}")

    def get_tools_for_agent(self, agent: BaseAgent) -> list[BaseTool]:
        """Return tools this agent is allowed to use based on trust + role."""
        result = []
        for name, tool in self._tools.items():
            perm = self._permissions[name]
            if agent.config.trust_level < perm.min_trust_level:
                continue
            if perm.allowed_roles and agent.role not in perm.allowed_roles:
                continue
            result.append(tool)
        return result

    def get_tool(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """Return names of all registered tools."""
        return list(self._tools.keys())
