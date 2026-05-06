"""Tests for Phase 4.1 — Tool Registry & Permission System."""
import asyncio
import pytest
from straw_hats.tools.base import BaseTool, ToolResult
from straw_hats.tools.registry import ToolRegistry, ToolPermission
from straw_hats.core.agent import AgentRole, AgentConfig


class DummyTool(BaseTool):
    name = "dummy"
    description = "A dummy tool for testing."
    parameters = {
        "type": "object",
        "properties": {"input": {"type": "string"}},
        "required": ["input"],
    }

    async def execute(self, **kwargs) -> ToolResult:
        return ToolResult(success=True, output=f"Got: {kwargs.get('input', '')}")


class MockAgent:
    """Minimal mock matching the interface ToolRegistry expects."""
    def __init__(self, role: AgentRole, trust_level: int = 3):
        self.role = role
        self.config = AgentConfig(role=role, model="test", trust_level=trust_level)


def test_to_openai_function():
    tool = DummyTool()
    fn = tool.to_openai_function()
    assert fn["type"] == "function"
    assert fn["function"]["name"] == "dummy"
    assert "properties" in fn["function"]["parameters"]


def test_registry_register_and_get():
    reg = ToolRegistry()
    tool = DummyTool()
    reg.register(tool)
    assert reg.get_tool("dummy") is tool
    assert reg.get_tool("nonexistent") is None
    assert "dummy" in reg.list_tools()


def test_permission_trust_level():
    reg = ToolRegistry()
    tool = DummyTool()
    reg.register(tool, ToolPermission(tool_name="dummy", min_trust_level=4))

    low_trust = MockAgent(AgentRole.CARPENTER, trust_level=2)
    high_trust = MockAgent(AgentRole.CAPTAIN, trust_level=5)

    assert reg.get_tools_for_agent(low_trust) == []
    assert reg.get_tools_for_agent(high_trust) == [tool]


def test_permission_role_filter():
    reg = ToolRegistry()
    tool = DummyTool()
    reg.register(tool, ToolPermission(
        tool_name="dummy", allowed_roles=[AgentRole.BOSUN, AgentRole.RIGGER]
    ))

    bosun = MockAgent(AgentRole.BOSUN)
    engineer = MockAgent(AgentRole.ENGINEER)

    assert reg.get_tools_for_agent(bosun) == [tool]
    assert reg.get_tools_for_agent(engineer) == []


def test_execute():
    tool = DummyTool()
    result = asyncio.run(tool.execute(input="hello"))
    assert result.success is True
    assert "hello" in result.output
