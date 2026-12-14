import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Scene} from '../types';
import {pop, ramp} from '../ui/anim';
import {Badge} from '../ui/Badge';
import {Marked} from '../ui/Marked';
import {FONT, HAND, INK, MUTE, CARD} from '../ui/theme';
import {Window} from '../ui/Window';
import {Lines, NotePill} from './common';

type P<T extends Scene['type']> = {scene: Extract<Scene, {type: T}>; accent: string};

export const Hook: React.FC<P<'hook'>> = ({scene, accent}) => (
  <AbsoluteFill>
    {scene.badge && <Badge text={scene.badge} accent={accent} top={330} />}
    <Lines lines={scene.lines} accent={accent} size={124} top={560} />
  </AbsoluteFill>
);

export const Text: React.FC<P<'text'>> = ({scene, accent}) => (
  <AbsoluteFill>
    <Lines lines={scene.lines} accent={accent} size={100} top={520} />
    {scene.note && <NotePill text={scene.note} accent={accent} top={1180} />}
  </AbsoluteFill>
);

export const Screen: React.FC<P<'screen'>> = ({scene, accent}) => (
  <AbsoluteFill>
    <Badge text={scene.badge} accent={accent} top={180} connector={56} />
    <Window image={scene.image} url={scene.url} accent={accent} top={330} aspect={scene.aspect} box={scene.box} />
    {scene.note && <NotePill text={scene.note} accent={accent} top={1350} delay={0.9} />}
  </AbsoluteFill>
);

export const NumberScene: React.FC<P<'number'>> = ({scene, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = ramp(frame, 0.1 * fps, 1.1 * fps);
  const eased = 1 - Math.pow(1 - t, 3);
  const value = (scene.value * eased).toFixed(scene.decimals);
  const s = pop(frame, fps, 0);
  const l = pop(frame, fps, 0.5);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: 430, left: 0, right: 0, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, color: accent, transform: `scale(${0.8 + 0.2 * s})`}}>
        <span style={{fontSize: 120}}>{scene.prefix}</span>
        <span style={{fontSize: 330, letterSpacing: -10}}>{Number(value).toLocaleString('ko-KR', {minimumFractionDigits: scene.decimals})}</span>
        <span style={{fontSize: 130}}>{scene.suffix}</span>
      </div>
      <div style={{position: 'absolute', top: 900, left: 80, right: 80, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 80, color: INK, opacity: l, transform: `translateY(${(1 - l) * 40}px)`}}>
        <Marked segs={scene.label} accent={accent} markAt={0.9} />
      </div>
    </AbsoluteFill>
  );
};

export const List: React.FC<P<'list'>> = ({scene, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const h = pop(frame, fps, 0);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: 300, left: 80, right: 80, fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 84, color: INK, textAlign: 'center', opacity: h}}>
        <Marked segs={scene.title} accent={accent} />
      </div>
      {scene.items.map((item, i) => {
        const s = pop(frame, fps, 0.35 + i * 0.3);
        return (
          <div key={i} style={{position: 'absolute', top: 520 + i * 200, left: 110, right: 110, height: 160, background: CARD, borderRadius: 32, boxShadow: '0 18px 50px rgba(20,23,40,0.12)', display: 'flex', alignItems: 'center', gap: 34, padding: '0 40px', opacity: s, transform: `translateX(${(1 - s) * 120}px)`}}>
            <div style={{width: 76, height: 76, borderRadius: 38, background: accent, display: 'grid', placeItems: 'center', color: 'var(--on-accent)', fontSize: 48, fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, transform: `scale(${pop(frame, fps, 0.55 + i * 0.3, 10)})`}}>✓</div>
            <div style={{fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 60, color: INK}}>{item}</div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

export const Compare: React.FC<P<'compare'>> = ({scene, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const a = pop(frame, fps, 0.1);
  const b = pop(frame, fps, 0.5);
  const dim = ramp(frame, 1.0 * fps, 1.4 * fps);
  const card = (text: string, on: boolean, s: number, x: number) => (
    <div style={{position: 'absolute', top: 560, left: x, width: 420, height: 520, borderRadius: 36, background: on ? accent : CARD, color: on ? 'var(--on-accent)' : INK, boxShadow: '0 24px 60px rgba(20,23,40,0.15)', display: 'grid', placeItems: 'center', padding: 40, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 64, opacity: on ? s : s * (1 - 0.55 * dim), transform: `translateY(${(1 - s) * 80}px) scale(${on ? 1 + 0.06 * dim : 1 - 0.05 * dim})`}}>
      {text}
    </div>
  );
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: 330, left: 80, right: 80, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 84, color: INK}}>
        <Marked segs={scene.title} accent={accent} />
      </div>
      {card(scene.left, false, a, 90)}
      {card(scene.right, true, b, 570)}
      <div style={{position: 'absolute', top: 780, left: 490, width: 100, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 56, color: MUTE}}>vs</div>
    </AbsoluteFill>
  );
};

export const Outro: React.FC<P<'outro'>> = ({scene, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = pop(frame, fps, 0.7);
  const wobble = interpolate(frame, [0, 2 * fps], [-4, 0], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill>
      <Lines lines={scene.lines} accent={accent} size={96} top={480} />
      <div style={{position: 'absolute', top: 1000, left: 0, right: 0, textAlign: 'center', fontFamily: HAND, fontSize: 170, color: accent, opacity: s, transform: `rotate(${wobble}deg) scale(${0.8 + 0.2 * s})`}}>
        {scene.script}
      </div>
    </AbsoluteFill>
  );
};
