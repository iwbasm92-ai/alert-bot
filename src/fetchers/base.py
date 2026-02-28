from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class NewsItem:
    title: str
    url: str
    summary: str
    source: str
    source_type: str  # 'x', 'news_api', 'rss'
    published_at: datetime | None = None
    raw_content: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def source_icon(self) -> str:
        icons = {"x": "🐦", "news_api": "📰", "rss": "📮"}
        return icons.get(self.source_type, "📄")


class BaseFetcher(ABC):
    @abstractmethod
    async def fetch(self) -> list[NewsItem]:
        ...
