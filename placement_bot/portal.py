from __future__ import annotations

import hashlib
import logging
from pathlib import PurePosixPath
from collections.abc import Callable
from urllib.parse import unquote, urljoin, urlparse

from playwright.async_api import BrowserContext, Locator, Page, TimeoutError as PlaywrightTimeoutError, async_playwright

from .config import Settings
from .models import Attachment, Notice

logger = logging.getLogger(__name__)


class PlacementPortal:
    """Configurable Playwright client for a portal with a login page and notice links."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    async def __aenter__(self) -> "PlacementPortal":
        self._playwright = await async_playwright().start()
        self.settings.browser_profile_path.mkdir(parents=True, exist_ok=True)
        self._context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.settings.browser_profile_path),
            headless=self.settings.headless,
        )
        self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()
        await self._login()
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._context:
            await self._context.close()
        if self._playwright:
            await self._playwright.stop()

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Portal is not connected")
        return self._page

    async def _login(self) -> None:
        await self.page.goto(self.settings.portal_url, wait_until="domcontentloaded")
        # A persisted profile means an already-signed-in Google account is normally
        # selected without entering a password on later runs.
        login_button = self.page.locator(self.settings.google_login_selector)
        if await login_button.count():
            await login_button.first.click()

        account_selector = self.settings.google_account_selector.format(email=self.settings.google_account_email)
        account = self.page.locator(account_selector)
        try:
            await account.first.wait_for(state="visible", timeout=10_000)
            await account.first.click()
        except PlaywrightTimeoutError:
            # The portal may already be authenticated, or Google may require a
            # user-completed password/MFA/consent step in the visible first run.
            pass

        # During the visible first run, OAuth can require password, MFA, or consent.
        # Background runs reuse the saved session, so they should not spend the
        # full interactive-login window waiting for a portal-specific selector.
        timeout_seconds = (
            self.settings.manual_login_timeout_seconds if not self.settings.headless else 10
        )
        try:
            await self.page.locator(self.settings.auth_success_selector).first.wait_for(
                state="visible",
                timeout=timeout_seconds * 1000,
            )
        except PlaywrightTimeoutError as exc:
            if self.settings.headless:
                return
            raise RuntimeError(
                "Login did not complete before the timeout. Check PORTAL_AUTH_SUCCESS_SELECTOR "
                "and increase MANUAL_LOGIN_TIMEOUT_SECONDS in .env if needed."
            ) from exc

    async def fetch_notices(
        self, is_processed: Callable[[str], bool] | None = None, *, all_rows: bool = False
    ) -> list[Notice]:
        """Open notice rows newest-first, optionally stopping at the known history."""
        # The portal does not push new rows into an already open browser page.
        # Reload on every scheduled poll so the top row reflects current notices.
        await self.page.reload(wait_until="domcontentloaded")
        await self.page.screenshot(path="debug.png", full_page=True)
        logger.info("Saved debug screenshot to debug.png")
        senders = self.page.locator(self.settings.notification_row_selector)
        try:
            # The portal is a client-rendered application: rows arrive after the
            # document itself has loaded, so do not count the list too early.
            await senders.first.wait_for(state="visible", timeout=10_000)
        except PlaywrightTimeoutError:
            logger.warning("No notification rows became visible within 10 seconds after refresh.")
            return []
        total = await senders.count()
        if not all_rows:
            total = min(total, self.settings.recent_rows_to_check)
        notices: list[Notice] = []
        for index in range(total):
            # Each sender lives inside the right-hand metadata column. Its
            # grandparent is the full clickable notification row (title + time).
            row = self.page.locator(self.settings.notification_row_selector).nth(index).locator("xpath=../..")
            row_text = (await row.inner_text()).strip()
            # The first line is the visible notification title. The remaining
            # lines are relative time and sender metadata from the list view.
            title = row_text.splitlines()[0].strip()
            if not title:
                continue
            try:
                await row.click()
                detail = self.page.locator(self.settings.notice_content_selector).first
                await detail.wait_for(state="visible", timeout=10_000)
                content = (await detail.inner_text()).strip()
                if content:
                    attachments = await self._extract_attachments(detail)
                    # Detail text is more stable than the list's "2 minutes ago"
                    # timestamp, preventing duplicate alerts on later polls.
                    external_id = hashlib.sha256(f"{title}\n{content}".encode()).hexdigest()
                    notice = Notice(external_id, title, self.page.url, content, attachments)
                    # Only a small newest-first window is checked each poll.
                    # This remains fast while allowing the portal to keep pinned
                    # or unchanged rows above a newly posted item.
                    if is_processed and is_processed(external_id):
                        continue
                    notices.append(notice)
            finally:
                # The portal uses a modal dialog; close it before opening the
                # next row so its overlay does not intercept clicks.
                await self.page.keyboard.press("Escape")
                try:
                    await self.page.locator(self.settings.notice_content_selector).first.wait_for(
                        state="hidden", timeout=3_000
                    )
                except PlaywrightTimeoutError:
                    pass
        return notices

    async def _extract_attachments(self, detail: Locator) -> tuple[Attachment, ...]:
        """Return attachment links listed inside the open notice dialog."""
        links = detail.locator(self.settings.attachment_selector)
        attachments: list[Attachment] = []
        seen: set[str] = set()
        for index in range(await links.count()):
            link = links.nth(index)
            href = await link.get_attribute("href")
            if not href:
                continue
            url = urljoin(self.page.url, href)
            if url in seen or not url.startswith(("http://", "https://")):
                continue
            seen.add(url)
            text = (await link.inner_text()).strip()
            filename = unquote(PurePosixPath(urlparse(url).path).name) or "placement-attachment"
            attachments.append(Attachment(name=text or filename, url=url))
        return tuple(attachments)

    async def download_attachment(self, attachment: Attachment) -> bytes | None:
        """Download an attachment with the authenticated browser session cookies."""
        response = await self.page.context.request.get(attachment.url)
        if not response.ok:
            logger.warning("Could not download attachment %s (HTTP %s)", attachment.name, response.status)
            return None
        data = await response.body()
        if len(data) > self.settings.max_attachment_size_mb * 1024 * 1024:
            logger.warning("Skipped oversized attachment %s", attachment.name)
            return None
        
        return data
