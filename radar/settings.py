"""기준값·가중치·키워드. 2주 돌려 본 뒤 여기 숫자만 고친다 (pipeline.plan.md 3절)."""
from datetime import timedelta, timezone

KST = timezone(timedelta(hours=9))

# 신선도: 게시 후 이 시간 범위만 (시간 단위)
MIN_AGE_HOURS = 6
MAX_AGE_HOURS = 72

# 최소값 (작은 계정의 우연 제외)
MIN_VIEWS = {"YouTube": 50_000, "Instagram": 100_000}
MIN_POINTS = {"HN": 100, "X": 500}   # HN 점수, X 좋아요

# 점수 가중치
WEIGHT_RATIO = 0.5
WEIGHT_VELOCITY = 0.3
WEIGHT_CROSS = 0.2
HOT_RATIO = 3.0          # 평소의 이 배수 이상이면 🔥 표시

TOP_N = 10               # 노트에 남길 개수
REPEAT_DAYS = 14         # 이 기간 안에 다룬 도구는 자동 선택에서 건너뜀
MEDIAN_SAMPLE = 20       # 채널 평소 조회수 = 최근 N개 영상 조회수 중앙값

# 제목에서 AI 주제인지 보는 키워드 (단어 경계, 대소문자 무시)
AI_KEYWORDS = (
    "ai", "llm", "llms", "gpt", "chatgpt", "openai", "anthropic", "claude",
    "gemini", "llama", "mistral", "deepseek", "qwen", "copilot", "cursor",
    "agent", "agents", "agentic", "diffusion", "midjourney", "sora", "veo",
    "transformer", "machine learning", "neural", "deep learning", "rag",
    "prompt", "chatbot", "hugging face", "huggingface", "model", "models",
    "notebooklm", "perplexity", "grok", "runway", "kling", "suno", "elevenlabs",
)

# "같은 화제" 판단에 쓰는 도구·회사 이름 (교차 화제, 14일 중복 판단)
TOPIC_KEYWORDS = (
    "chatgpt", "openai", "gpt", "claude", "anthropic", "gemini", "google",
    "llama", "meta", "mistral", "deepseek", "qwen", "copilot", "cursor",
    "midjourney", "sora", "veo", "notebooklm", "perplexity", "grok", "runway",
    "kling", "suno", "elevenlabs", "nvidia", "apple", "microsoft",
)

# YouTube 키워드 발견 (search.list, 하루 100회 별도 한도 중 몇 개만 씀)
YOUTUBE_SEARCH_QUERIES = ("AI tool", "ChatGPT", "Claude AI", "Gemini AI")
YOUTUBE_SEARCH_PER_QUERY = 10

HN_PAGES = 3
HTTP_TIMEOUT = 20
USER_AGENT = "ai-news-radar/0.1 (personal research script)"

# ④ 분석 (Gemini)
GEMINI_MODEL = "gemini-3.8-flash"    # 환경 변수 GEMINI_MODEL로 바꿀 수 있음
ANALYSIS_TIMEOUT = 180
VIDEO_RESOLUTION = "low"  # 영상 입력 해상도(low/medium/high/""=기본). 구조 분석엔 low로 충분, 토큰 약 1/3
VIDEO_ANALYSIS_TIMEOUT = 480  # YouTube 영상을 보는 호출은 몇 분 걸림(12-21 맥에서 180초 초과)
ANALYSIS_MAX_COMMENTS = 20

# ④' 자동 확인
VERIFY_MAX_CLAIMS = 8
VERIFY_MAX_URLS = 3
VERIFY_MAX_BYTES = 2_000_000
VERIFY_MAX_CHARS = 30_000
VERIFY_MIN_PAGE_CHARS = 500   # 이보다 짧으면 JS로 그리는 페이지로 보고 '못 읽음' 처리
VERIFY_MAX_WEB_CALLS = 4      # 한 번에 Gemini 대신 읽기 최대 호출 수(한 번에 최대 3분)
VERIFY_ENOUGH_FACTS = 4       # 이만큼 확인되면 남은 주장은 건너뜀
LISTING_PATH_MAX_CHARS = 12   # 경로가 한 마디이고 이보다 짧으면(/index/, /docs) 목록·첫 화면으로 봄
# 주장에 주소가 없을 때 Gemini 근거로 인정하는 공식 사이트(도메인 끝 두 마디). 회사 공식 블로그·문서만.
OFFICIAL_SITES = frozenset({
    "openai.com", "anthropic.com", "claude.com", "claude.ai", "blog.google", "deepmind.google", "google.dev",
    "googleblog.com", "google.com", "meta.com", "microsoft.com", "nvidia.com", "mistral.ai", "x.ai",
    "apple.com", "aboutamazon.com", "amazon.com", "huggingface.co", "github.blog", "deepseek.com",
    "alibabacloud.com", "perplexity.ai", "cursor.com", "runwayml.com", "elevenlabs.io", "midjourney.com",
    "stability.ai", "cohere.com", "samsung.com", "navercorp.com", "kakaocorp.com", "lgresearch.ai",
})
MIN_FACTS_FOR_SCRIPT = 2     # 확인된 사실이 이보다 적으면 대본을 만들지 않는다
AVOID_RECENT_STRUCTURES = 2  # 직전 N편과 같은 구조 유형은 피한다

