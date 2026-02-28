# News Alert Bot

X(트위터), 뉴스 API, RSS/뉴스레터를 실시간 모니터링하고, **Gemini 2.5 Flash**로 뉴스의 영향을 분석하여 **텔레그램**으로 알려주는 봇입니다.

## 주요 기능

### 1. 다중 뉴스 소스 통합 모니터링

| 소스 | 방식 | 설명 |
|------|------|------|
| **X (트위터)** | RSSHub | X 계정의 새 게시글을 RSS 피드로 변환하여 수집. 공개 인스턴스 + fallback 지원 |
| **뉴스 API** | NewsData.io | 키워드 기반 실시간 뉴스 검색. 한국어/영어 지원 |
| **RSS/뉴스레터** | feedparser | RSS 2.0, Atom 피드 구독. 블로그, 뉴스레터, 미디어 등 |

### 2. AI 뉴스 분석 (Gemini 2.5 Flash)

수집된 뉴스마다 Gemini 2.5 Flash가 자동으로 분석합니다:

- **요약**: 1-2문장으로 핵심 내용 정리
- **영향 분석**: 시장, 기술, 사회 등 분야별 파급 효과 예측
- **관련도 판단**: 사용자 관심 분야와의 관련도 (높음/중간/낮음)
- **태그 생성**: 뉴스 분류를 위한 자동 태그

관련도가 "낮음"인 뉴스는 자동으로 필터링되어 노이즈를 줄여줍니다.

### 3. 텔레그램 봇 인터페이스

채팅으로 모든 설정을 관리할 수 있습니다:

```
📌 기본 명령어
/start              - 봇 시작 및 사용자 등록
/help               - 전체 도움말 보기
/status             - 현재 설정 및 상태 확인

⚙️ 관심 분야 설정
/topics 기술 경제 AI  - 관심 분야 설정 (공백으로 구분)

📡 소스 관리
/add_x @username    - X 계정 모니터링 추가
/add_rss URL        - RSS 피드 추가
/add_keyword 키워드  - 뉴스 키워드 추가
/list               - 등록된 소스 목록
/remove ID          - 소스 제거 (ID는 /list에서 확인)
```

### 4. 알림 메시지 예시

텔레그램에서 받게 되는 메시지 형태:

```
🐦 X | @elaborcontext
━━━━━━━━━━━━━━━━━━

BREAKING: 연준, 기준금리 0.25%p 인하 결정

📝 요약
연준이 기준금리를 5.25%에서 5.00%로 인하했습니다.
파월 의장은 인플레이션 둔화 추세를 근거로 제시했습니다.

📊 영향 분석
• 주식시장: 기술주·성장주에 긍정적. 나스닥 상승 예상
• 채권시장: 국채 금리 하락, 채권 가격 상승 전망
• 환율: 달러 약세 → 원화 강세 가능성
• 암호화폐: 유동성 증가로 비트코인 상승 모멘텀

🔗 원본: https://x.com/elaborcontext/status/...
⏰ 2026-02-28 09:32 UTC

#금리 #연준 #매크로
```

---

## 설치 및 실행

### 사전 요구사항

