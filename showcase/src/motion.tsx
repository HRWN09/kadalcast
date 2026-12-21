import { createElement, useEffect, useRef, useState, type CSSProperties, type ReactNode, type RefObject } from 'react';

/** Motion primitives. No animation library: one shared IntersectionObserver flips a class, CSS does the rest
 *  (opacity, transform and a short blur only, so the browser can run it off the main thread). */

export const REDUCED = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

let io: IntersectionObserver | null = null;
const subs = new Map<Element, () => void>();

function watch(el: Element, cb: () => void) {
  io ??= new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      subs.get(e.target)?.();
      subs.delete(e.target);
      io!.unobserve(e.target);
    }
  }, { rootMargin: '0px 0px -12% 0px', threshold: 0 });
  subs.set(el, cb);
  io.observe(el);
  return () => { subs.delete(el); io?.unobserve(el); };
}

/** True once the element has scrolled into view (and stays true). Always true under reduced motion. */
export function useInView(ref: RefObject<Element | null>) {
  const [seen, setSeen] = useState(REDUCED);
  useEffect(() => {
    if (seen || !ref.current) return;
    return watch(ref.current, () => setSeen(true));
  }, [ref, seen]);
  return seen;
}

interface RevealProps { as?: string; className?: string; style?: CSSProperties; id?: string; children: ReactNode }

/** Adds `in` to its element when it scrolls into view; children marked .fx / .w animate in from CSS. */
export function Reveal({ as = 'div', className = '', children, ...rest }: RevealProps) {
  const ref = useRef<HTMLElement>(null);
  const seen = useInView(ref);
  return createElement(as, { ref, className: `rv ${className}${seen ? ' in' : ''}`, ...rest }, children);
}

/** Splits a heading into words that rise out of a blur one after another. Screen readers get the plain text. */
export function Split({ text, delay = 0 }: { text: string; delay?: number }) {
  const words = text.split(' ');
  return (
    <>
      <span className="sr">{text}</span>
      <span aria-hidden="true">
        {words.map((w, i) => (
          <span key={i}><span className="w" style={{ ['--i' as string]: i, ['--d0' as string]: `${delay}ms` }}>{w}</span>{i < words.length - 1 ? ' ' : ''}</span>
        ))}
      </span>
    </>
  );
}

const easeOut = (t: number) => 1 - Math.pow(1 - t, 4);

/** Counts up to `to` once `run` is true. Width is reserved so nothing beside it moves. */
export function CountUp({ to, decimals = 0, run, dur = 1500, delay = 0 }: { to: number; decimals?: number; run: boolean; dur?: number; delay?: number }) {
  const [v, setV] = useState(REDUCED ? to : 0);
  useEffect(() => {
    if (!run || REDUCED) { if (REDUCED) setV(to); return; }
    let raf = 0, t0 = 0;
    const step = (t: number) => {
      if (!t0) t0 = t + delay;
      const k = Math.max(0, Math.min(1, (t - t0) / dur));
      setV(to * easeOut(k));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [run, to, dur, delay]);
  const final = to.toFixed(decimals);
  // the hidden final value holds the width; the live value sits on top of it
  return (
    <span className="count">
      <span className="ghost">{final}</span>
      <span className="live" aria-hidden="true">{v.toFixed(decimals)}</span>
    </span>
  );
}

/** Section heading: the title rises word by word, then the lede and anything else marked .fx follow. */
export function SectionHead({ title, children }: { title: string; children?: ReactNode }) {
  const ld = Math.min(900, title.split(' ').length * 45 + 220);
  return (
    <Reveal className="head" style={{ ['--ld' as string]: ld }}>
      <h2><Split text={title} /></h2>
      {children}
    </Reveal>
  );
}

export const delay = (ms: number) => ({ ['--d' as string]: ms }) as CSSProperties;
