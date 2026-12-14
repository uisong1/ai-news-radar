import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Scene, ShortProps} from './types';
import {Background} from './ui/Background';
import {Captions} from './ui/Caption';
import {FONT, MUTE, THEMES, themeVars} from './ui/theme';
import {Compare, Hook, List, NumberScene, Outro, Screen, Text} from './scenes/Scenes';

const SceneView: React.FC<{scene: Scene; accent: string}> = ({scene, accent}) => {
  switch (scene.type) {
    case 'hook': return <Hook scene={scene} accent={accent} />;
    case 'text': return <Text scene={scene} accent={accent} />;
    case 'screen': return <Screen scene={scene} accent={accent} />;
    case 'number': return <NumberScene scene={scene} accent={accent} />;
    case 'list': return <List scene={scene} accent={accent} />;
    case 'compare': return <Compare scene={scene} accent={accent} />;
    case 'outro': return <Outro scene={scene} accent={accent} />;
  }
};

const Progress: React.FC<{accent: string}> = ({accent}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const w = interpolate(frame, [0, durationInFrames - 1], [0, 1080]);
  return <div style={{position: 'absolute', left: 0, bottom: 0, height: 12, width: w, background: accent}} />;
};

export const Short: React.FC<ShortProps> = ({audio, theme, scenes, words, source}) => {
  const t = THEMES[theme ?? ''] ?? THEMES.blue;
  const accent = t.accent;
  const vars = {...themeVars(t), '--weight': String(t.weight), '--tracking': `${t.tracking}px`} as React.CSSProperties;
  return (
  <AbsoluteFill style={vars}>
    <Background accent={accent} />
    {scenes.map((scene, i) => (
      <Sequence key={i} from={scene.from} durationInFrames={scene.duration}>
        <SceneView scene={scene} accent={accent} />
      </Sequence>
    ))}
    <Captions words={words} accent={accent} />
    {source && (
      <div style={{position: 'absolute', bottom: 150, left: 0, right: 0, textAlign: 'center', fontFamily: FONT, fontSize: 30, color: MUTE}}>{source}</div>
    )}
    <Progress accent={accent} />
    {audio && <Audio src={staticFile(audio)} />}
  </AbsoluteFill>
  );
};
