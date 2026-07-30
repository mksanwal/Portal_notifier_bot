from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or value.startswith("your_") or value == "123456:replace_me":
        raise ValueError(f"{name} is required. Set it in your .env file.")
    return value


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    portal_url: str
    google_account_email: str
    google_login_selector: str
    google_account_selector: str
    auth_success_selector: str
    notification_row_selector: str
    notice_content_selector: str
    attachment_selector: str
    gemini_api_key: str
    gemini_model: str
    telegram_bot_token: str
    telegram_chat_id: str
    database_path: Path
    browser_profile_path: Path
    check_interval_seconds: int
    recent_rows_to_check: int
    manual_login_timeout_seconds: int
    max_attachment_size_mb: int
    headless: bool
    timezone: str

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        interval = int(os.getenv("CHECK_INTERVAL_SECONDS", "60"))
        if interval < 30:
            raise ValueError("CHECK_INTERVAL_SECONDS must be at least 30 seconds.")
        return cls(
            portal_url=_required("PORTAL_URL"),
            google_account_email=_required("GOOGLE_ACCOUNT_EMAIL"),
            google_login_selector=os.getenv("PORTAL_GOOGLE_LOGIN_SELECTOR", 'button:has-text("Login with Google")'),
            google_account_selector=os.getenv("GOOGLE_ACCOUNT_SELECTOR", '[data-email="{email}"]'),
            auth_success_selector=os.getenv("PORTAL_AUTH_SUCCESS_SELECTOR", ".notification, .notifications, [data-testid=\"notifications\"]"),
            notification_row_selector=os.getenv("PORTAL_NOTIFICATION_ROW_SELECTOR", "text=tpo@aitpune.edu.in"),
            notice_content_selector=os.getenv("PORTAL_NOTICE_CONTENT_SELECTOR", "main"),
            attachment_selector=os.getenv(
                "PORTAL_ATTACHMENT_SELECTOR",
                'a[download], a[href*="attachment"], a[href*="document"], a[href$=".pdf"], a[href$=".doc"], a[href$=".docx"], a[href$=".xls"], a[href$=".xlsx"]',
            ),
            gemini_api_key=_required("GEMINI_API_KEY"),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            telegram_bot_token=_required("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=_required("TELEGRAM_CHAT_ID"),
            database_path=Path(os.getenv("DATABASE_PATH", "data/placement_bot.sqlite3")),
            browser_profile_path=Path(os.getenv("BROWSER_PROFILE_PATH", "data/browser_profile")),
            check_interval_seconds=interval,
            recent_rows_to_check=max(1, int(os.getenv("RECENT_ROWS_TO_CHECK", "10"))),
            manual_login_timeout_seconds=int(os.getenv("MANUAL_LOGIN_TIMEOUT_SECONDS", "300")),
            max_attachment_size_mb=int(os.getenv("MAX_ATTACHMENT_SIZE_MB", "20")),
            headless=_bool("HEADLESS", True),
            timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
        )
