from __future__ import annotations

import logging
from datetime import datetime, timezone

import aiohttp
import feedparser

from src.fetchers.base import BaseFetcher, NewsItem

logger = logging.getLogger(__name__)


class RssFetcher(BaseFetcher):
    """Fetch articles from RSS/Atom feeds (newsletters, blogs, etc.)."""

    def __init__(self, feed_urls: list[str]):
        self.feed_urls = feed_urls

    async def fetch(self) -> list[NewsItem]:
        items: list[NewsItem] = []
        for url in self.feed_urls:
            fetched = await self._fetch_feed(url)
            items.extend(fetched)
        return items

    async def _fetch_feed(self, url: str) -> list[NewsItem]:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    resp.raise_for_status()
                    text = await resp.text()
        except Exception as e:
            logger.error("RSS fetch failed for %s: %s", url, e)
            return []

        feed = feedparser.parse(text)
        feed_title = feed.feed.get("title", url)
        items: list[NewsItem] = []

        for entry in feed.entries:
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)

            raw = entry.get("summary", "") or entry.get("description", "")

            items.append(
                NewsItem(
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    summary=raw[:500],
                    source=feed_title,
                    source_type="rss",
                    published_at=published,
                    raw_content=raw,
                )
            )

        logger.info("Fetched %d items from RSS: %s", len(items), feed_title)
        return items
