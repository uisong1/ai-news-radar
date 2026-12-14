import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Seg} from '../types';
import {pop} from '../ui/anim';
import {Marked} from '../ui/Marked';
import {FONT, INK, CARD} from '../ui/theme';

/** 줄마다 아래에서 올라오는 큰 글. 장면 중간부터 아주 천천히 커져 정지 화면을 피한다. */
export const Lines: React.FC<{lines: Seg[][]; accent: string; size: number; top: number; family?: string; weight?: number}> = ({
  lines, accent, size, top, family = FONT, weight,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const drift = interpolate(frame, [0, durationInFrames], [1, 1.05]);
  // 긴 줄은 띄어쓰기에서 줄바꿈(keep-all)되므로, 한 줄에 최소 PER_LINE자는 들어가게만 줄인다.
  const PER_LINE = 8;
  const longest = Math.max(1, ...lines.map((segs) => segs.map((x) => x.text).join('').length));
  const fit = Math.min(size, Math.floor(900 / (Math.min(longest, PER_LINE) * (family === FONT ? 0.98 : 0.8))));
  return (
    <div style={{position: 'absolute', top, left: 70, right: 70, textAlign: 'center', transform: `scale(${drift})`}}>
      {lines.map((segs, i) => {
        const s = pop(frame, fps, 0.08 + i * 0.12);
        return (
          <div key={i} style={{fontFamily: family, fontWeight: weight ?? ('var(--weight)' as unknown as number), fontSize: fit, lineHeight: 1.22, wordBreak: 'keep-all', letterSpacing: family === FONT ? 'var(--tracking)' : 0, color: INK, opacity: s, transform: `translateY(${(1 - s) * 60}px)`}}>
            <Marked segs={segs} accent={accent} markAt={0.45 + i * 0.12} />
          </div>
        );
      })}
    </div>
  );
};

export const NotePill: React.FC<{text: string; accent: string; top: number; delay?: number}> = ({text, accent, top, delay = 0.6}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = pop(frame, fps, delay);
  return (
    <div style={{position: 'absolute', top, left: 0, right: 0, display: 'flex', justifyContent: 'center', opacity: s}}>
      <div style={{fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 38, color: accent, border: `4px solid ${accent}`, borderRadius: 40, padding: '10px 30px', background: CARD}}>{text}</div>
    </div>
  );
};

export const plain = (segs: Seg[]) => segs.map((s) => s.text).join('');
