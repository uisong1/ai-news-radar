"""카드 모양 상수. 1080×1920 세로, 레이아웃 변형 3개(직전 편과 겹치지 않게 순환)."""

from pathlib import Path

WIDTH, HEIGHT = 1080, 1920
MARGIN_X = 90
BRAND = "오늘의 AI 한 장"

FONT_DIR = Path(__file__).parent / "assets" / "fonts"
FONT_BOLD = FONT_DIR / "Pretendard-Bold.otf"
FONT_REGULAR = FONT_DIR / "Pretendard-Regular.otf"

TITLE_SIZES = (116, 104, 96, 88, 80, 72)
BODY_SIZES = (92, 84, 76, 68, 60, 54, 48)
LINE_SPACING = 1.35

# 쇼츠 화면에서 위·아래 UI에 가리지 않게 본문은 가운데 영역에만 둔다.
TEXT_TOP, TEXT_BOTTOM = 400, 1480
IMAGE_BOX = (MARGIN_X, 930, WIDTH - MARGIN_X, 1560)
TEXT_BOTTOM_WITH_IMAGE = 880

VARIANTS = {
    "light": {"bg": "#F6F5F2", "ink": "#1D1D1F", "mute": "#6B6B70", "accent": "#2F5BEA", "align": "center"},
    "dark": {"bg": "#14161B", "ink": "#F5F5F7", "mute": "#9A9AA3", "accent": "#7CA2FF", "align": "left"},
    "blue": {"bg": "#2F5BEA", "ink": "#FFFFFF", "mute": "#D6E0FF", "accent": "#FFD34D", "align": "left"},
}
VARIANT_ORDER = tuple(VARIANTS)
