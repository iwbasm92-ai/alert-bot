from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from src.bot.formatter import escape_md, format_source_list
from src.database import Database

logger = logging.getLogger(__name__)

VALID_SERVICES = {"gemini": "Gemini AI"}

HELP_TEXT = r"""
*뉴스 알림 봇* 🤖

X\(트위터\), 뉴스 API, RSS/뉴스레터를 모니터링하고
Gemini AI로 영향을 분석하여 알려드립니다\.

*명령어 목록:*

📌 *기본*
/start \- 봇 시작 및 등록
/help \- 도움말 보기
/status \- 봇 상태 확인

⚙️ *설정*
/topics `토픽1 토픽2 \.\.\.` \- 관심 분야 설정
  예: `/topics 기술 경제 AI 암호화폐`

🔑 *API 키 관리*
/set\_api `서비스명 API키` \- API 키 등록
  예: `/set_api gemini YOUR_API_KEY`
/my\_keys \- 등록된 API 키 확인
/delete\_api `서비스명` \- API 키 삭제
  예: `/delete_api gemini`

지원 서비스: `gemini`

📡 *소스 관리*
/add\_x `@계정명` \- X 계정 추가
  예: `/add_x @elaborcontext`
/add\_rss `URL` \- RSS 피드 추가
  예: `/add_rss https://example\.com/feed`
/add\_keyword `키워드` \- 뉴스 키워드 추가
  예: `/add_keyword 엔비디아`
/list \- 등록된 소스 목록 보기
/remove `ID` \- 소스 제거
  예: `/remove 3`
"""


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.bot_data["db"]


def get_default_topics(context: ContextTypes.DEFAULT_TYPE) -> list[str]:
    return context.bot_data.get("default_topics", ["기술", "경제"])


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id
    default_topics = get_default_topics(context)
    await db.ensure_user(chat_id, default_topics)

    await update.message.reply_text(
        f"✅ *뉴스 알림 봇에 오신 것을 환영합니다\\!*\n\n"
        f"기본 관심 분야: {escape_md(', '.join(default_topics))}\n\n"
        f"/help 로 사용법을 확인하세요\\.",
        parse_mode="MarkdownV2",
    )
    logger.info("User %d registered", chat_id)


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode="MarkdownV2")


async def status_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id
    user = await db.get_user(chat_id)

    if not user:
        await update.message.reply_text("먼저 /start 로 등록해 주세요\\.", parse_mode="MarkdownV2")
        return

    sources = await db.get_sources(chat_id)
    x_count = sum(1 for s in sources if s["type"] == "x_account")
    rss_count = sum(1 for s in sources if s["type"] == "rss_feed")
    kw_count = sum(1 for s in sources if s["type"] == "news_keyword")

    topics_str = escape_md(", ".join(user["topics"])) if user["topics"] else "설정 안됨"

    # Check API key status
    api_keys = await db.get_all_api_keys(chat_id)
    gemini_status = "✅ 등록됨" if "gemini" in api_keys else "❌ 미등록"

    text = (
        f"📊 *봇 상태*\n\n"
        f"관심 분야: {topics_str}\n"
        f"🐦 X 계정: {x_count}개\n"
        f"📮 RSS 피드: {rss_count}개\n"
        f"🔑 뉴스 키워드: {kw_count}개\n"
        f"🤖 Gemini API: {gemini_status}\n"
        f"상태: {'✅ 활성' if user['active'] else '⏸️ 비활성'}"
    )
    await update.message.reply_text(text, parse_mode="MarkdownV2")


async def topics_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        user = await db.get_user(chat_id)
        if user and user["topics"]:
            current = escape_md(", ".join(user["topics"]))
            await update.message.reply_text(
                f"현재 관심 분야: {current}\n\n"
                f"변경: `/topics 기술 경제 AI`",
                parse_mode="MarkdownV2",
            )
        else:
            await update.message.reply_text(
                "사용법: `/topics 기술 경제 AI 암호화폐`", parse_mode="MarkdownV2"
            )
        return

    topics = list(context.args)
    await db.ensure_user(chat_id)
    await db.set_topics(chat_id, topics)

    topics_str = escape_md(", ".join(topics))
    await update.message.reply_text(
        f"✅ 관심 분야가 설정되었습니다: {topics_str}", parse_mode="MarkdownV2"
    )


def _mask_key(key: str) -> str:
    """Show only first 4 and last 4 characters of an API key."""
    if len(key) <= 10:
        return key[:2] + "****" + key[-2:]
    return key[:4] + "****" + key[-4:]


