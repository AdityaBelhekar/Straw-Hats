"""Base tool abstraction."""
from __future__ import annotations
from abc import ABC, abstractmethod
from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    success: bool
    output: str
    error: str | None = None
    metadata: dict = Field(default_factory=dict)


class BaseTool(ABC):
    name: str
    description: str
    parameters: dict  # JSON Schema for tool arguments

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult: ...

    def to_openai_function(self) -> dict:
        """Convert to OpenAI function-calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
