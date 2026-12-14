import {Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Word} from '../types';
import {pop} from './anim';
import {FONT, INK} from './theme';

const MAX_CHARS = 9; // 한 번에 보이는 글자 수(공백 제외). 참고 영상처럼 한두 단어씩.

type Page = {words: Word[]; startMs: number; endMs: number};

export const toPages = (words: Word[]): Page[] => {
  const pages: Page[] = [];
  let cur: Word[] = [];
  let len = 0;
  for (const w of words) {
    const n = w.text.replace(/\s/g, '').length;
    if (cur.length && (len + n > MAX_CHARS || /[.?!,]$/.test(cur[cur.length - 1].text))) {
      pages.push({words: cur, startMs: cur[0].startMs, endMs: cur[cur.length - 1].endMs});
      cur = [];
      len = 0;
    }
    cur.push(w);
    len += n;
  }
  if (cur.length) pages.push({words: cur, startMs: cur[0].startMs, endMs: cur[cur.length - 1].endMs});
  return pages;
};

/** 화면 아래 큰 자막. 핵심 단어는 강조색. 페이지마다 살짝 튀어나온다. */
export const Captions: React.FC<{words: Word[]; accent: string}> = ({words, accent}) => {
  const {fps} = useVideoConfig();
  const pages = toPages(words);
  return (
    <>
      {pages.map((p, i) => {
        const from = Math.round((p.startMs / 1000) * fps);
        const next = pages[i + 1];
        const to = Math.round(((next ? next.startMs : p.endMs + 300) / 1000) * fps);
        if (to <= from) return null;
        return (
          <Sequence key={i} from={from} durationInFrames={to - from} layout="none">
            <CaptionPage page={p} accent={accent} />
          </Sequence>
        );
      })}
    </>
  );
};

const CaptionPage: React.FC<{page: Page; accent: string}> = ({page, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = pop(frame, fps, 0, 12);
  const S = 'var(--stroke)';
  const stroke = `0 5px 0 ${S}, 0 -5px 0 ${S}, 5px 0 0 ${S}, -5px 0 0 ${S}, 4px 4px 0 ${S}, -4px -4px 0 ${S}, 4px -4px 0 ${S}, -4px 4px 0 ${S}, 0 14px 30px rgba(0,0,0,0.18)`;
  return (
    <div style={{position: 'absolute', left: 40, right: 40, top: 1440, textAlign: 'center', fontFamily: FONT, fontWeight: 'var(--weight)' as unknown as number, fontSize: 104, letterSpacing: 'var(--tracking)', wordBreak: 'keep-all', color: INK, textShadow: stroke, transform: `scale(${0.85 + 0.15 * s})`, opacity: Math.min(1, s * 1.5)}}>
      {page.words.map((w, i) => (
        <span key={i} style={{color: w.em ? accent : INK}}>
          {w.text}
          {i < page.words.length - 1 ? ' ' : ''}
        </span>
      ))}
    </div>
  );
};
