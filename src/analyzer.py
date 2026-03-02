from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

import aiohttp

from src.config import GeminiConfig
from src.fetchers.base import NewsItem

logger = logging.getLogger(__name__)

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

ANALYSIS_PROMPT = """\
당신은 뉴스 분석 전문가입니다. 아래 뉴스를 분석하여 JSON 형식으로 응답하세요.

## 뉴스 정보
- 제목: {title}
- 출처: {source}
- 내용: {content}

## 사용자 관심 분야
{topics}

## 응답 형식 (반드시 JSON만 출력)
{{
  "summary": "1-2문장 한국어 요약",
  "impact": "이 뉴스가 미칠 영향을 3-5개 항목으로 분석 (각 항목은 '• 분야: 분석내용' 형식)",
  "relevance": "높음/중간/낮음 (사용자 관심 분야와의 관련도)",
  "tags": ["태그1", "태그2", "태그3"]
}}
"""


@dataclass
class AnalysisResult:
    summary: str = ""
    impact: str = ""
    relevance: str = "중간"
    tags: list[str] = field(default_factory=list)
    raw_response: str = ""


class NewsAnalyzer:
    def __init__(self, config: GeminiConfig):
        self.config = config

    async def analyze(
        self, item: NewsItem, user_topics: list[str], *, user_api_key: str | None = None
    ) -> AnalysisResult:
        api_key = user_api_key or self.config.api_key
        if not api_key:
            logger.warning("No Gemini API key available, returning empty analysis")
            return AnalysisResult(summary=item.summary[:200])

        prompt = ANALYSIS_PROMPT.format(
            title=item.title,
            source=item.source,
            content=(item.raw_content or item.summary)[:2000],
            topics=", ".join(user_topics) if user_topics else "일반",
        )

        try:
            return await self._call_gemini(prompt, api_key)
        except Exception as e:
            logger.error("Gemini analysis failed: %s", e)
            return AnalysisResult(summary=item.summary[:200])

    async def _call_gemini(self, prompt: str, api_key: str) -> AnalysisResult:
        url = GEMINI_API_URL.format(model=self.config.model)
        params = {"key": api_key}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 1024,
            },
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                params=params,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()

        # Extract text from Gemini response
        candidates = data.get("candidates", [])
        if not candidates:
            return AnalysisResult()

        parts = candidates[0].get("content", {}).get("parts", [])
        if not parts:
            return AnalysisResult()

        text = parts[0].get("text", "")
        return self._parse_response(text)

    def _parse_response(self, text: str) -> AnalysisResult:
        raw = text.strip()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            lines = raw.split("\n")
            lines = lines[1:]  # remove opening fence
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines)

        try:
            data = json.loads(raw)
            return AnalysisResult(
                summary=data.get("summary", ""),
                impact=data.get("impact", ""),
                relevance=data.get("relevance", "중간"),
                tags=data.get("tags", []),
                raw_response=text,
            )
        except json.JSONDecodeError:
            logger.warning("Failed to parse Gemini response as JSON, using raw text")
            return AnalysisResult(summary=raw[:300], raw_response=text)
