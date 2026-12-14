import {Img, interpolate, staticFile, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import type {Box} from '../types';
import {pop} from './anim';
import {FONT, CARD} from './theme';

const W = 900;
const BAR = 72;

/**
 * 맥 창 테두리 안의 공식 화면 캡처.
 * box가 있으면 0.7초부터 그 곳으로 카메라가 다가가고(확대), 강조 상자와 커서가 나온다.
 * box가 없으면 천천히 확대(켄 번스)만.
 */
export const Window: React.FC<{image: string; url: string; accent: string; top: number; aspect: number; box: Box | null; delay?: number}> = ({
  image, url, accent, top, aspect, box, delay = 0.15,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const s = pop(frame, fps, delay, 16);
  const imgH = W * aspect;
  const height = Math.min(1000, imgH + BAR);
  let scale: number;
  let ox = 50;
  let oy = 0;
  if (box) {
    scale = interpolate(frame, [0.7 * fps, 1.5 * fps], [1, 1.55], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
    ox = ((box.x + box.w / 2) * W / W) * 100;
    oy = ((box.y + box.h / 2) * W / imgH) * 100;
  } else {
    scale = interpolate(frame, [0, durationInFrames], [1, 1.12]);
  }
  return (
    <div
      style={{
        position: 'absolute', top, left: (1080 - W) / 2, width: W, height,
        transform: `translateY(${(1 - s) * 80}px) scale(${0.92 + 0.08 * s})`, opacity: s,
        background: CARD, borderRadius: 32, overflow: 'hidden',
        boxShadow: `0 40px 90px rgba(20,23,40,0.22), 0 0 0 3px ${accent}33, 0 0 60px ${accent}22`,
      }}
    >
      <div style={{height: BAR, background: '#F1F2F5', display: 'flex', alignItems: 'center', gap: 14, padding: '0 26px'}}>
        {['#FF5F57', '#FEBC2E', '#28C840'].map((c) => (
          <div key={c} style={{width: 22, height: 22, borderRadius: 11, background: c}} />
        ))}
        <div style={{marginLeft: 24, background: CARD, borderRadius: 12, padding: '8px 24px', fontFamily: FONT, fontSize: 26, color: '#555', whiteSpace: 'nowrap', overflow: 'hidden', maxWidth: 640}}>
          {url}
        </div>
      </div>
      <div style={{position: 'relative', width: W, height: height - BAR, overflow: 'hidden'}}>
        <div style={{position: 'absolute', left: 0, top: 0, width: W, height: imgH, transform: `scale(${scale})`, transformOrigin: `${ox}% ${oy}%`}}>
          <Img src={staticFile(image)} style={{width: W, height: imgH, display: 'block'}} />
          {box && <Highlight box={box} accent={accent} />}
        </div>
      </div>
    </div>
  );
};

/** box는 '너비 기준' 좌표(props.py가 바꿔 줌). */
const Highlight: React.FC<{box: Box; accent: string}> = ({box, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = pop(frame, fps, 1.5, 12);
  const c = pop(frame, fps, 1.2, 20);
  const x = box.x * W, y = box.y * W, w = box.w * W, h = box.h * W;
  const cx = interpolate(c, [0, 1], [x + w + 160, x + w * 0.72]);
  const cy = interpolate(c, [0, 1], [y + h + 220, y + h * 0.62]);
  return (
    <>
      <div style={{position: 'absolute', left: x - 8, top: y - 8, width: w + 16, height: h + 16, border: `6px solid ${accent}`, borderRadius: 14, background: `${accent}14`, opacity: s, transform: `scale(${1.12 - 0.12 * s})`}} />
      <svg style={{position: 'absolute', left: cx, top: cy, opacity: c}} width="40" height="52" viewBox="0 0 28 36">
        <path d="M2 2 L2 28 L9 21 L14 33 L19 31 L14 19 L24 19 Z" fill="#111" stroke="#fff" strokeWidth="2" strokeLinejoin="round" />
      </svg>
    </>
  );
};
