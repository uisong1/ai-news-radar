import {useCurrentFrame, useVideoConfig} from 'remotion';
import {pop} from './anim';
import {FONT, INK, CARD} from './theme';

/** 제품 이름 배지(로고 그림 대신 글자). connector면 아래로 선이 이어진다. */
export const Badge: React.FC<{text: string; accent: string; top: number; connector?: number; delay?: number}> = ({
  text, accent, top, connector = 0, delay = 0,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = pop(frame, fps, delay);
  return (
    <div style={{position: 'absolute', top, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
      <div
        style={{
          transform: `translateY(${(1 - s) * 30}px) scale(${0.9 + 0.1 * s})`,
          opacity: s,
          background: CARD,
          borderRadius: 22,
          padding: '20px 44px',
          fontFamily: FONT,
          fontWeight: 'var(--weight)' as unknown as number,
          fontSize: 46,
          letterSpacing: 2,
          color: INK,
          boxShadow: '0 12px 40px rgba(0,0,0,0.10)',
          border: `3px solid ${accent}22`,
        }}
      >
        {text}
      </div>
      {connector > 0 && <div style={{width: 4, height: connector * s, background: accent}} />}
    </div>
  );
};
