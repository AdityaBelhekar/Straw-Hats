"""Slack channel — bot interface for Slack via Socket Mode."""
from __future__ import annotations
from typing import Awaitable, Callable
from straw_hats.channels.base import BaseChannel, IncomingMessage, OutgoingMessage
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.channels.slack")

class SlackChannel(BaseChannel):
    name = "slack"

    def __init__(self, bot_token: str, app_token: str) -> None:
        self._bot_token = bot_token
        self._app_token = app_token
        self._handler: Callable[[IncomingMessage], Awaitable[None]] | None = None
        self._app = None
        self._handler_task = None

    def set_handler(self, handler):
        self._handler = handler

    async def start(self) -> None:
        try:
            from slack_bolt.async_app import AsyncApp
            from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
            import asyncio

            self._app = AsyncApp(token=self._bot_token)

            @self._app.event("message")
            async def handle_message_events(body, logger):
                if not self._handler:
                    return
                event = body.get("event", {})
                if event.get("bot_id"):
                    return
                
                channel_type = event.get("channel_type", "")
                is_group = channel_type != "im"

                # In channels, we only respond to mentions (handled by app_mention event)
                # DMs go here directly.
                if is_group:
                    return

                msg = IncomingMessage(
                    channel="slack",
                    user_id=event.get("user", ""),
                    content=event.get("text", ""),
                    is_group=False,
                    group_id=None,
                )
                await self._handler(msg)

            @self._app.event("app_mention")
            async def handle_app_mentions(body, logger):
                if not self._handler:
                    return
                event = body.get("event", {})
                msg = IncomingMessage(
                    channel="slack",
                    user_id=event.get("user", ""),
                    content=event.get("text", ""),
                    is_group=True,
                    group_id=event.get("channel", ""),
                )
                await self._handler(msg)

            handler = AsyncSocketModeHandler(self._app, self._app_token)
            log.info("Slack channel starting via Socket Mode...")
            self._handler_task = asyncio.create_task(handler.start_async())
            
        except Exception as e:
            log.error(f"Slack channel failed: {e}")

    async def stop(self) -> None:
        if self._handler_task:
            self._handler_task.cancel()
            try:
                import asyncio
                await asyncio.wait([self._handler_task])
            except:
                pass

    async def send(self, message: OutgoingMessage) -> None:
        if not self._app:
            return
        
        target = message.group_id if message.group_id and message.is_group else message.user_id
        content = message.content

        # Slack has text limit 40k chars, but realistically we might chunk like Discord or send as blocks.
        # Sending as plain text for now, blocks can be generated above this layer.
        await self._app.client.chat_postMessage(
            channel=target,
            text=content
        )
