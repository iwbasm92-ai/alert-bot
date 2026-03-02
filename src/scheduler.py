from __future__ import annotations

import logging

from telegram.ext import ContextTypes

from src.analyzer import NewsAnalyzer
from src.bot.formatter import format_news_message
from src.config import AppConfig
from src.database import Database
from src.fetchers.base import NewsItem
from src.fetchers.news_api_fetcher import NewsApiFetcher
from src.fetchers.rss_fetcher import RssFetcher
from src.fetchers.x_fetcher import XFetcher

logger = logging.getLogger(__name__)

RELEVANCE_ORDER = {"높음": 3, "중간": 2, "낮음": 1}


def _passes_threshold(relevance: str, threshold: str) -> bool:
    return RELEVANCE_ORDER.get(relevance, 0) >= RELEVANCE_ORDER.get(threshold, 2)


async def _process_and_send(
    items: list[NewsItem],
    db: Database,
    analyzer: NewsAnalyzer,
    user_chat_id: int,
    user_topics: list[str],
    threshold: str,
    context: ContextTypes.DEFAULT_TYPE,
    max_per_batch: int,
    *,
    user_api_key: str | None = None,
) -> int:
    """Deduplicate, analyze, filter, and send news items. Returns count sent."""
    sent = 0
    for item in items:
        if sent >= max_per_batch:
            break

        article_hash = db.make_hash(item.url, item.title)
        if await db.is_seen(article_hash):
            continue

        # Analyze with user's own API key if available
        analysis = await analyzer.analyze(item, user_topics, user_api_key=user_api_key)

        # Filter by relevance
        if not _passes_threshold(analysis.relevance, threshold):
            await db.mark_seen(article_hash, item.source_type, item.title)
            continue

        # Format and send
        message = format_news_message(item, analysis)
        try:
            await context.bot.send_message(
                chat_id=user_chat_id,
                text=message,
                parse_mode="MarkdownV2",
                disable_web_page_preview=True,
            )
            sent += 1
        except Exception as e:
            logger.error("Failed to send message to %d: %s", user_chat_id, e)

        await db.mark_seen(article_hash, item.source_type, item.title)

    return sent


async def fetch_x_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Periodic job: fetch X account feeds via RSSHub."""
    config: AppConfig = context.bot_data["config"]
    db: Database = context.bot_data["db"]
    analyzer: NewsAnalyzer = context.bot_data["analyzer"]

    x_sources = await db.get_all_sources_by_type("x_account")
    if not x_sources:
        return

    # Group usernames by chat_id
    user_accounts: dict[int, list[str]] = {}
    for src in x_sources:
        user_accounts.setdefault(src["chat_id"], []).append(src["value"])

    for chat_id, usernames in user_accounts.items():
        user = await db.get_user(chat_id)
        if not user:
            continue

        gemini_key = await db.get_api_key(chat_id, "gemini")

        fetcher = XFetcher(config.rsshub, usernames)
        try:
            items = await fetcher.fetch()
        except Exception as e:
            logger.error("X fetch error for user %d: %s", chat_id, e)
            continue

        sent = await _process_and_send(
            items, db, analyzer, chat_id, user["topics"],
            config.defaults.relevance_threshold, context,
            config.defaults.max_news_per_batch,
            user_api_key=gemini_key,
        )
        if sent:
            logger.info("Sent %d X items to user %d", sent, chat_id)


async def fetch_news_api_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Periodic job: fetch news from NewsData.io API."""
    config: AppConfig = context.bot_data["config"]
    db: Database = context.bot_data["db"]
    analyzer: NewsAnalyzer = context.bot_data["analyzer"]

    kw_sources = await db.get_all_sources_by_type("news_keyword")
    if not kw_sources:
        return

    # Group keywords by chat_id
    user_keywords: dict[int, list[str]] = {}
    for src in kw_sources:
        user_keywords.setdefault(src["chat_id"], []).append(src["value"])

    for chat_id, keywords in user_keywords.items():
        user = await db.get_user(chat_id)
        if not user:
            continue

        gemini_key = await db.get_api_key(chat_id, "gemini")

        fetcher = NewsApiFetcher(config.news_api, keywords, user.get("language", "ko"))
        try:
            items = await fetcher.fetch()
        except Exception as e:
            logger.error("News API fetch error for user %d: %s", chat_id, e)
            continue

        sent = await _process_and_send(
            items, db, analyzer, chat_id, user["topics"],
            config.defaults.relevance_threshold, context,
            config.defaults.max_news_per_batch,
            user_api_key=gemini_key,
        )
        if sent:
            logger.info("Sent %d news API items to user %d", sent, chat_id)


async def fetch_rss_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Periodic job: fetch RSS/newsletter feeds."""
    config: AppConfig = context.bot_data["config"]
    db: Database = context.bot_data["db"]
    analyzer: NewsAnalyzer = context.bot_data["analyzer"]

    rss_sources = await db.get_all_sources_by_type("rss_feed")
    if not rss_sources:
        return

    # Group feed URLs by chat_id
    user_feeds: dict[int, list[str]] = {}
    for src in rss_sources:
        user_feeds.setdefault(src["chat_id"], []).append(src["value"])

    for chat_id, feed_urls in user_feeds.items():
        user = await db.get_user(chat_id)
        if not user:
            continue

        gemini_key = await db.get_api_key(chat_id, "gemini")

        fetcher = RssFetcher(feed_urls)
        try:
            items = await fetcher.fetch()
        except Exception as e:
            logger.error("RSS fetch error for user %d: %s", chat_id, e)
            continue

        sent = await _process_and_send(
            items, db, analyzer, chat_id, user["topics"],
            config.defaults.relevance_threshold, context,
            config.defaults.max_news_per_batch,
            user_api_key=gemini_key,
        )
        if sent:
            logger.info("Sent %d RSS items to user %d", sent, chat_id)


async def cleanup_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Periodic job: clean up old seen articles."""
    db: Database = context.bot_data["db"]
    deleted = await db.cleanup_old_articles(days=7)
    if deleted:
        logger.info("Cleaned up %d old articles", deleted)
