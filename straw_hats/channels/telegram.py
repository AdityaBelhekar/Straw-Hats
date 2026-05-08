"""Telegram channel — bot interface for The Ship.

Requires the optional ``telegram`` dependency group::

    pip install straw_hats[telegram]

Without it the class imports cleanly but ``start()`` will log an error and
return without crashing the rest of the gateway.
"""
from __future__ import annotations

from typing import Awaitable, Callable

from straw_hats.channels.base import BaseChannel, IncomingMessage, OutgoingMessage
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.channels.telegram")

# Maximum characters Telegram allows in a single message
_TELEGRAM_MAX_CHARS = 4000


class TelegramChannel(BaseChannel):
    """Telegram bot channel.

    Supports:
    - Private DMs — all messages routed
    - Group chats — only messages that @mention the bot are routed
    - ``/start`` command — sends a welcome message
    - Long responses — split into ≤4000-char chunks automatically

    Lifecycle::

        channel = TelegramChannel(token=settings.telegram_token)
        channel.set_handler(gateway.handle_incoming)
        await channel.start()   # begins long-polling in background
        …
        await channel.stop()
    """

    name = "telegram"

    def __init__(self, token: str) -> None:
        self._token = token
        self._handler: Callable[[IncomingMessage], Awaitable[None]] | None = None
        self._app = None  # telegram.ext.Application — set during start()

    # ------------------------------------------------------------------
    # BaseChannel interface
    # ------------------------------------------------------------------

    def set_handler(
        self, handler: Callable[[IncomingMessage], Awaitable[None]]
    ) -> None:
        """Register the inbound message handler (typically Gateway.handle_incoming)."""
        self._handler = handler

    async def start(self) -> None:
        """Start the Telegram bot and begin polling for updates.

        Gracefully degrades if ``python-telegram-bot`` is not installed —
        logs an error and returns without raising so the rest of the gateway
        can still function.
        """
        try:
            from telegram.ext import (  # type: ignore[import-not-found]
                ApplicationBuilder,
                CommandHandler,
                MessageHandler,
                filters,
            )
        except ImportError:
            log.error(
                "Telegram channel requires 'python-telegram-bot'. "
                "Install it with: pip install 'straw_hats[telegram]'"
            )
            return

        try:
            self._app = ApplicationBuilder().token(self._token).build()

            async def handle_text(update, context) -> None:  # type: ignore[no-untyped-def]
                """Route plain text messages to the gateway handler."""
                if not update.message or not self._handler:
                    return

                text: str = update.message.text or ""
                chat_type: str = update.effective_chat.type  # "private" | "group" | …
                is_group = chat_type != "private"

                # In group chats only respond when @mentioned
                if is_group and f"@{context.bot.username}" not in text:
                    return

                msg = IncomingMessage(
                    channel="telegram",
                    user_id=str(update.effective_user.id),
                    content=text,
                    is_group=is_group,
                    group_id=(
                        str(update.effective_chat.id) if is_group else None
                    ),
                )
                await self._handler(msg)

            async def handle_start(update, context) -> None:  # type: ignore[no-untyped-def]
                """Respond to /start with a pirate welcome."""
                await update.message.reply_text(
                    "☠ The Ship is ready.\nSend me a mission, Captain."
                )

            self._app.add_handler(CommandHandler("start", handle_start))
            self._app.add_handler(
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
            )

            log.info("Telegram channel starting (long-polling)…")
            await self._app.initialize()
            await self._app.start()
            await self._app.updater.start_polling()
            log.info("Telegram channel started ✅")

        except Exception as e:
            log.error(f"Telegram channel failed to start: {e}")

    async def stop(self) -> None:
        """Gracefully shut down the Telegram bot."""
        if self._app is None:
            return
        try:
            await self._app.updater.stop()
            await self._app.stop()
            await self._app.shutdown()
            log.info("Telegram channel stopped")
        except Exception as e:
            log.warning(f"Error during Telegram shutdown: {e}")

    async def send(self, message: OutgoingMessage) -> None:
        """Send a response to the user via Telegram.

        Splits responses exceeding ``_TELEGRAM_MAX_CHARS`` into multiple
        messages to respect Telegram's API limit.
        """
        if self._app is None:
            log.warning("Telegram send() called but channel is not running")
            return

        content = message.content
        chunks = [
            content[i : i + _TELEGRAM_MAX_CHARS]
            for i in range(0, len(content), _TELEGRAM_MAX_CHARS)
        ]

        for chunk in chunks:
            try:
                await self._app.bot.send_message(
                    chat_id=int(message.user_id),
                    text=chunk,
                    parse_mode="Markdown",
                )
            except Exception as e:
                log.error(f"Telegram send error: {e}")
