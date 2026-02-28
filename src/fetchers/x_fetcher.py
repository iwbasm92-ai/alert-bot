from __future__ import annotations

import logging
from datetime import datetime, timezone

import aiohttp
import feedparser

from src.config import RsshubConfig
from src.fetchers.base import BaseFetcher, NewsItem

logger = logging.getLogger(__name__)


class XFetcher(BaseFetcher):
    """Fetch tweets from X accounts via RSSHub RSS feeds."""

    def __init__(self, config: RsshubConfig, usernames: list[str]):
        self.config = config
        self.usernames = usernames
        self._all_urls = [config.base_url, *config.fallback_urls]

    async def fetch(self) -> list[NewsItem]:
        items: list[NewsItem] = []
        for username in self.usernames:
            fetched = await self._fetch_user(username)
            items.extend(fetched)
        return items

    async def _fetch_user(self, username: str) -> list[NewsItem]:
        username = username.lstrip("@")

        for base_url in self._all_urls:
            url = f"{base_url}/twitter/user/{username}"
            try:
                return await self._parse_feed(url, username)
            except Exception as e:
                logger.warning("RSSHub fetch failed (%s): %s", base_url, e)
                continue

        logger.error("All RSSHub instances failed for @%s", username)
        return []

    async def _parse_feed(self, url: str, username: str) -> list[NewsItem]:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                resp.raise_for_status()
                text = await resp.text()

        feed = feedparser.parse(text)
        items: list[NewsItem] = []

        for entry in feed.entries:
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)

            # feedparser may return HTML content; strip tags for raw_content
            raw = entry.get("summary", "") or entry.get("description", "")

            items.append(
                NewsItem(
                    title=entry.get("title", "")[:280],
                    url=entry.get("link", ""),
                    summary=raw[:500],
                    source=f"@{username}",
                    source_type="x",
                    published_at=published,
                    raw_content=raw,
                )
            )

        logger.info("Fetched %d items from @%s", len(items), username)
        return items
