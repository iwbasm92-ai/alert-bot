from __future__ import annotations

from src.analyzer import AnalysisResult
from src.fetchers.base import NewsItem


def escape_md(text: str) -> str:
    """Escape special characters for Telegram MarkdownV2."""
    special = r"_*[]()~`>#+-=|{}.!"
    result = []
    for ch in text:
        if ch in special:
            result.append("\\")
        result.append(ch)
    return "".join(result)


def format_news_message(item: NewsItem, analysis: AnalysisResult) -> str:
    """Format a news item with analysis into a Telegram message."""
    icon = item.source_icon
    source_label = {
        "x": "X",
        "news_api": "NewsData",
        "rss": "RSS",
    }.get(item.source_type, "News")

    lines: list[str] = []

    # Header
    lines.append(f"{icon} *{escape_md(source_label)}* \\| {escape_md(item.source)}")
    lines.append(escape_md("━" * 18))
    lines.append("")

    # Title
    lines.append(f"*{escape_md(item.title)}*")
    lines.append("")

    # Summary
    if analysis.summary:
        lines.append(f"📝 *요약*")
        lines.append(escape_md(analysis.summary))
        lines.append("")

    # Impact analysis
    if analysis.impact:
        lines.append(f"📊 *영향 분석*")
        # impact may already have bullet points
        impact_text = analysis.impact
        if isinstance(impact_text, list):
            impact_text = "\n".join(impact_text)
        lines.append(escape_md(impact_text))
        lines.append("")

    # Link
    if item.url:
        lines.append(f"🔗 [원본 보기]({item.url})")

    # Timestamp
    if item.published_at:
        ts = item.published_at.strftime("%Y\\-%m\\-%d %H:%M UTC")
        lines.append(f"⏰ {ts}")

    lines.append("")

    # Tags
    all_tags = analysis.tags or item.tags
    if all_tags:
        tag_str = " ".join(f"\\#{escape_md(t)}" for t in all_tags[:5])
        lines.append(tag_str)

    return "\n".join(lines)


def format_source_list(sources: list[dict]) -> str:
    """Format user's source list for display."""
    if not sources:
        return "등록된 소스가 없습니다\\."

    type_icons = {"x_account": "🐦", "rss_feed": "📮", "news_keyword": "🔑"}
    type_labels = {"x_account": "X 계정", "rss_feed": "RSS 피드", "news_keyword": "키워드"}

    lines = ["*등록된 뉴스 소스*", ""]
    for s in sources:
        icon = type_icons.get(s["type"], "📄")
        label = type_labels.get(s["type"], s["type"])
        lines.append(f"{icon} `{s['id']}` {escape_md(label)}: {escape_md(s['value'])}")

    return "\n".join(lines)
