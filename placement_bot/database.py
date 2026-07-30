from __future__ import annotations

import sqlite3
from pathlib import Path


class NoticeStore:
    def __init__(self, database_path: Path) -> None:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(database_path)
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS processed_notices (
                external_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.connection.commit()

    def contains(self, external_id: str) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM processed_notices WHERE external_id = ?", (external_id,)
        ).fetchone() is not None

    def mark_processed(self, external_id: str, title: str, url: str) -> None:
        self.connection.execute(
            "INSERT OR IGNORE INTO processed_notices (external_id, title, url) VALUES (?, ?, ?)",
            (external_id, title, url),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

