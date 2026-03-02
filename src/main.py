from __future__ import annotations

import logging
import sys

from telegram.ext import ApplicationBuilder, CommandHandler

from src.analyzer import NewsAnalyzer
from src.bot.handlers import (
    add_keyword_handler,
    add_rss_handler,
    add_x_handler,
    delete_api_handler,
    help_handler,
    list_handler,
    my_keys_handler,
    remove_handler,
    set_api_handler,
    start_handler,
    status_handler,
    topics_handler,
)
from src.config import load_config
from src.database import Database
from src.scheduler import cleanup_job, fetch_news_api_job, fetch_rss_job, fetch_x_job

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def main() -> None:
    config = load_config()

    if not config.telegram.bot_token:
        logger.error("TELEGRAM_BOT_TOKEN is not set. Please configure .env file.")
        sys.exit(1)

    # Build application
    app = ApplicationBuilder().token(config.telegram.bot_token).build()

    # Initialize shared resources
    db = Database()
    analyzer = NewsAnalyzer(config.gemini)

    app.bot_data["config"] = config
    app.bot_data["db"] = db
    app.bot_data["analyzer"] = analyzer
    app.bot_data["default_topics"] = config.defaults.topics

    # Register command handlers
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(CommandHandler("status", status_handler))
    app.add_handler(CommandHandler("topics", topics_handler))
    app.add_handler(CommandHandler("set_api", set_api_handler))
    app.add_handler(CommandHandler("my_keys", my_keys_handler))
    app.add_handler(CommandHandler("delete_api", delete_api_handler))
    app.add_handler(CommandHandler("add_x", add_x_handler))
    app.add_handler(CommandHandler("add_rss", add_rss_handler))
    app.add_handler(CommandHandler("add_keyword", add_keyword_handler))
    app.add_handler(CommandHandler("list", list_handler))
    app.add_handler(CommandHandler("remove", remove_handler))

    # Schedule periodic jobs
    job_queue = app.job_queue

    job_queue.run_repeating(
        fetch_x_job,
        interval=config.polling.x_interval_minutes * 60,
        first=10,
        name="fetch_x",
    )
    job_queue.run_repeating(
        fetch_news_api_job,
        interval=config.polling.news_interval_minutes * 60,
        first=15,
        name="fetch_news_api",
    )
    job_queue.run_repeating(
        fetch_rss_job,
        interval=config.polling.rss_interval_minutes * 60,
        first=20,
        name="fetch_rss",
    )
    job_queue.run_repeating(
        cleanup_job,
        interval=86400,  # once a day
        first=3600,
        name="cleanup",
    )

    # Startup/shutdown hooks for DB
    async def post_init(application) -> None:
        await db.connect()
        logger.info("Bot started. Polling for updates...")

    async def post_shutdown(application) -> None:
        analyzer.close()
        await db.close()
        logger.info("Bot shut down.")

    app.post_init = post_init
    app.post_shutdown = post_shutdown

    # Start the bot
    logger.info("Starting News Alert Bot...")
    app.run_polling()


if __name__ == "__main__":
    main()
