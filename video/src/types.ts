// Python(radar/motion/props.py)이 만드는 props 모양. 두 쪽을 같이 고친다.
export type Seg = {text: string; em: boolean};
export type Box = {x: number; y: number; w: number; h: number}; // 캡처 기준 0~1

export type Scene =
  | {type: 'hook'; from: number; duration: number; lines: Seg[][]; badge: string}
  | {type: 'text'; from: number; duration: number; lines: Seg[][]; note: string | null}
  | {type: 'screen'; from: number; duration: number; lines: Seg[][]; image: string; aspect: number; url: string; badge: string; note: string | null; box: Box | null}
  | {type: 'number'; from: number; duration: number; value: number; prefix: string; suffix: string; decimals: number; label: Seg[]}
  | {type: 'list'; from: number; duration: number; title: Seg[]; items: string[]}
  | {type: 'compare'; from: number; duration: number; left: string; right: string; title: Seg[]}
  | {type: 'outro'; from: number; duration: number; lines: Seg[][]; script: string};

export type Word = {text: string; startMs: number; endMs: number; em: boolean};

export type ShortProps = {
  durationInFrames: number;
  audio: string | null;
  accent: string;
  theme?: string; // ui/theme.ts THEMES 이름
  scenes: Scene[];
  words: Word[];
  source: string;
};
