"""Channels package — messaging layer for The Ship."""
from straw_hats.channels.base import (
    Attachment,
    BaseChannel,
    IncomingMessage,
    OutgoingMessage,
)

__all__ = [
    "Attachment",
    "BaseChannel",
    "IncomingMessage",
    "OutgoingMessage",
]
