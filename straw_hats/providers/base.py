"""Base provider abstraction and message data models."""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import AsyncIterator, Literal
from pydantic import BaseModel


class Message(BaseModel):
    """A single message in a conversation."""
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    name: str | None = None
    tool_call_id: str | None = None


class CompletionRequest(BaseModel):
    """Request to an LLM provider."""
    model: str
    messages: list[Message]
    temperature: float = 0.7
    max_tokens: int | None = None
    stream: bool = True
    tools: list[dict] | None = None  # OpenAI function-calling format


class CompletionChunk(BaseModel):
    """A single streamed chunk from an LLM."""
    delta: str  # text fragment
    finish_reason: str | None = None
    tool_calls: list[dict] | None = None


class BaseProvider(ABC):
    """Abstract LLM provider. All providers implement this."""
    @abstractmethod
    async def complete(self, request: CompletionRequest) -> AsyncIterator[CompletionChunk]: ...

    @abstractmethod
    async def test_connection(self) -> bool: ...

    @abstractmethod
    def list_models(self) -> list[str]: ...
