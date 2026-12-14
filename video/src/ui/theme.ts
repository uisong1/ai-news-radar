import {loadFont} from '@remotion/fonts';
import {staticFile} from 'remotion';

// 색·글꼴은 CSS 변수로 쓴다. 값은 Short.tsx가 테마(THEMES)에서 넣는다.
export const FONT = 'var(--font)';
export const HAND = 'NanumBrush';
export const INK = 'var(--ink)';
export const MUTE = 'var(--mute)';
export const BG = 'var(--bg)';
export const LINE = 'var(--grid)';
export const MARKER = 'var(--marker)';
export const CARD = 'var(--card)';
export const STROKE = 'var(--stroke)';
export const GLOW = 'var(--glow)';

export type Theme = {
  font: string; weight: number; tracking: number;
  bg: string; grid: string; glow: string; ink: string; mute: string;
  accent: string; onAccent: string; marker: string; card: string; stroke: string;
};

// 글꼴은 모두 SIL OFL(무료, 상업 이용 가능). 출처는 public/fonts/FONTS.md.
const FONTS: Array<[string, string, string]> = [
  ['Pretendard', 'fonts/Pretendard-Bold.otf', '700'],
  ['Pretendard', 'fonts/Pretendard-Regular.otf', '400'],
  ['NanumBrush', 'fonts/NanumBrushScript-Regular.ttf', '400'],
  ['BlackHanSans', 'fonts/BlackHanSans-Regular.ttf', '400'],
  ['DoHyeon', 'fonts/DoHyeon-Regular.ttf', '400'],
  ['GothicA1', 'fonts/GothicA1-ExtraBold.ttf', '800'],
  ['Jua', 'fonts/Jua-Regular.ttf', '400'],
  ['GasoekOne', 'fonts/GasoekOne-Regular.ttf', '400'],
];
export const fontsReady = Promise.all(FONTS.map(([family, url, weight]) => loadFont({family, url: staticFile(url), weight})));

export const THEMES: Record<string, Theme> = {
  // 지금 것(비교용)
  blue: {font: 'Pretendard', weight: 700, tracking: -2, bg: '#F4F3EF', grid: '#E3E1DB', glow: 'rgba(255,255,255,0.92)', ink: '#16171B', mute: '#7B7D86', accent: '#2F5BEA', onAccent: '#FFFFFF', marker: '#FFE066', card: '#FFFFFF', stroke: '#FFFFFF'},
  // A 팝: 크림 + 코랄 + 민트 형광, 굵은 포스터 글꼴
  pop: {font: 'BlackHanSans', weight: 400, tracking: 0, bg: '#FFF4E2', grid: '#F2E3C8', glow: 'rgba(255,252,245,0.9)', ink: '#22180F', mute: '#8C7A66', accent: '#FF5A36', onAccent: '#FFFFFF', marker: '#9BF0C9', card: '#FFFFFF', stroke: '#FFFFFF'},
  // B 네온 밤: 남색 + 라임 + 보라, 단단한 고딕
  neon: {font: 'GothicA1', weight: 800, tracking: -2, bg: '#0D1024', grid: '#1B2042', glow: 'rgba(120,110,255,0.22)', ink: '#F4F5FF', mute: '#8F94B8', accent: '#C6FF3D', onAccent: '#0D1024', marker: '#6C5CE7', card: '#171B38', stroke: '#0D1024'},
  // C 산뜻: 연민트 + 초록 + 노랑, 둥근 글꼴
  fresh: {font: 'DoHyeon', weight: 400, tracking: 0, bg: '#EAF7F0', grid: '#D3EBDF', glow: 'rgba(255,255,255,0.85)', ink: '#10261C', mute: '#5F7D6E', accent: '#00A86B', onAccent: '#FFFFFF', marker: '#FFE14D', card: '#FFFFFF', stroke: '#FFFFFF'},
  // D 캔디: 연분홍 + 자주 + 하늘, 귀여운 글꼴
  candy: {font: 'Jua', weight: 400, tracking: 0, bg: '#FFF0F5', grid: '#F6DCE6', glow: 'rgba(255,255,255,0.9)', ink: '#2A1420', mute: '#9A7487', accent: '#E8368F', onAccent: '#FFFFFF', marker: '#A6E1FF', card: '#FFFFFF', stroke: '#FFFFFF'},
};

export const themeVars = (t: Theme): Record<string, string> => ({
  '--font': `${t.font}, Pretendard, sans-serif`, '--bg': t.bg, '--grid': t.grid, '--glow': t.glow, '--ink': t.ink,
  '--mute': t.mute, '--marker': t.marker, '--card': t.card, '--stroke': t.stroke, '--on-accent': t.onAccent,
});
