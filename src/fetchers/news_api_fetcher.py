from __future__ import annotations

import logging
from datetime import datetime, timezone

import aiohttp

from src.config import NewsApiConfig
from src.fetchers.base import BaseFetcher, NewsItem

logger = logging.getLogger(__name__)


class NewsApiFetcher(BaseFetcher):
    """Fetch breaking news from NewsData.io API."""

    def __init__(self, config: NewsApiConfig, keywords: list[str], language: str = "ko"):
        self.config = config
        self.keywords = keywords
        self.language = language

    async def fetch(self) -> list[NewsItem]:
        if not self.config.api_key:
            logger.warning("NEWS_API_KEY not set, skipping news API fetch")
            return []

        items: list[NewsItem] = []

        # Fetch by keywords (batch them into one query)
        if self.keywords:
            query = " OR ".join(self.keywords)
            fetched = await self._fetch_query(query)
            items.extend(fetched)

        return items

    async def _fetch_query(self, query: str) -> list[NewsItem]:
        params = {
            "apikey": self.config.api_key,
            "q": query,
            "language": self.language,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.config.base_url}/latest",
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
        except Exception as e:
            logger.error("NewsData.io API error: %s", e)
            return []

        if data.get("status") != "success":
            logger.error("NewsData.io returned error: %s", data.get("results", {}).get("message", "unknown"))
            return []

        items: list[NewsItem] = []
        for article in data.get("results", []):
            published = None
            if article.get("pubDate"):
                try:
                    published = datetime.fromisoformat(article["pubDate"].replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    published = datetime.now(timezone.utc)

            items.append(
                NewsItem(
                    title=article.get("title", ""),
                    url=article.get("link", ""),
                    summary=article.get("description", "") or "",
                    source=article.get("source_name", article.get("source_id", "News")),
                    source_type="news_api",
                    published_at=published,
                    raw_content=article.get("content", "") or article.get("description", "") or "",
                    tags=article.get("keywords") or [],
                )
            )

        logger.info("Fetched %d items from NewsData.io for query: %s", len(items), query[:50])
        return items
