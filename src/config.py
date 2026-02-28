from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


@dataclass
class TelegramConfig:
    bot_token: str = ""


@dataclass
class GeminiConfig:
    api_key: str = ""
    model: str = "gemini-2.5-flash"


@dataclass
class NewsApiConfig:
    api_key: str = ""
    provider: str = "newsdata"
    base_url: str = "https://newsdata.io/api/1"


@dataclass
class RsshubConfig:
    base_url: str = "https://rsshub.app"
    fallback_urls: list[str] = field(default_factory=list)


@dataclass
class PollingConfig:
    x_interval_minutes: int = 5
    news_interval_minutes: int = 10
    rss_interval_minutes: int = 15


@dataclass
class DefaultsConfig:
    topics: list[str] = field(default_factory=lambda: ["기술", "경제"])
    language: str = "ko"
    max_news_per_batch: int = 5
    relevance_threshold: str = "중간"


@dataclass
class AppConfig:
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    gemini: GeminiConfig = field(default_factory=GeminiConfig)
    news_api: NewsApiConfig = field(default_factory=NewsApiConfig)
    rsshub: RsshubConfig = field(default_factory=RsshubConfig)
    polling: PollingConfig = field(default_factory=PollingConfig)
    defaults: DefaultsConfig = field(default_factory=DefaultsConfig)


def load_config(path: Path | None = None) -> AppConfig:
    path = path or CONFIG_PATH
    raw: dict = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

    telegram_raw = raw.get("telegram") or {}
    gemini_raw = raw.get("gemini") or {}
    news_raw = raw.get("news_api") or {}
    rsshub_raw = raw.get("rsshub") or {}
    polling_raw = raw.get("polling") or {}
    defaults_raw = raw.get("defaults") or {}

    return AppConfig(
        telegram=TelegramConfig(
            bot_token=os.getenv("TELEGRAM_BOT_TOKEN", telegram_raw.get("bot_token", "")),
        ),
        gemini=GeminiConfig(
            api_key=os.getenv("GEMINI_API_KEY", gemini_raw.get("api_key", "")),
            model=gemini_raw.get("model", "gemini-2.5-flash"),
        ),
        news_api=NewsApiConfig(
            api_key=os.getenv("NEWS_API_KEY", news_raw.get("api_key", "")),
            provider=news_raw.get("provider", "newsdata"),
            base_url=news_raw.get("base_url", "https://newsdata.io/api/1"),
        ),
        rsshub=RsshubConfig(
            base_url=rsshub_raw.get("base_url", "https://rsshub.app"),
            fallback_urls=rsshub_raw.get("fallback_urls", []),
        ),
        polling=PollingConfig(
            x_interval_minutes=polling_raw.get("x_interval_minutes", 5),
            news_interval_minutes=polling_raw.get("news_interval_minutes", 10),
            rss_interval_minutes=polling_raw.get("rss_interval_minutes", 15),
        ),
        defaults=DefaultsConfig(
            topics=defaults_raw.get("topics", ["기술", "경제"]),
            language=defaults_raw.get("language", "ko"),
            max_news_per_batch=defaults_raw.get("max_news_per_batch", 5),
            relevance_threshold=defaults_raw.get("relevance_threshold", "중간"),
        ),
    )
