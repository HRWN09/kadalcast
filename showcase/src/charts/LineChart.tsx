import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { useInView } from '../motion';

export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [w, setW] = useState(600);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export interface Series {
  id: string; label: string; color: string; dash?: string; width?: number;
  x: number[]; y: (number | null)[]; band?: { lo: number[]; hi: number[] };
}

interface Props {
  series: Series[]; height?: number; yMin?: number; yMax?: number; xMin?: number; xMax?: number;
  xTicks: number[]; xFmt?: (x: number) => string; yTicks: number[]; yFmt?: (y: number) => string;
  tipX?: (x: number) => string; tipY?: (y: number) => string; zero?: boolean; endLabels?: boolean; ariaLabel: string;
  marker?: number; animKey?: string;
}

export default function LineChart(p: Props) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const drawn = useInView(ref);
  const [hx, setHx] = useState<number | null>(null);
  const H = p.height ?? 280;
  const showEnd = p.endLabels !== false && w >= 480; // on phones the legend above carries identity
  const m = { l: 44, r: showEnd ? Math.min(150, w * 0.26) : 16, t: 12, b: 30 };
  const xs = p.series.flatMap((s) => s.x);
  const x0 = p.xMin ?? Math.min(...xs), x1 = p.xMax ?? Math.max(...xs);
  const ys = p.series.flatMap((s) => [...s.y.filter((v): v is number => v != null), ...(s.band ? [...s.band.lo, ...s.band.hi] : [])]);
  const y0 = p.yMin ?? Math.min(...ys), y1 = p.yMax ?? Math.max(...ys);
  const X = (x: number) => m.l + ((x - x0) / (x1 - x0 || 1)) * (w - m.l - m.r);
  const Y = (y: number) => m.t + (1 - (y - y0) / (y1 - y0 || 1)) * (H - m.t - m.b);
  const xFmt = p.xFmt ?? String, yFmt = p.yFmt ?? String;
  const span = (w - m.l - m.r) / Math.max(1, p.xTicks.length - 1);
  const every = span < 46 ? Math.ceil(46 / span) : 1;
  const xTicks = p.xTicks.filter((_, i) => i % every === 0);

  const paths = useMemo(() => p.series.map((s) => {
    let d = '', pen = false;
    s.x.forEach((x, i) => {
      const v = s.y[i];
      if (v == null) { pen = false; return; }
      d += `${pen ? 'L' : 'M'}${X(x).toFixed(1)},${Y(v).toFixed(1)}`;
      pen = true;
    });
    let band = '';
    if (s.band) {
      band = s.x.map((x, i) => `${i ? 'L' : 'M'}${X(x).toFixed(1)},${Y(s.band!.hi[i]).toFixed(1)}`).join('') +
        [...s.x].reverse().map((x, j) => { const i = s.x.length - 1 - j; return `L${X(x).toFixed(1)},${Y(s.band!.lo[i]).toFixed(1)}`; }).join('') + 'Z';
    }
    return { s, d, band };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [p.series, w, x0, x1, y0, y1, H]);

  // direct end labels, nudged apart so they never collide
  const ends = useMemo(() => {
    const e = p.series.map((s) => {
      let i = s.y.length - 1;
      while (i >= 0 && s.y[i] == null) i--;
      return i < 0 ? null : { s, x: X(s.x[i]), y: Y(s.y[i] as number) };
    }).filter((v): v is NonNullable<typeof v> => !!v).sort((a, b) => a.y - b.y);
    for (let i = 1; i < e.length; i++) if (e[i].y - e[i - 1].y < 15) e[i].y = e[i - 1].y + 15;
    return e;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.series, w, x0, x1, y0, y1, H]);

  const allX = useMemo(() => [...new Set(xs)].sort((a, b) => a - b), [xs]);
  const onMove = (ev: React.PointerEvent<SVGRectElement>) => {
    const r = (ev.currentTarget as SVGRectElement).getBoundingClientRect();
    const xv = x0 + ((ev.clientX - r.left) / r.width) * (x1 - x0);
    let best = allX[0];
    for (const v of allX) if (Math.abs(v - xv) < Math.abs(best - xv)) best = v;
    setHx(best);
  };
  const tipRows = hx == null ? [] : p.series.map((s) => {
    const i = s.x.indexOf(hx);
    return i < 0 || s.y[i] == null ? null : { s, v: s.y[i] as number };
  }).filter((v): v is NonNullable<typeof v> => !!v);

  return (
    <div className={`chart${drawn ? ' drawn' : ''}`} ref={ref}>
      <svg width={w} height={H} role="img" aria-label={p.ariaLabel}>
        <g className="grid">
          {p.yTicks.map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={Y(t)} y2={Y(t)} />)}
        </g>
        {p.zero && y0 < 0 && <line x1={m.l} x2={w - m.r} y1={Y(0)} y2={Y(0)} stroke="#a9c9c3" strokeWidth={1} />}
        <g className="ax">
          {p.yTicks.map((t) => <text key={t} x={m.l - 8} y={Y(t) + 4} textAnchor="end">{yFmt(t)}</text>)}
          {xTicks.map((t) => <text key={t} x={X(t)} y={H - 8} textAnchor="middle">{xFmt(t)}</text>)}
        </g>
        {p.marker != null && <line x1={X(p.marker)} x2={X(p.marker)} y1={m.t} y2={H - m.b} stroke="#ff9a80" strokeDasharray="3 4" />}
        {paths.map(({ s, d, band }, i) => (
          <g key={`${s.id}-${p.animKey ?? ''}`} style={{ ['--i' as string]: i } as CSSProperties}>
            {band && <path className="fade" d={band} fill={s.color} fillOpacity={0.16} style={{ ['--fd' as string]: '.6s' } as CSSProperties} />}
            {s.dash ? <path className="fade" d={d} fill="none" stroke={s.color} strokeWidth={s.width ?? 2} strokeDasharray={s.dash} strokeLinejoin="round" strokeLinecap="round" />
              : <path className="ln" pathLength={1} d={d} fill="none" stroke={s.color} strokeWidth={s.width ?? 2} strokeLinejoin="round" strokeLinecap="round" />}
          </g>
        ))}
        {showEnd && ends.map((e) => (
          <g key={`${e.s.id}-${p.animKey ?? ''}`} className="fade" style={{ ['--fd' as string]: '1.1s' } as CSSProperties}>
            <circle cx={e.x} cy={Y(e.s.y[e.s.y.length - 1] ?? 0)} r={4} fill={e.s.color} stroke="#05262b" strokeWidth={2} />
            <text className="lbl" x={e.x + 8} y={e.y + 4}>{e.s.label}</text>
          </g>
        ))}
        {hx != null && <line x1={X(hx)} x2={X(hx)} y1={m.t} y2={H - m.b} stroke="#e9f4f1" strokeOpacity={0.35} />}
        {hx != null && tipRows.map((r) => <circle key={r.s.id} cx={X(hx)} cy={Y(r.v)} r={4} fill={r.s.color} stroke="#05262b" strokeWidth={2} />)}
        <rect x={m.l} y={m.t} width={Math.max(0, w - m.l - m.r)} height={H - m.t - m.b} fill="transparent"
          onPointerMove={onMove} onPointerLeave={() => setHx(null)} />
      </svg>
      {hx != null && tipRows.length > 0 && (
        <div className="ctip" style={{ left: Math.min(X(hx) + 12, w - 190), top: 8 }}>
          <b>{(p.tipX ?? xFmt)(hx)}</b>
          {tipRows.map((r) => <div key={r.s.id}><i style={{ background: r.s.color }} />{r.s.label}: <b>{(p.tipY ?? yFmt)(r.v)}</b></div>)}
        </div>
      )}
    </div>
  );
}

export function Keys({ items }: { items: { label: string; color: string; dash?: boolean }[] }) {
  return (
    <div className="keys">
      {items.map((k) => (
        <span key={k.label}><i style={{ background: k.dash ? `repeating-linear-gradient(90deg, ${k.color} 0 5px, transparent 5px 8px)` : k.color }} />{k.label}</span>
      ))}
    </div>
  );
}