# P2: X (사용량 과금, 글 1개 읽기 $0.005)
# 매일 한 번, 게시 후 6~30시간 된 글만 한 번씩 읽는다 → 같은 글을 다시 사지 않음
X_WINDOW_HOURS = (6, 30)
X_MAX_RESULTS = 10            # 계정당 한 번에 최대 (API 최소 5)
X_HISTORY = 20                # 평소 기준(중앙값)에 쓰는 지난 글 수

# P2: 인스타 (Graph API Business Discovery, 공식, 0원)
GRAPH_VERSION = "v25.0"
IG_MEDIA_LIMIT = 15

# P9 주간 레퍼런스 분석 (로드맵 결정 13: 처음엔 검색어로 자동)
WEEKLY_QUERIES = {
    "A": ("AI tools", "AI 툴 추천", "best AI tools shorts"),
    "B": ("Claude Code automation", "AI content automation", "클로드 코드 자동화", "인스타 자동화 AI"),
}
WEEKLY_GROUP_TITLES = {"A": "비슷한 채널 (콘텐츠 개선용)", "B": "우리 방식을 가르치는 영상 (앱 기능 확장용)"}
WEEKLY_PER_GROUP = 10
WEEKLY_SEARCH_RESULTS = 15
WEEKLY_BUDGET_S = 35 * 60  # 영상 분석에 쓰는 시간. 요약 호출(최대 약 8분)까지 50분 안에 끝나게
WEEKLY_MAX_DURATION_S = 20 * 60   # Gemini 무료 하루 8시간 안에 20개가 들어가게

# 선별 기준 고치기 (docs/plans/selection-fix.plan.md, 2026-12-14 승인)
WATCH_MIN_RATIO = 2.0          # 감시 계정 글은 최소 조회 대신 평소의 2배 이상이면 통과
ALLOWED_LANGUAGES = ("en",)    # 플랫폼 언어 코드가 있으면 이것만
MAX_NON_ASCII_LETTERS = 0.1    # 언어 코드가 없으면 제목 글자 중 비ASCII 글자 비율 상한
CROSS_POOL = 50                # 교차 화제는 1차 점수 상위 이 안에서만 본다
CLASSIFY_POOL = 30             # Gemini 소재 분류에 넘길 개수
CLASSIFY_KEEP = ("release", "howto")   # 도구 출시·업데이트, 사용법
PRODUCE_MAX_TRIES = 3          # 대본 실패 시 차례로 시도할 후보 수
PRODUCE_NEW_CANDIDATE_CUTOFF_S = 12 * 60  # 이 시간이 지나면 다음 후보를 시작하지 않음(Actions 단계 25분 안에)

# 화제 다양화 (docs/plans/topic-diversity.plan.md, 2026-12-14 승인)
MAX_PER_TOPIC = 2
CLUSTER_MIN_SHARED = 2
CLUSTER_STOPWORDS = (
    "the", "and", "for", "with", "this", "that", "you", "your", "are", "was", "how", "what", "why",
    "new", "now", "here", "just", "all", "out", "from", "into", "about", "more", "most", "can",
    "use", "using", "used", "make", "made", "get", "got", "its", "has", "have", "not", "but",
    "video", "videos", "shorts", "short", "news", "update", "updates", "introducing", "launch",
    "released", "release", "tool", "tools", "model", "models", "best", "top", "vs", "one",
    "entire", "work", "latest", "huge", "insane", "changed", "way", "ways",
)
