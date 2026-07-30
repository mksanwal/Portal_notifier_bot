from __future__ import annotations

import argparse
import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .config import Settings
from .database import NoticeStore
from .notifier import TelegramNotifier
from .portal import PlacementPortal
from .service import PlacementNotificationService
from .summarizer import GeminiSummarizer


async def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor a placement portal and post alerts to Telegram.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Check once and exit")
    mode.add_argument(
        "--baseline",
        action="store_true",
        help="Mark currently visible notices as handled without sending Telegram alerts",
    )
    args = parser.parse_args()
    settings = Settings.from_env()
    store = NoticeStore(settings.database_path)
    try:
        async with PlacementPortal(settings) as portal:
            service = PlacementNotificationService(portal, store, GeminiSummarizer(settings), TelegramNotifier(settings))
            if args.baseline:
                count = await service.baseline_existing_notices()
                logging.info("Baseline complete; skipped %d existing notification(s).", count)
                return
            if args.once:
                count = await service.run_once()
                logging.info("Check complete; sent %d notification(s).", count)
                return
            scheduler = AsyncIOScheduler(timezone=settings.timezone)
            scheduler.add_job(service.run_once, "interval", seconds=settings.check_interval_seconds, max_instances=1, coalesce=True)
            scheduler.start()
            logging.info("Bot started; checking every %d seconds.", settings.check_interval_seconds)
            await service.run_once()
            await asyncio.Event().wait()
    finally:
        store.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())
