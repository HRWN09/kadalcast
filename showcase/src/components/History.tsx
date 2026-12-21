import { useEffect, useRef, useState } from 'react';
import LineChart, { Keys } from '../charts/LineChart';
import { fmtDate, type History as H } from '../data';

const CAT_COLORS = ['', '#9b4a36', '#e2643f', '#ff9f80', '#ffe1d6'];
const CAT_NAMES = ['None', 'Moderate', 'Strong', 'Severe', 'Extreme'];
const MONTH_START = [1, 32, 61, 92, 122, 153, 183, 214, 245, 275, 306, 336];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function Calendar({ cal }: { cal: NonNullable<H['calendar']> }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);
  const L = 34, T = 18;
  useEffect(() => {
    const c = ref.current;
    if (!c) return;
    const draw = () => {
      const w = c.clientWidth, rows = cal.years.length;
      const cell = (w - L) / 366, rh = Math.max(5, Math.min(9, cell * 2.2));
      const h = T + rows * rh + 4;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      c.width = w * dpr; c.height = h * dpr; c.style.height = `${h}px`;
      const g = c.getContext('2d')!;
      g.scale(dpr, dpr);
      g.fillStyle = '#031c20'; g.fillRect(0, 0, w, h);
      g.font = '11px Inter Variable, system-ui, sans-serif'; g.fillStyle = '#7fa39d';
      MONTH_START.forEach((d, i) => g.fillText(MONTHS[i], L + (d - 1) * cell + 2, 12));
      cal.rows.forEach((row, r) => {
        const y = T + r * rh;
        if (cal.years[r] % 5 === 0) { g.fillStyle = '#7fa39d'; g.fillText(String(cal.years[r]), 0, y + rh - 1); }
        for (let d = 0; d < 366; d++) {
          const k = row.charCodeAt(d) - 48;
          if (k > 0) { g.fillStyle = CAT_COLORS[k]; g.fillRect(L + d * cell, y, Math.max(1, cell + 0.35), rh - 1); }
        }
      });
      (c as HTMLCanvasElement & { _geo?: object })._geo = { cell, rh, w };
    };
    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(c);
    return () => ro.disconnect();
  }, [cal]);
  const move = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = ref.current as (HTMLCanvasElement & { _geo?: { cell: number; rh: number; w: number } }) | null;
    if (!c?._geo) return;
    const b = c.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
    const d = Math.floor((x - L) / c._geo.cell), r = Math.floor((y - T) / c._geo.rh);
    if (d < 0 || d > 365 || r < 0 || r >= cal.years.length) { setTip(null); return; }
    const k = cal.rows[r].charCodeAt(d) - 48;
    const yr = cal.years[r];
    const leap = (yr % 4 === 0 && yr % 100 !== 0) || yr % 400 === 0;
    let doy = d + 1;
    if (!leap && doy === 60) { setTip(null); return; }
    if (!leap && doy > 60) doy -= 1;
    const date = new Date(Date.UTC(yr, 0, doy)).toISOString().slice(0, 10);
    setTip({ x, y, text: `${fmtDate(date)} · ${k > 0 ? CAT_NAMES[k] + ' heatwave' : k === 0 ? 'no heatwave' : 'no data'}` });
  };
  return (
    <div style={{ position: 'relative' }}>
      <canvas ref={ref} className="cal" onPointerMove={move} onPointerLeave={() => setTip(null)} role="img"
        aria-label="Calendar of every marine-heatwave day on the Karnataka shelf since 1982, one row per year, coloured by category" />
      {tip && <div className="ctip" style={{ left: Math.min(tip.x + 12, 9999), top: tip.y + 12 }}>{tip.text}</div>}
    </div>
  );
}

