import {interpolate, spring} from 'remotion';

/** delay(초) 뒤 0→1 스프링. */
export const pop = (frame: number, fps: number, delaySec = 0, damping = 14) =>
  spring({frame: frame - delaySec * fps, fps, config: {damping, mass: 0.6}});

/** 0→1 선형, 끝에서 멈춤. */
export const ramp = (frame: number, startF: number, endF: number) =>
  interpolate(frame, [startF, endF], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
