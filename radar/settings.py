"""기준값·가중치·키워드 상수. 2주 돌려 본 뒤 여기 한 곳에서 조정한다 (플랜 3절)."""

# 신선도: 게시 후 이 시간 범위만 통과 (시간)
MIN_AGE_HOURS = 6
MAX_AGE_HOURS = 72

# 최소값: 작은 계정의 우연 제외
MIN_VIEWS_YOUTUBE = 50_000
MIN_POINTS_HN = 100

# 점수 가중치: 0.5 × 배수 백분위 + 0.3 × 속도 백분위 + 0.2 × 교차 화제
WEIGHT_MULTIPLIER = 0.5
WEIGHT_VELOCITY = 0.3
WEIGHT_CROSS = 0.2

# 배수가 이 이상이면 "🔥 평소의 N배" 표시
HOT_MULTIPLIER = 3.0

# 교차 화제: 같은 도구 키워드가 다른 플랫폼에 이 시간 안에 나오면 1
CROSS_WINDOW_HOURS = 24

# 대기 목록 개수, 자동 선택 때 최근 다룬 도구를 건너뛰는 기간
TOP_N = 10
RECENT_PICK_DAYS = 14

# 채널 평소 조회수 = 최근 업로드 N개의 조회수 중앙값
CHANNEL_RECENT_VIDEOS = 20

# YouTube 키워드 발견: 최근 N시간, 키워드당 상위 몇 개 (search.list 1회 = 100유닛)
YOUTUBE_SEARCH_KEYWORDS = ("AI tool", "Claude", "ChatGPT", "Gemini")
YOUTUBE_SEARCH_HOURS = 48
YOUTUBE_SEARCH_MAX_RESULTS = 25

# AI 주제 판정용 (제목에 하나라도 있으면 통과)
AI_KEYWORDS = (
    "ai", "a.i.", "llm", "gpt", "machine learning", "neural", "agent", "agents",
    "chatbot", "prompt", "diffusion", "transformer", "인공지능",
)

# 도구·회사 키워드: AI 주제 판정 + 교차 화제 비교 + 최근 다룬 도구 판정에 쓴다
TOOL_KEYWORDS = (
    "claude", "anthropic", "chatgpt", "openai", "gpt-5", "sora", "gemini",
    "google ai", "deepmind", "notebooklm", "copilot", "cursor", "llama", "meta ai",
    "mistral", "deepseek", "qwen", "grok", "midjourney", "runway", "perplexity",
    "elevenlabs", "suno", "veo", "kling", "stable diffusion", "hugging face",
    "nvidia", "codex", "windsurf", "lovable", "n8n",
)

HTTP_TIMEOUT_SECONDS = 20
