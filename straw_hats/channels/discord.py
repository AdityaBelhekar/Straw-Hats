"""Discord channel — bot interface with slash commands."""
from __future__ import annotations
from typing import Awaitable, Callable
from straw_hats.channels.base import BaseChannel, IncomingMessage, OutgoingMessage
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.channels.discord")

class DiscordChannel(BaseChannel):
    name = "discord"

    def __init__(self, token: str) -> None:
        self._token = token
        self._handler: Callable[[IncomingMessage], Awaitable[None]] | None = None
        self._client = None

    def set_handler(self, handler):
        self._handler = handler

    async def start(self) -> None:
        try:
            import discord
            from discord.ext import commands
            
            intents = discord.Intents.default()
            intents.message_content = True
            bot = commands.Bot(command_prefix="!", intents=intents)

            @bot.event
            async def on_message(message):
                if message.author.bot or not self._handler:
                    return
                is_dm = isinstance(message.channel, discord.DMChannel)
                # In servers, only respond to @mentions
                if not is_dm and bot.user not in message.mentions:
                    return
                content = message.clean_content
                msg = IncomingMessage(
                    channel="discord", user_id=str(message.author.id),
                    content=content, is_group=not is_dm,
                    group_id=str(message.guild.id) if message.guild else None,
                )
                await self._handler(msg)

            self._client = bot
            log.info("Discord channel starting...")
            await bot.start(self._token)
        except Exception as e:
            log.error(f"Discord channel failed: {e}")

    async def stop(self) -> None:
        if self._client:
            await self._client.close()

    async def send(self, message: OutgoingMessage) -> None:
        if not self._client:
            return
        user = await self._client.fetch_user(int(message.user_id))
        # Split at 2000 chars
        content = message.content
        for i in range(0, len(content), 1900):
            await user.send(content[i:i+1900])
