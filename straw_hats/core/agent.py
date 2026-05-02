"""Base agent class — all crew members inherit from this."""
from __future__ import annotations
from abc import ABC, abstractmethod
from enum import Enum
from datetime import datetime
from typing import AsyncIterator
from pydantic import BaseModel, Field
from straw_hats.core.logging import get_logger
from straw_hats.providers.base import BaseProvider, Message, CompletionRequest, CompletionChunk


class AgentRole(str, Enum):
    """All possible crew roles on The Ship."""
    CAPTAIN = "Captain"
    NAVIGATOR = "Navigator"
    BOSUN = "Bosun"
    ENGINEER = "Engineer"
    CARPENTER = "Carpenter"
    RIGGER = "Rigger"
    CLOUD = "Cloud"
    POWDER_MONKEY = "Powder_Monkey"
    ARTIFICER = "Artificer"
    CARTOGRAPHER = "Cartographer"
    ALCHEMIST = "Alchemist"
    SURGEON = "Surgeon"
    GUNNER = "Gunner"
    QUARTERMASTER = "Quartermaster"
    SCRIBE = "Scribe"
    PURSER = "Purser"
    ARTISAN = "Artisan"
    LOOKOUT = "Lookout"
    LIAISON = "Liaison"


class AgentStatus(str, Enum):
    """Current state of an agent."""
    IDLE = "idle"
    THINKING = "thinking"
    WORKING = "working"
    BLOCKED = "blocked"
    SHORE_LEAVE = "shore_leave"
    OFFLINE = "offline"


# Emoji map for display
AGENT_EMOJIS: dict[AgentRole, str] = {
    AgentRole.CAPTAIN: "🎖",
    AgentRole.NAVIGATOR: "🗺",
    AgentRole.BOSUN: "⚓",
    AgentRole.ENGINEER: "⚙",
    AgentRole.CARPENTER: "🔧",
    AgentRole.RIGGER: "🐳",
    AgentRole.CLOUD: "☁",
    AgentRole.POWDER_MONKEY: "🔐",
    AgentRole.ARTIFICER: "🤖",
    AgentRole.CARTOGRAPHER: "📊",
    AgentRole.ALCHEMIST: "🧬",
    AgentRole.SURGEON: "🔬",
    AgentRole.GUNNER: "💥",
    AgentRole.QUARTERMASTER: "📋",
    AgentRole.SCRIBE: "🗒",
    AgentRole.PURSER: "📦",
    AgentRole.ARTISAN: "🎨",
    AgentRole.LOOKOUT: "🌐",
    AgentRole.LIAISON: "🔗",
}


class AgentConfig(BaseModel):
    """Configuration for a single agent instance."""
    role: AgentRole
    model: str
    trust_level: int = 3          # 1-5
    context_scope: list[str] = Field(default_factory=lambda: ["**"])  # glob patterns
    soul_file: str | None = None  # path to SOUL.md personality override
    temperature: float = 0.7


class AgentContext(BaseModel):
    """Everything an agent needs to know to act on a task."""
    task: str
    project_name: str = ""
    file_contents: dict[str, str] = Field(default_factory=dict)  # path -> content
    team_memory: str = ""
    agent_memory: str = ""
    user_memory: str = ""
    constitution: str = ""
    bounty_context: str = ""


class AgentResponse(BaseModel):
    """Structured response from an agent after acting on a task."""
    content: str
    agent_role: AgentRole
    tool_calls: list[dict] = Field(default_factory=list)
    mutiny_flag: dict | None = None   # Populated if agent disagrees
    sos_flag: bool = False            # True if agent is stuck
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class BaseAgent(ABC):
    """Abstract base class for all crew members.
    
    Every agent on The Ship inherits from this. It defines:
    - How to think (stream LLM responses)
    - How to act (complete a task)
    - What system prompt to use (unique per role)
    """

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        self.config = config
        self.role = config.role
        self.provider = provider
        self.status = AgentStatus.IDLE
        self.logger = get_logger(f"straw_hats.agents.{config.role.value.lower()}")

    async def think(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        tools: list[dict] | None = None,
    ) -> AsyncIterator[CompletionChunk]:
        """Stream LLM response for given messages.
        
        Args:
            messages: Conversation history.
            system_prompt: Override system prompt (uses get_system_prompt() if None).
            tools: Available tool definitions in OpenAI function format.
        """
        self.status = AgentStatus.THINKING
        prompt = system_prompt or self.get_system_prompt()
        full_messages = [Message(role="system", content=prompt)] + messages

        request = CompletionRequest(
            model=self.config.model,
            messages=full_messages,
            temperature=self.config.temperature,
            stream=True,
            tools=tools,
        )
        try:
            async for chunk in self.provider.complete(request):
                yield chunk
        finally:
            self.status = AgentStatus.IDLE

    async def act(self, task: str, context: AgentContext) -> AgentResponse:
        """Complete a task and return structured response.
        
        This is the main entry point. Builds messages from context,
        calls think(), collects full response.
        """
        self.status = AgentStatus.WORKING
        self.logger.info(f"Acting on task: {task[:80]}...")

        messages = [Message(role="user", content=self._build_prompt(task, context))]
        full_response = ""
        async for chunk in self.think(messages):
            full_response += chunk.delta

        self.status = AgentStatus.IDLE
        return AgentResponse(content=full_response, agent_role=self.role)

    def _build_prompt(self, task: str, context: AgentContext) -> str:
        """Build the user prompt from task + context."""
        parts = [f"## Task\n{task}"]
        if context.team_memory:
            parts.append(f"## Team Memory\n{context.team_memory}")
        if context.agent_memory:
            parts.append(f"## Your Memory\n{context.agent_memory}")
        if context.constitution:
            parts.append(f"## Team Constitution\n{context.constitution}")
        if context.file_contents:
            files_str = "\n\n".join(
                f"### {path}\n```\n{content}\n```"
                for path, content in context.file_contents.items()
            )
            parts.append(f"## Relevant Files\n{files_str}")
        return "\n\n".join(parts)

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return this agent's system prompt. Each role defines its own."""
        ...

    @property
    def display_name(self) -> str:
        """e.g. '⚓ Bosun'"""
        return f"{self.emoji} {self.role.value}"

    @property
    def emoji(self) -> str:
        return AGENT_EMOJIS.get(self.role, "🏴")
