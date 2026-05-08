"""Base channel abstraction — all messaging channels implement this."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Awaitable, Callable

from pydantic import BaseModel, Field


class Attachment(BaseModel):
    """A file, image, voice note, or video attached to a message."""

    type: str  # "image" | "file" | "voice" | "video"
    url: str | None = None
    path: str | None = None
    mime_type: str | None = None


class IncomingMessage(BaseModel):
    """Normalized inbound message from any channel.

    All channels convert their native message format to this model before
    handing off to the router and gateway.
    """

    channel: str                                        # "cli" | "telegram" | "discord" …
    user_id: str                                        # Platform-native user identifier
    content: str                                        # Raw text content
    attachments: list[Attachment] = Field(default_factory=list)
    is_group: bool = False                              # True for group chats
    group_id: str | None = None                         # Group/channel ID (if is_group)
    reply_to: str | None = None                         # Message ID being replied to
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class OutgoingMessage(BaseModel):
    """Normalized outbound message to be sent via a channel.

    The gateway constructs these after the agent responds; each channel
    converts this to its own native send format.
    """

    channel: str
    user_id: str
    content: str
    reply_to: str | None = None   # Platform message ID to reply to (optional)
    stream: bool = True            # Whether the content was streamed (informational)


class BaseChannel(ABC):
    """Abstract base for all messaging channels.

    Implement this for every platform (CLI, Telegram, Discord, Slack, etc.).

    Lifecycle::

        channel.set_handler(gateway.handle_incoming)
        await channel.start()   # blocks or runs background task
        …
        await channel.stop()
    """

    name: str  # Unique channel identifier, e.g. "cli", "telegram"

    @abstractmethod
    async def start(self) -> None:
        """Start the channel — begin accepting/listening for messages."""
        ...

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully stop the channel."""
        ...

    @abstractmethod
    async def send(self, message: OutgoingMessage) -> None:
        """Deliver a response message through this channel."""
        ...

    @abstractmethod
    def set_handler(
        self,
        handler: Callable[[IncomingMessage], Awaitable[None]],
    ) -> None:
        """Register the callback that receives every inbound message.

        The handler is typically ``gateway.handle_incoming``.
        """
        ...
