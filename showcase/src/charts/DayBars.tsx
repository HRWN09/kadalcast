import { useState, type CSSProperties } from 'react';
import { useWidth } from './LineChart';
import { useInView } from '../motion';
import { addDays, fmtDate } from '../data';

/** 28 daily probability bars (heatwave chance, with the Alert-or-higher part inside), current lead highlighted. */
export default function DayBars({ p, pa, issued, lead }: { p: number[]; pa: number[]; issued: string; lead: number }) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const drawn = useInView(ref);
  const [hi, setHi] = useState<number | null>(null);
  const H = 150, m = { l: 34, r: 6, t: 8, b: 24 };
  const bw = (w - m.l - m.r) / 28;
  const Y = (v: number) => m.t + (1 - v / 100) * (H - m.t - m.b);
  return (
    <div className={`chart${drawn ? ' drawn' : ''}`} ref={ref}>
      <svg width={w} height={H} role="img" aria-label="Chance of heatwave conditions for each of the next 28 days">
        <g className="grid">{[0, 50, 100].map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={Y(t)} y2={Y(t)} />)}</g>
        <g className="ax">
          {[0, 50, 100].map((t) => <text key={t} x={m.l - 6} y={Y(t) + 4} textAnchor="end">{t}%</text>)}
          {[1, 7, 14, 21, 28].map((d) => <text key={d} x={m.l + (d - 0.5) * bw} y={H - 6} textAnchor="middle">{d === 1 ? 'day 1' : d}</text>)}
        </g>
        {p.map((v, i) => {
          const on = i + 1 === Math.round(lead) || hi === i;
          return (
            <g key={i} onPointerEnter={() => setHi(i)} onPointerLeave={() => setHi(null)}>
              <rect className="bar" style={{ ['--i' as string]: i } as CSSProperties} x={m.l + i * bw + 1} y={Y(v)} width={Math.max(1, bw - 2)} height={Math.max(0, Y(0) - Y(v))} rx={2}
                fill={on ? '#ff9a80' : '#ec5a3a'} opacity={on ? 1 : 0.85} />
              <rect className="bar" style={{ ['--i' as string]: i } as CSSProperties} x={m.l + i * bw + 1} y={Y(pa[i])} width={Math.max(1, bw - 2)} height={Math.max(0, Y(0) - Y(pa[i]))} rx={2} fill="#7a1d12" />
              <rect x={m.l + i * bw} y={m.t} width={bw} height={H - m.t - m.b} fill="transparent" />
            </g>
          );
        })}
      </svg>
      {hi != null && (
        <div className="ctip" style={{ left: Math.min(m.l + hi * bw + 10, w - 200), top: 4 }}>
          <b>Day {hi + 1} · {fmtDate(addDays(issued, hi + 1), false)}</b>
          <div>Heatwave conditions: <b>{p[hi]}%</b></div>
          <div>Alert level or higher: <b>{pa[hi]}%</b></div>
        </div>
      )}
    </div>
  );
}
