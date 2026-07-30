from __future__ import annotations

from html import escape
from io import BytesIO

from telegram import Bot, InputFile

from .config import Settings
from .models import Notice


class TelegramNotifier:
    def __init__(self, settings: Settings) -> None:
        self.bot = Bot(token=settings.telegram_bot_token)
        self.chat_id = settings.telegram_chat_id

    async def send(self, notice: Notice, summary: str) -> None:
        message = (
            "🚨 <b>New Placement Notification</b>\n\n"
            f"<b>{escape(notice.title)}</b>\n\n{escape(summary)}\n\n"
            f"🔗 <a href=\"{escape(notice.url, quote=True)}\">Open notice in placement portal</a>"
        )
        await self.bot.send_message(chat_id=self.chat_id, text=message, parse_mode="HTML", disable_web_page_preview=True)

    async def send_document(self, filename: str, content: bytes) -> None:
        await self.bot.send_document(
            chat_id=self.chat_id,
            document=InputFile(BytesIO(content), filename=filename),
        )
