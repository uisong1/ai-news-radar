import {useCurrentFrame, useVideoConfig} from 'remotion';
import type {Seg} from '../types';
import {ramp} from './anim';
import {MARKER} from './theme';

/** 강조(em) 조각은 강조색 + 형광펜이 왼쪽에서 칠해진다. markAt초에 칠하기 시작. */
export const Marked: React.FC<{segs: Seg[]; accent: string; markAt?: number}> = ({segs, accent, markAt = 0.5}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const p = ramp(frame, markAt * fps, (markAt + 0.35) * fps);
  return (
    <>
      {segs.map((s, i) =>
        s.em ? (
          <span
            key={i}
            style={{
              color: accent,
              backgroundImage: `linear-gradient(transparent 58%, ${MARKER} 58%)`,
              backgroundRepeat: 'no-repeat',
              backgroundSize: `${p * 100}% 100%`,
            }}
          >
            {s.text}
          </span>
        ) : (
          <span key={i}>{s.text}</span>
        ),
      )}
    </>
  );
};
