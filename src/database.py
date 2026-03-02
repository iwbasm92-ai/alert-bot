from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import aiosqlite

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "alert_bot.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    chat_id INTEGER PRIMARY KEY,
    topics TEXT DEFAULT '[]',
    language TEXT DEFAULT 'ko',
    active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    value TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    FOREIGN KEY (chat_id) REFERENCES users(chat_id),
    UNIQUE(chat_id, type, value)
);

CREATE TABLE IF NOT EXISTS seen_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_hash TEXT UNIQUE NOT NULL,
    source_type TEXT,
    title TEXT,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_api_keys (
    chat_id INTEGER NOT NULL,
    service TEXT NOT NULL,
    api_key TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (chat_id, service),
    FOREIGN KEY (chat_id) REFERENCES users(chat_id)
);

CREATE INDEX IF NOT EXISTS idx_sources_chat ON sources(chat_id);
CREATE INDEX IF NOT EXISTS idx_seen_hash ON seen_articles(article_hash);
"""


class Database:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or DB_PATH
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(SCHEMA)
        await self._db.commit()
        logger.info("Database initialized at %s", self.db_path)

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    # ── Users ──

    async def ensure_user(self, chat_id: int, default_topics: list[str] | None = None) -> None:
        topics_json = json.dumps(default_topics or [], ensure_ascii=False)
        await self._db.execute(
            "INSERT OR IGNORE INTO users (chat_id, topics) VALUES (?, ?)",
            (chat_id, topics_json),
        )
        await self._db.commit()

    async def get_user(self, chat_id: int) -> dict | None:
        cursor = await self._db.execute("SELECT * FROM users WHERE chat_id = ?", (chat_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        return {
            "chat_id": row["chat_id"],
            "topics": json.loads(row["topics"]),
            "language": row["language"],
            "active": bool(row["active"]),
        }

    async def set_topics(self, chat_id: int, topics: list[str]) -> None:
        topics_json = json.dumps(topics, ensure_ascii=False)
        await self._db.execute("UPDATE users SET topics = ? WHERE chat_id = ?", (topics_json, chat_id))
        await self._db.commit()

    async def get_active_users(self) -> list[dict]:
        cursor = await self._db.execute("SELECT * FROM users WHERE active = 1")
        rows = await cursor.fetchall()
        return [
            {
                "chat_id": row["chat_id"],
                "topics": json.loads(row["topics"]),
                "language": row["language"],
            }
            for row in rows
        ]

    # ── Sources ──

    async def add_source(self, chat_id: int, source_type: str, value: str) -> bool:
        try:
            await self._db.execute(
                "INSERT INTO sources (chat_id, type, value) VALUES (?, ?, ?)",
                (chat_id, source_type, value),
            )
            await self._db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

    async def remove_source(self, chat_id: int, source_id: int) -> bool:
        cursor = await self._db.execute(
            "DELETE FROM sources WHERE id = ? AND chat_id = ?",
            (source_id, chat_id),
        )
        await self._db.commit()
        return cursor.rowcount > 0

    async def get_sources(self, chat_id: int) -> list[dict]:
        cursor = await self._db.execute(
            "SELECT id, type, value, active FROM sources WHERE chat_id = ? AND active = 1",
            (chat_id,),
        )
        rows = await cursor.fetchall()
        return [{"id": row["id"], "type": row["type"], "value": row["value"]} for row in rows]

    async def get_all_sources_by_type(self, source_type: str) -> list[dict]:
        cursor = await self._db.execute(
            "SELECT DISTINCT s.value, s.chat_id FROM sources s "
            "JOIN users u ON s.chat_id = u.chat_id "
            "WHERE s.type = ? AND s.active = 1 AND u.active = 1",
            (source_type,),
        )
        rows = await cursor.fetchall()
        return [{"value": row["value"], "chat_id": row["chat_id"]} for row in rows]

    # ── User API Keys ──

    async def set_api_key(self, chat_id: int, service: str, api_key: str) -> None:
        await self._db.execute(
            "INSERT INTO user_api_keys (chat_id, service, api_key) VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, service) DO UPDATE SET api_key = excluded.api_key",
            (chat_id, service, api_key),
        )
        await self._db.commit()

    async def get_api_key(self, chat_id: int, service: str) -> str | None:
        cursor = await self._db.execute(
            "SELECT api_key FROM user_api_keys WHERE chat_id = ? AND service = ?",
            (chat_id, service),
        )
        row = await cursor.fetchone()
        return row["api_key"] if row else None

    async def get_all_api_keys(self, chat_id: int) -> dict[str, str]:
        cursor = await self._db.execute(
            "SELECT service, api_key FROM user_api_keys WHERE chat_id = ?",
            (chat_id,),
        )
        rows = await cursor.fetchall()
        return {row["service"]: row["api_key"] for row in rows}

    async def delete_api_key(self, chat_id: int, service: str) -> bool:
        cursor = await self._db.execute(
            "DELETE FROM user_api_keys WHERE chat_id = ? AND service = ?",
            (chat_id, service),
        )
        await self._db.commit()
        return cursor.rowcount > 0

    # ── Deduplication ──

    @staticmethod
    def make_hash(url: str, title: str = "") -> str:
        key = url or title
        return hashlib.sha256(key.encode()).hexdigest()

    async def is_seen(self, article_hash: str) -> bool:
        cursor = await self._db.execute(
            "SELECT 1 FROM seen_articles WHERE article_hash = ?", (article_hash,)
        )
        return await cursor.fetchone() is not None

    async def mark_seen(self, article_hash: str, source_type: str, title: str) -> None:
        await self._db.execute(
            "INSERT OR IGNORE INTO seen_articles (article_hash, source_type, title) VALUES (?, ?, ?)",
            (article_hash, source_type, title),
        )
        await self._db.commit()

    async def cleanup_old_articles(self, days: int = 7) -> int:
        cursor = await self._db.execute(
            "DELETE FROM seen_articles WHERE sent_at < datetime('now', ?)",
            (f"-{days} days",),
        )
        await self._db.commit()
        return cursor.rowcount