async def set_api_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args or len(context.args) < 2:
        services = ", ".join(f"`{s}`" for s in VALID_SERVICES)
        await update.message.reply_text(
            f"사용법: `/set_api 서비스명 API키`\n\n"
            f"지원 서비스: {services}\n"
            f"예: `/set_api gemini YOUR_API_KEY`",
            parse_mode="MarkdownV2",
        )
        return

    service = context.args[0].lower()
    api_key = context.args[1]

    if service not in VALID_SERVICES:
        services = ", ".join(f"`{s}`" for s in VALID_SERVICES)
        await update.message.reply_text(
            f"지원하지 않는 서비스입니다\\.\n지원 서비스: {services}",
            parse_mode="MarkdownV2",
        )
        return

    await db.ensure_user(chat_id)
    await db.set_api_key(chat_id, service, api_key)

    # Delete the user's message containing the API key for security
    try:
        await update.message.delete()
    except Exception:
        pass

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"✅ {escape_md(VALID_SERVICES[service])} API 키가 등록되었습니다\\.\n"
             f"키: `{escape_md(_mask_key(api_key))}`\n\n"
             f"보안을 위해 원본 메시지를 삭제했습니다\\.",
        parse_mode="MarkdownV2",
    )
    logger.info("User %d set API key for %s", chat_id, service)


async def my_keys_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id
    keys = await db.get_all_api_keys(chat_id)

    if not keys:
        await update.message.reply_text(
            "등록된 API 키가 없습니다\\.\n`/set_api gemini YOUR_KEY` 로 등록하세요\\.",
            parse_mode="MarkdownV2",
        )
        return

    lines = ["🔑 *등록된 API 키*", ""]
    for service, key in keys.items():
        label = VALID_SERVICES.get(service, service)
        lines.append(f"• {escape_md(label)}: `{escape_md(_mask_key(key))}`")

    await update.message.reply_text("\n".join(lines), parse_mode="MarkdownV2")


async def delete_api_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "사용법: `/delete_api 서비스명`\n예: `/delete_api gemini`",
            parse_mode="MarkdownV2",
        )
        return

    service = context.args[0].lower()
    deleted = await db.delete_api_key(chat_id, service)

    if deleted:
        label = VALID_SERVICES.get(service, service)
        await update.message.reply_text(
            f"✅ {escape_md(label)} API 키가 삭제되었습니다\\.",
            parse_mode="MarkdownV2",
        )
    else:
        await update.message.reply_text(
            "해당 서비스의 API 키를 찾을 수 없습니다\\.",
            parse_mode="MarkdownV2",
        )


async def add_x_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "사용법: `/add_x @계정명`\n예: `/add_x @elonmusk`", parse_mode="MarkdownV2"
        )
        return

    username = context.args[0].lstrip("@")
    await db.ensure_user(chat_id)
    added = await db.add_source(chat_id, "x_account", username)

    if added:
        await update.message.reply_text(
            f"✅ X 계정 @{escape_md(username)} 이\\(가\\) 추가되었습니다\\.",
            parse_mode="MarkdownV2",
        )
    else:
        await update.message.reply_text(
            f"이미 등록된 계정입니다: @{escape_md(username)}", parse_mode="MarkdownV2"
        )


async def add_rss_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "사용법: `/add_rss 피드URL`\n예: `/add_rss https://example\\.com/feed`",
            parse_mode="MarkdownV2",
        )
        return

    url = context.args[0]
    await db.ensure_user(chat_id)
    added = await db.add_source(chat_id, "rss_feed", url)

    if added:
        await update.message.reply_text(
            f"✅ RSS 피드가 추가되었습니다\\.", parse_mode="MarkdownV2"
        )
    else:
        await update.message.reply_text("이미 등록된 피드입니다\\.", parse_mode="MarkdownV2")


async def add_keyword_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "사용법: `/add_keyword 키워드`\n예: `/add_keyword 엔비디아`",
            parse_mode="MarkdownV2",
        )
        return

    keyword = " ".join(context.args)
    await db.ensure_user(chat_id)
    added = await db.add_source(chat_id, "news_keyword", keyword)

    if added:
        await update.message.reply_text(
            f"✅ 키워드가 추가되었습니다: {escape_md(keyword)}", parse_mode="MarkdownV2"
        )
    else:
        await update.message.reply_text("이미 등록된 키워드입니다\\.", parse_mode="MarkdownV2")


async def list_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id
    sources = await db.get_sources(chat_id)
    text = format_source_list(sources)
    await update.message.reply_text(text, parse_mode="MarkdownV2")


async def remove_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "사용법: `/remove 소스ID`\n`/list` 로 ID를 확인하세요\\.",
            parse_mode="MarkdownV2",
        )
        return

    try:
        source_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("ID는 숫자여야 합니다\\.", parse_mode="MarkdownV2")
        return

    removed = await db.remove_source(chat_id, source_id)
    if removed:
        await update.message.reply_text("✅ 소스가 제거되었습니다\\.", parse_mode="MarkdownV2")
    else:
        await update.message.reply_text(
            "해당 ID의 소스를 찾을 수 없습니다\\.", parse_mode="MarkdownV2"
        )
