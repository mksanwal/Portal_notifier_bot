# Placement Portal AI Notification Bot

Monitors a college placement portal, detects new notices, summarizes them with Gemini, and posts the result to a Telegram group. A local SQLite database prevents duplicate alerts.

> This project is intentionally portal-configurable. Every college portal has different HTML, so set the CSS selectors in `.env` before running it.

## Features

- Google OAuth through a persistent, private Playwright browser profile
- Playwright notification scraping
- SQLite-backed duplicate detection
- Efficient newest-first polling: normal checks inspect only the newest 10 rows (configurable) instead of opening the full history
- Gemini categorization: company notices are forwarded without an AI summary; general TPO messages receive concise summaries
- Telegram group alerts with a portal link
- Attached portal documents are listed by name and forwarded to Telegram when downloadable (file sizes are not shown)
- APScheduler interval execution and a one-shot test mode

## Project structure

```text
placement_bot/
  config.py       Environment-backed settings
  portal.py       Playwright login and notice extraction
  database.py     Processed-notice store
  summarizer.py   Gemini integration
  notifier.py     Telegram delivery
  service.py      Deduplication workflow
  __main__.py     Scheduler entry point
```

## Prerequisites

- Python 3.10+
- A Google AI Studio Gemini API key
- A Telegram bot token and a target group/chat ID
- Placement portal credentials

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
```

Edit `.env` with your Google email, tokens, portal URL, and correct selectors. This portal renders notices as clickable rows, so `PORTAL_NOTIFICATION_ROW_SELECTOR` targets the sender text within each row, and `PORTAL_NOTICE_CONTENT_SELECTOR` targets the modal dialog opened by a row click.

To find selectors, open the portal in a browser, use Inspect Element, and prefer stable IDs, `name` attributes, or semantic data attributes over fragile class names. The included Google defaults fit the usual Google account chooser: `button:has-text("Login with Google")` and `[data-email="{email}"]`.

### First Google sign-in

Run the first check with `HEADLESS=false`. The bot opens the portal, clicks **Login with Google**, and selects `GOOGLE_ACCOUNT_EMAIL` from the Google account chooser. It then remains open for up to `MANUAL_LOGIN_TIMEOUT_SECONDS` (five minutes by default), while you complete any Google password, MFA, CAPTCHA, or consent screen yourself. It continues as soon as `PORTAL_AUTH_SUCCESS_SELECTOR` becomes visible. After a successful login, its session is saved in `BROWSER_PROFILE_PATH`, allowing future unattended checks to reuse it.

```powershell
# Set HEADLESS=false in .env for this first run.
python -m placement_bot --once
```

Set `HEADLESS=true` after verifying that the portal opens while authenticated. Do not copy a personal Chrome profile into the bot profile; use the dedicated profile that this project creates.

## Run

Verify a single poll first:

```powershell
python -m placement_bot --once
```

### Start from new notices only

If the portal has an old backlog and you only want future alerts, stop the bot and run this once:

```powershell
python -m placement_bot --baseline
```

It records every notice currently visible on the portal without sending Telegram messages. Start the normal bot afterward; notices posted after that baseline will be sent.

Run continuously (the default interval is 60 seconds):

```powershell
python -m placement_bot
```

Stop with `Ctrl+C`. The database is created at `data/placement_bot.sqlite3` by default. A notice is recorded only after Telegram confirms the send, so a failed delivery is retried on the next poll.

## Telegram setup

1. Create a bot through [@BotFather](https://t.me/BotFather) and copy its token.
2. Add the bot to the target group; grant admin rights if that group restricts messages.
3. Send a message in the group, then obtain its chat ID using Telegram's `getUpdates` endpoint or a trusted ID bot. Group IDs often start with `-100`.
4. Put both values in `.env`.

## Security and operating notes

- `.env` and `data/` are excluded from Git. Never paste credentials, browser-profile files, or tokens into source code or screenshots.
- Use the bot only with a portal account and automation frequency permitted by your institution.
- Start with `HEADLESS=false` while configuring selectors; set it back to `true` for unattended use.
- If the portal uses CAPTCHA, OTP, or restrictive MFA on every login, unattended browser automation may not be viable. Do not attempt to bypass those controls.
- The default `gemini-3.5-flash-lite` model is a stable, low-cost option for short placement summaries. Change `GEMINI_MODEL` only to a model available to your Google AI Studio account.
- Free-tier Gemini request limits apply. If a large first-time backlog temporarily exhausts that limit, the bot sends the original notice text to Telegram and continues rather than losing the alert.
- For production, run it under a service manager (Task Scheduler, systemd, Docker, etc.) and keep the host running.

## Resume description

**Placement Portal AI Notification Bot:** Built a Python automation service using Playwright to monitor a college placement portal for new notices. Integrated Gemini for concise AI summaries and Telegram Bot API for real-time group alerts, with SQLite-based deduplication and scheduled background polling.
