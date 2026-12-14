import {loadFont} from '@remotion/fonts';
import {staticFile} from 'remotion';

export const FONT = 'Pretendard';
export const HAND = 'NanumBrush';
export const INK = '#16171B';
export const MUTE = '#7B7D86';
export const BG = '#F4F3EF';
export const LINE = '#E3E1DB';
export const MARKER = '#FFE066';

export const fontsReady = Promise.all([
  loadFont({family: FONT, url: staticFile('fonts/Pretendard-Bold.otf'), weight: '700'}),
  loadFont({family: FONT, url: staticFile('fonts/Pretendard-Regular.otf'), weight: '400'}),
  loadFont({family: HAND, url: staticFile('fonts/NanumBrushScript-Regular.ttf'), weight: '400'}),
]);
