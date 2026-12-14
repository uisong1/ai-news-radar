import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {BG, LINE} from './theme';

const CELL = 72;

/** 밝은 모눈 배경. 아주 천천히 흐르고, 가운데가 밝다. 모서리에는 우리 표식(파란 +). */
export const Background: React.FC<{accent: string}> = ({accent}) => {
  const frame = useCurrentFrame();
  const shift = (frame * 0.4) % CELL;
  const plus = (x: number, y: number) => (
    <div key={`${x}-${y}`} style={{position: 'absolute', left: x, top: y, width: 44, height: 44}}>
      <div style={{position: 'absolute', left: 18, top: 0, width: 8, height: 44, background: accent, borderRadius: 4}} />
      <div style={{position: 'absolute', left: 0, top: 18, width: 44, height: 8, background: accent, borderRadius: 4}} />
    </div>
  );
  return (
    <AbsoluteFill style={{background: BG, overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${LINE} 2px, transparent 2px), linear-gradient(90deg, ${LINE} 2px, transparent 2px)`,
          backgroundSize: `${CELL}px ${CELL}px`,
          backgroundPosition: `0px ${shift}px`,
        }}
      />
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 42%, rgba(255,255,255,0.92), rgba(244,243,239,0) 68%)'}} />
      {[plus(56, 1800), plus(980, 1800), plus(56, 80), plus(980, 80)]}
    </AbsoluteFill>
  );
};
