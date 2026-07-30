from __future__ import annotations

import re

from google import genai

from .config import Settings
from .models import Notice


class GeminiSummarizer:
    def __init__(self, settings: Settings) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model

    def summarize(self, notice: Notice) -> str | None:
        prompt = f"""Summarize this college placement notice for a Telegram group.
First classify it:
- COMPANY: a company hiring/recruitment/drive/shortlist/interview/test/schedule notice.
- GENERAL: a normal message from the TPO/placement cell to students that is not tied to a specific company.

If it is COMPANY, return exactly `CATEGORY: COMPANY` and summary of all necessary information or instruction in the notice give me all important intel from the notification.

If it is GENERAL, start with `CATEGORY: GENERAL` on its own line, then return
a concise, factual message using this format when data is available:
🏢 Company: ...
🎓 Eligible: ...
📈 CGPA: ...
💰 CTC: ...
📅 Deadline: ...
📝 Summary: 2-3 sentences
Omit an entire field if the notice does not explicitly provide its value. Never
write placeholders such as "not specified", "N/A", "not mentioned", or "-".
Do not invent missing facts. Keep it under 1,500 characters.

Title: {notice.title}
Notice text:
{notice.content}
"""
        response = self.client.models.generate_content(model=self.model, contents=prompt)
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty summary")
        if text.upper().startswith("CATEGORY: COMPANY"):
            return text
        text = re.sub(r"^CATEGORY:\s*GENERAL\s*", "", text, flags=re.IGNORECASE).strip()
        # Guard against a model returning a missing-data placeholder despite the
        # prompt. Entire unavailable fields are removed from the Telegram alert.
        unavailable = re.compile(r"\b(not specified|not mentioned|not available|n/?a|none|unknown)\b", re.IGNORECASE)
        return "\n".join(line for line in text.splitlines() if not unavailable.search(line)).strip()