- Python 3.11 이상
- 텔레그램 봇 토큰 ([BotFather](https://t.me/BotFather)에서 발급)
- Google Gemini API 키 ([AI Studio](https://aistudio.google.com/apikey)에서 발급)
- NewsData.io API 키 ([newsdata.io](https://newsdata.io/)에서 발급, 선택사항)

### 1. 클론 및 의존성 설치

```bash
git clone https://github.com/iwbasm92-ai/alert-bot.git
cd alert-bot
pip install .
```

### 2. 환경변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 편집하여 API 키를 입력합니다:

```env
# 텔레그램 봇 토큰 (필수)
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here

# Google Gemini API 키 (필수 - AI 분석용)
GEMINI_API_KEY=your_gemini_api_key_here

# NewsData.io API 키 (선택 - 뉴스 API 사용 시)
NEWS_API_KEY=your_newsdata_api_key_here
```

### 3. 설정 커스터마이징 (선택)

`config.yaml`에서 기본 설정을 변경할 수 있습니다:

```yaml
rsshub:
  base_url: "https://rsshub.app"       # RSSHub 인스턴스 URL
  fallback_urls:                        # 대체 인스턴스
    - "https://rsshub.rssforever.com"
    - "https://rsshub-instance.zeabur.app"

polling:
  x_interval_minutes: 5                # X 수집 간격
  news_interval_minutes: 10            # 뉴스 API 수집 간격
  rss_interval_minutes: 15             # RSS 수집 간격

defaults:
  topics: ["기술", "경제"]              # 기본 관심 분야
  language: "ko"                        # 기본 언어
  max_news_per_batch: 5                 # 한 번에 보내는 최대 뉴스 수
  relevance_threshold: "중간"           # 관련도 필터 (낮음 뉴스 제외)
```

### 4. 봇 실행

```bash
python -m src.main
```

### 5. 텔레그램에서 설정

봇을 실행한 뒤 텔레그램에서 봇에게 메시지를 보내 설정합니다:

```
1. /start                          → 봇 등록
2. /topics 기술 AI 경제 암호화폐     → 관심 분야 설정
3. /add_x @elonmusk                → X 계정 추가
4. /add_x @WSJ                    → X 계정 추가
5. /add_keyword 엔비디아            → 뉴스 키워드 추가
6. /add_rss https://feeds.example.com/tech  → RSS 피드 추가
```

설정 후 자동으로 주기적 모니터링이 시작됩니다.

---

## 아키텍처

```
┌─────────────────────────────────────────────┐
│              뉴스 소스 수집                    │
│                                             │
│  🐦 X/RSSHub     📰 뉴스API     📮 RSS피드    │
│  (5분 간격)      (10분 간격)    (15분 간격)     │
└──────────────────┬──────────────────────────┘
                   ▼
           ┌───────────────┐
           │   중복 확인     │  ← SQLite: article_hash로 필터
           └───────┬───────┘
                   ▼
           ┌───────────────┐
           │  Gemini 2.5   │  ← 사용자 관심분야 컨텍스트 포함
           │  Flash 분석    │     요약 + 영향분석 + 관련도
           └───────┬───────┘
                   ▼
           ┌───────────────┐
           │  관련도 필터    │  ← "낮음"이면 전송 안함
           └───────┬───────┘
                   ▼
           ┌───────────────┐
           │  텔레그램 전송  │  ← MarkdownV2 포맷
           └───────────────┘
```

## 프로젝트 구조

```
alert-bot/
├── pyproject.toml                 # 프로젝트 메타데이터 및 의존성
├── .env.example                   # 환경변수 템플릿
├── .gitignore
├── config.yaml                    # 기본 설정 (폴링 간격, RSSHub URL 등)
├── src/
│   ├── main.py                    # 엔트리포인트 - 봇 시작 및 초기화
│   ├── config.py                  # YAML + 환경변수 설정 로더
│   ├── database.py                # aiosqlite 비동기 DB (사용자, 소스, 중복방지)
│   ├── analyzer.py                # Gemini 2.5 Flash REST API 뉴스 분석
│   ├── scheduler.py               # 주기적 수집-분석-전송 파이프라인
│   ├── bot/
│   │   ├── handlers.py            # 텔레그램 커맨드 핸들러 (9개 명령어)
│   │   └── formatter.py           # MarkdownV2 뉴스 메시지 포맷팅
│   └── fetchers/
│       ├── base.py                # NewsItem 데이터 모델, BaseFetcher ABC
│       ├── x_fetcher.py           # RSSHub → X 피드 수집 (fallback 지원)
│       ├── news_api_fetcher.py    # NewsData.io API 뉴스 수집
│       └── rss_fetcher.py         # RSS/Atom 피드 파싱
└── tests/
```

## 기술 스택

| 구성 요소 | 기술 |
|----------|------|
| 언어 | Python 3.11+ (asyncio) |
| 텔레그램 봇 | python-telegram-bot v22 (비동기) |
| X 피드 수집 | RSSHub + feedparser |
| 뉴스 API | NewsData.io REST API |
| RSS 파싱 | feedparser |
| AI 분석 | Google Gemini 2.5 Flash (REST API 직접 호출) |
| 데이터베이스 | SQLite (aiosqlite 비동기) |
| 스케줄링 | APScheduler (python-telegram-bot 내장 JobQueue) |
| HTTP 클라이언트 | aiohttp |
| 설정 관리 | PyYAML + python-dotenv |

## X(트위터) 접근 방식

X는 공식적으로 스크래핑을 차단하고 있어 공식 API(유료)가 아닌 **RSSHub**를 활용합니다:

- RSSHub는 X 계정의 공개 피드를 RSS로 변환해주는 오픈소스 프로젝트
- 공개 인스턴스(`rsshub.app`) 사용 가능, 셀프호스팅도 지원
- 메인 인스턴스 장애 시 자동으로 fallback 인스턴스로 전환
- 최근 7일 데이터 접근 가능
- 무료이나 공개 인스턴스의 안정성은 보장되지 않음

**더 안정적인 운영**을 원한다면 Docker로 RSSHub를 셀프호스팅하는 것을 권장합니다:

```bash
docker run -d --name rsshub -p 1200:1200 diygod/rsshub
```

이후 `config.yaml`의 `rsshub.base_url`을 `http://localhost:1200`으로 변경합니다.

## 데이터베이스 스키마

SQLite에 3개 테이블이 자동 생성됩니다:

- **users**: 사용자별 관심 분야, 언어, 활성 상태
- **sources**: 사용자별 모니터링 소스 (X 계정, RSS URL, 뉴스 키워드)
- **seen_articles**: 전송된 기사의 해시값 저장 (중복 방지, 7일 후 자동 삭제)

## API 비용 참고

| 서비스 | 무료 티어 | 비고 |
|--------|----------|------|
| Gemini 2.5 Flash | 무료 (분당 요청 제한 있음) | 요청량이 많으면 종량제 전환 필요 |
| NewsData.io | 하루 200건 | 10분 간격이면 충분 |
| RSSHub | 완전 무료 | 공개 인스턴스 또는 셀프호스팅 |
| Telegram Bot API | 완전 무료 | 제한 없음 |

## 라이선스

MIT
