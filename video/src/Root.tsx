import {Composition} from 'remotion';
import {Short} from './Short';
import type {ShortProps} from './types';
import {sampleProps} from './sample';
import './ui/theme';

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Short"
    component={Short}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={sampleProps.durationInFrames}
    defaultProps={sampleProps as ShortProps}
    calculateMetadata={({props}) => ({durationInFrames: props.durationInFrames})}
  />
);
