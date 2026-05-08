"""Tests for Phase 6 — The Radio (Channel System).

Covers:
- IncomingMessage / OutgoingMessage / Attachment models
- CLIChannel: set_handler, stop, send
- MessageRouter: default captain, @mention routing, channel-map routing, edge cases
- TelegramChannel: graceful import failure
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Awaitable, Callable
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from straw_hats.channels.base import (
    Attachment,
    IncomingMessage,
    OutgoingMessage,
)
from straw_hats.channels.cli import CLIChannel, SPECIAL_COMMANDS
from straw_hats.channels.telegram import TelegramChannel
from straw_hats.core.agent import AgentRole
from straw_hats.core.router import MessageRouter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_message(
    content: str = "hello",
    channel: str = "cli",
    user_id: str = "user1",
    is_group: bool = False,
    group_id: str | None = None,
) -> IncomingMessage:
    return IncomingMessage(
        channel=channel,
        user_id=user_id,
        content=content,
        is_group=is_group,
        group_id=group_id,
    )


# ---------------------------------------------------------------------------
# 6.1 — Base models
# ---------------------------------------------------------------------------

class TestBaseModels:
    def test_incoming_message_defaults(self) -> None:
        """IncomingMessage sets sensible defaults and auto-timestamps."""
        msg = IncomingMessage(channel="cli", user_id="u1", content="hi")
        assert msg.channel == "cli"
        assert msg.user_id == "u1"
        assert msg.content == "hi"
        assert msg.attachments == []
        assert msg.is_group is False
        assert msg.group_id is None
        assert msg.reply_to is None
        assert isinstance(msg.timestamp, datetime)

    def test_outgoing_message_defaults(self) -> None:
        """OutgoingMessage has stream=True by default."""
        out = OutgoingMessage(channel="cli", user_id="u1", content="response")
        assert out.stream is True
        assert out.reply_to is None

    def test_attachment_model(self) -> None:
        """Attachment stores type and optional URL / path."""
        att = Attachment(type="image", url="https://example.com/img.png")
        assert att.type == "image"
        assert att.url == "https://example.com/img.png"
        assert att.path is None
        assert att.mime_type is None

    def test_incoming_message_with_attachment(self) -> None:
        """IncomingMessage accepts attachments list."""
        att = Attachment(type="file", path="/tmp/doc.pdf", mime_type="application/pdf")
        msg = IncomingMessage(
            channel="telegram", user_id="123", content="see attached", attachments=[att]
        )
        assert len(msg.attachments) == 1
        assert msg.attachments[0].mime_type == "application/pdf"


# ---------------------------------------------------------------------------
# 6.2 — CLIChannel
# ---------------------------------------------------------------------------

class TestCLIChannel:
    def test_set_handler_stores_handler(self) -> None:
        """set_handler stores the callable correctly."""
        channel = CLIChannel()
        handler = AsyncMock()
        channel.set_handler(handler)
        assert channel._handler is handler

    @pytest.mark.asyncio
    async def test_stop_clears_running_flag(self) -> None:
        """stop() sets _running to False."""
        channel = CLIChannel()
        channel._running = True
        await channel.stop()
        assert channel._running is False

    @pytest.mark.asyncio
    async def test_send_outputs_to_console(self) -> None:
        """send() calls console.print with the message content."""
        channel = CLIChannel()
        out = OutgoingMessage(channel="cli", user_id="local", content="Ahoy!")

        with patch("straw_hats.channels.cli.console") as mock_console:
            await channel.send(out)
            mock_console.print.assert_called_once()
            call_args = mock_console.print.call_args[0][0]
            assert "Ahoy!" in call_args

    @pytest.mark.asyncio
    async def test_handle_slash_quit_stops_channel(self) -> None:
        """/quit slash command sets _running = False."""
        channel = CLIChannel()
        channel._running = True
        with patch("straw_hats.channels.cli.console"):
            await channel._handle_slash("/quit")
        assert channel._running is False

    @pytest.mark.asyncio
    async def test_handle_slash_help_lists_commands(self) -> None:
        """/help lists all special commands."""
        channel = CLIChannel()
        with patch("straw_hats.channels.cli.console") as mock_console:
            await channel._handle_slash("/help")
        # Should have printed at least one line per SPECIAL_COMMANDS entry
        assert mock_console.print.call_count >= len(SPECIAL_COMMANDS)

    @pytest.mark.asyncio
    async def test_handle_slash_unknown_prints_notice(self) -> None:
        """Unknown slash command prints a 'not yet implemented' notice."""
        channel = CLIChannel()
        with patch("straw_hats.channels.cli.console") as mock_console:
            await channel._handle_slash("/parley navigator")
        output = str(mock_console.print.call_args)
        assert "not yet implemented" in output.lower() or "not" in output.lower()


# ---------------------------------------------------------------------------
# 6.4 — MessageRouter
# ---------------------------------------------------------------------------

class TestMessageRouter:
    def test_defaults_to_captain(self) -> None:
        """No mention and no channel map → Captain."""
        router = MessageRouter()
        msg = make_message("build me an API")
        assert router.route(msg) == AgentRole.CAPTAIN

    def test_at_mention_routes_to_correct_role(self) -> None:
        """@bosun mention routes to BOSUN."""
        router = MessageRouter()
        msg = make_message("@bosun review this code")
        assert router.route(msg) == AgentRole.BOSUN

    def test_at_mention_case_insensitive(self) -> None:
        """@Bosun and @BOSUN both resolve to BOSUN."""
        router = MessageRouter()
        assert router.route(make_message("@Bosun check this")) == AgentRole.BOSUN
        assert router.route(make_message("@BOSUN check this")) == AgentRole.BOSUN

    def test_at_mention_navigator(self) -> None:
        """@navigator mention routes to NAVIGATOR."""
        router = MessageRouter()
        msg = make_message("@navigator design the schema")
        assert router.route(msg) == AgentRole.NAVIGATOR

    def test_at_mention_surgeon(self) -> None:
        """@surgeon mention routes to SURGEON."""
        router = MessageRouter()
        msg = make_message("@surgeon write tests")
        assert router.route(msg) == AgentRole.SURGEON

    def test_unknown_mention_falls_back_to_captain(self) -> None:
        """@nobody is not a valid role → Captain."""
        router = MessageRouter()
        msg = make_message("@nobody do something")
        assert router.route(msg) == AgentRole.CAPTAIN

    def test_channel_map_single_agent(self) -> None:
        """Channel configured to route to single agent routes there."""
        router = MessageRouter(channel_agent_map={"slack": ["Purser"]})
        msg = make_message("update the timeline", channel="slack")
        assert router.route(msg) == AgentRole.PURSER

    def test_channel_map_multi_agent_falls_back_to_captain(self) -> None:
        """Channel map with multiple agents does NOT auto-route → Captain."""
        router = MessageRouter(channel_agent_map={"discord": ["Bosun", "Surgeon"]})
        msg = make_message("build something", channel="discord")
        assert router.route(msg) == AgentRole.CAPTAIN

    def test_mention_takes_priority_over_channel_map(self) -> None:
        """@mention beats channel-specific routing."""
        router = MessageRouter(channel_agent_map={"telegram": ["Purser"]})
        msg = make_message("@bosun review this", channel="telegram")
        assert router.route(msg) == AgentRole.BOSUN


# ---------------------------------------------------------------------------
# 6.3 — TelegramChannel
# ---------------------------------------------------------------------------

class TestTelegramChannel:
    @pytest.mark.asyncio
    async def test_start_graceful_when_library_missing(self) -> None:
        """TelegramChannel.start() does not raise if python-telegram-bot is absent."""
        channel = TelegramChannel(token="fake-token")
        channel.set_handler(AsyncMock())

        with patch.dict("sys.modules", {"telegram": None, "telegram.ext": None}):
            # Should complete without raising
            await channel.start()

        # _app should still be None (failed to initialize)
        assert channel._app is None

    @pytest.mark.asyncio
    async def test_stop_noop_when_not_started(self) -> None:
        """stop() is safe to call even if start() was never called."""
        channel = TelegramChannel(token="fake-token")
        # Must not raise
        await channel.stop()

    @pytest.mark.asyncio
    async def test_send_noop_when_not_started(self) -> None:
        """send() logs a warning but does not raise when _app is None."""
        channel = TelegramChannel(token="fake-token")
        out = OutgoingMessage(channel="telegram", user_id="123", content="hello")
        # Must not raise
        await channel.send(out)

    def test_set_handler_stores_handler(self) -> None:
        """set_handler stores the callable."""
        channel = TelegramChannel(token="fake")
        handler = AsyncMock()
        channel.set_handler(handler)
        assert channel._handler is handler
