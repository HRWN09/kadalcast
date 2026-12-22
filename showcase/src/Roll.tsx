import { useEffect, useImperativeHandle, useMemo, useRef, type Ref } from 'react';
import { REDUCED } from './motion';
import { wheels } from './sea/numeral';

/** Odometer digits. Every wheel is a strip of 0-9 slid by a transform, so rolling never touches layout. */
export interface RollHandle { set: (v: number) => void }

const STRIP = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0'];

export function Digits({ ref, digits, decimals = 0, initial = 0, keep = 1 }: { ref?: Ref<RollHandle>; digits: number; decimals?: number; initial?: number; keep?: number }) {
  const box = useRef<HTMLSpanElement>(null);
  const set = useMemo(() => {
    let prev = NaN;
    return (value: number) => {
      const el = box.current;
      if (!el || Math.abs(value - prev) < 1e-4) return;
      prev = value;
      const v = value * 10 ** decimals, w = wheels(v, digits), cols = el.querySelectorAll<HTMLElement>('.wh');
      const shown = Math.max(keep + decimals, String(Math.floor(v + 0.5)).length);
      cols.forEach((c, k) => {
        const i = digits - 1 - k, on = i < shown;
        (c.firstElementChild as HTMLElement).style.transform = `translate3d(0, ${(-(w[i] % 10) / STRIP.length) * 100}%, 0)`;
        c.classList.toggle('off', !on);
      });
    };
  }, [digits, decimals, keep]);
  useImperativeHandle(ref, () => ({ set }), [set]);
  useEffect(() => { set(initial); }, [set, initial]);
  return (
    <span className="roll" ref={box} aria-hidden="true">
      {Array.from({ length: digits }, (_, k) => (
        <span key={k} className="rl">
          <span className="wh"><span>{STRIP.map((d, j) => <i key={j}>{d}</i>)}</span></span>
          {decimals > 0 && digits - 1 - k === decimals ? '.' : ''}
        </span>
      ))}
    </span>
  );
}

const ease = (t: number) => 1 - Math.pow(1 - t, 3.4);

/** Rolls up to `to` once `run` is true. Screen readers get the plain number. */
export function CountUp({ to, decimals = 0, run, dur = 1600, delay = 0 }: { to: number; decimals?: number; run: boolean; dur?: number; delay?: number }) {
  const h = useRef<RollHandle>(null);
  const digits = to.toFixed(decimals).replace('.', '').length;
  useEffect(() => {
    if (REDUCED) { h.current?.set(to); return; }
    if (!run) return;
    let raf = 0, t0 = 0;
    const step = (t: number) => {
      if (!t0) t0 = t + delay;
      const k = Math.max(0, Math.min(1, (t - t0) / dur));
      h.current?.set(to * ease(k));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [run, to, dur, delay]);
  return <><span className="sr">{to.toFixed(decimals)}</span><Digits ref={h} digits={digits} decimals={decimals} /></>;
}