export default function History({ h }: { h: H }) {
  const ka = h.annual.karnataka_coast, as = h.annual.arabian_sea;
  const years = ka.years;
  const ticks = years.filter((y) => y % 5 === 0);
  return (
    <section className="band" id="history">
      <div className="wrap">
        <div className="head">
          <h2>Heatwave days on the Karnataka shelf rose from {Math.round(h.karnataka.early)} a year to {Math.round(h.karnataka.late)}</h2>
          <p className="lede">Every day since 1 January 1982 from NOAA's daily satellite record, judged against a fixed 1983–2012 normal with the standard Hobday et al. (2016) definition: warmer than 90% of past years for that date, five days or more.</p>
        </div>
        <div className="grid2">
          <div>
            <div className="big num">{Math.round(h.karnataka.late)}<em> days</em></div>
            <p className="muted" style={{ marginTop: 8 }}>a year in a heatwave on the Karnataka shelf in 2017–2026, roughly a third of the year</p>
            <div className="vs">
              <div><b className="num" style={{ fontSize: 28, fontFamily: 'var(--display)' }}>{Math.round(h.karnataka.early)}</b><p className="small">days a year in 1982–1991</p></div>
              <div><b className="num" style={{ fontSize: 28, fontFamily: 'var(--display)' }}>+{Math.round(h.karnataka.trend)}</b><p className="small">days a year, every decade</p></div>
              <div><b className="num" style={{ fontSize: 28, fontFamily: 'var(--display)' }}>{h.karnataka.events_early} → {h.karnataka.events_late}</b><p className="small">separate heatwaves, 1982–2003 vs 2004–2026</p></div>
              <div><b className="num" style={{ fontSize: 28, fontFamily: 'var(--display)' }}>{Math.round(h.arabian_sea.late)}</b><p className="small">days a year across the whole Arabian Sea now ({Math.round(h.arabian_sea.early)} in the 1980s)</p></div>
            </div>
          </div>
          <div className="card">
            <Keys items={[{ label: 'Karnataka shelf', color: 'var(--s1)' }, { label: 'Whole Arabian Sea', color: 'var(--s2)' }]} />
            <LineChart height={300} ariaLabel="Marine-heatwave days per year, 1982 to 2026"
              series={[
                { id: 'as', label: 'Arabian Sea', color: '#338ced', x: as.years, y: as.days },
                { id: 'ka', label: 'Karnataka', color: '#ec5a3a', width: 2.5, x: years, y: ka.days },
              ]}
              xTicks={ticks} yTicks={[0, 50, 100, 150, 200, 250]} yMin={0} yMax={270} tipY={(v) => `${Math.round(v)} days`}
              tipX={(v) => (v === years[years.length - 1] ? `${v} (to ${fmtDate(h.data[1], false)}, scaled)` : String(v))} />
          </div>
        </div>
        {h.calendar && (
          <div style={{ marginTop: 'clamp(28px, 4vw, 48px)' }}>
            <h3 style={{ marginBottom: 6 }}>Every heatwave day on the Karnataka shelf since 1982</h3>
            <div className="keys" style={{ marginBottom: 10 }}>
              {CAT_NAMES.slice(1).map((n, i) => <span key={n}><i style={{ background: CAT_COLORS[i + 1], height: 10, width: 10 }} />{n}</span>)}
            </div>
            <Calendar cal={h.calendar} />
          </div>
        )}
        {h.top_events && (
          <div style={{ marginTop: 'clamp(28px, 4vw, 48px)' }}>
            <h3 style={{ marginBottom: 10 }}>The six biggest heatwaves on the Karnataka shelf</h3>
            <div className="tbl"><table className="stack">
              <thead><tr><th>Began</th><th>Ended</th><th>Days</th><th>Peak above normal</th><th>Category</th></tr></thead>
              <tbody>{h.top_events.map((e) => (
                <tr key={e.start}><td data-l="Began">{fmtDate(e.start)}</td><td data-l="Ended">{e.end === h.data[1] ? 'still running' : fmtDate(e.end)}</td>
                  <td data-l="Days">{e.duration_days}</td><td data-l="Peak above normal">+{e.max_intensity_c.toFixed(1)} °C</td><td data-l="Category">{e.category}</td></tr>
              ))}</tbody>
            </table></div>
          </div>
        )}
      </div>
    </section>
  );
}
