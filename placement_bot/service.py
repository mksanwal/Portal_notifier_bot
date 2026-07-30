from __future__ import annotations

import logging

from .database import NoticeStore
from .notifier import TelegramNotifier
from .portal import PlacementPortal
from .summarizer import GeminiSummarizer

logger = logging.getLogger(__name__)


class PlacementNotificationService:
    def __init__(self, portal: PlacementPortal, store: NoticeStore, summarizer: GeminiSummarizer, notifier: TelegramNotifier) -> None:
        self.portal = portal
        self.store = store
        self.summarizer = summarizer
        self.notifier = notifier

    async def run_once(self) -> int:
        notices = await self.portal.fetch_notices(self.store.contains)
        logger.info("Portal check found %d new notice(s).", len(notices))
        sent = 0
        for notice in reversed(notices):  # send oldest first when several are new
            if self.store.contains(notice.external_id):
                continue
            try:
                summary = self.summarizer.summarize(notice)
                if summary is None:
                    summary = "📌 Company-related placement notice. Open the portal link or attached documents for details."
            except Exception:
                # A free-tier quota can be exhausted during the first catch-up
                # run. Deliver the source text rather than losing the alert.
                logger.exception("AI summary unavailable; using source text: %s", notice.title)
                summary = (
                    "📝 Notice details (AI summary temporarily unavailable)\n"
                    f"{notice.content[:1_200]}"
                )
            if notice.attachments:
                names = ", ".join(attachment.name for attachment in notice.attachments)
                summary = f"{summary}\n\n📎 Attachments ({len(notice.attachments)}): {names}"
            try:
                await self.notifier.send(notice, summary)
                for attachment in notice.attachments:
                    try:
                        data = await self.portal.download_attachment(attachment)
                        if data is not None:
                            await self.notifier.send_document(attachment.name, data)
                    except Exception:
                        logger.exception("Could not forward attachment: %s", attachment.name)
                self.store.mark_processed(notice.external_id, notice.title, notice.url)
                logger.info("Sent notification: %s", notice.title)
                sent += 1
            except Exception:
                # Leave the notice unprocessed so a Telegram delivery failure
                # can be retried on the next poll.
                logger.exception("Could not deliver notification: %s", notice.title)
        logger.info("Portal check complete; sent %d new notification(s).", sent)
        return sent

    async def baseline_existing_notices(self) -> int:
        """Mark the current portal list as handled without sending Telegram alerts."""
        notices = await self.portal.fetch_notices(all_rows=True)
        for notice in notices:
            self.store.mark_processed(notice.external_id, notice.title, notice.url)
        logger.info("Baseline complete; marked %d existing notice(s) as handled.", len(notices))
        return len(notices)
