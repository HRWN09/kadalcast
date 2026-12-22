import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react';
import { addDays, fmtDate, LEVEL_LABEL, type Site } from '../data';
import { Digits, type RollHandle } from '../Roll';

export interface DockHandle {
  frame: (lead: number, dt: number) => void;
  glass: () => { panel: HTMLElement; orb: HTMLElement; thumb: HTMLElement } | null;
}
interface Props {
  ref?: Ref<DockHandle>; site: Site; issued: string; playing: boolean;
  onPlay: () => void; onDay: (d: number) => void;
}

const HEAT: [number, number[]][] = [[0, [22, 78, 86]], [25, [64, 92, 94]], [50, [178, 86, 62]], [75, [246, 116, 80]], [100, [255, 218, 201]]];
export function heatColor(p: number, a = 1) { // same ramp as the sea
  for (let i = 1; i < HEAT.length; i++) if (p <= HEAT[i][0]) {
    const [x, c] = HEAT[i - 1], [y, d] = HEAT[i], t = (p - x) / (y - x);
    return `rgba(${c.map((v, j) => Math.round(v + (d[j] - v) * t)).join(',')},${a})`;
  }
  return `rgba(255,218,201,${a})`;
}
const PAD = 17; // half the thumb, so bar, thumb and pointer always line up
export const dayValues = (s: Site) => [s.level === 'none' ? 0 : 100, ...s.p];

/** The day selector: 29 bars of real chance that swell around a liquid thumb, with a rolling read-out. */
export default function Dock({ ref, site, issued, playing, onPlay, onDay }: Props) {
  const panel = useRef<HTMLDivElement>(null), orb = useRef<HTMLButtonElement>(null), thumb = useRef<HTMLSpanElement>(null);
  const cv = useRef<HTMLCanvasElement>(null), input = useRef<HTMLInputElement>(null), num = useRef<RollHandle>(null);
  const st = useRef({ v: dayValues(site), to: dayValues(site), w: 0, h: 0, shown: -1, lead: 14, day: -1, key: '' });
  const [day, setDay] = useState(14);
  useEffect(() => { st.current.to = dayValues(site); st.current.key = ''; }, [site]);
  useEffect(() => {
    const c = cv.current!, ro = new ResizeObserver(() => {
      const d = Math.min(2.5, window.devicePixelRatio || 1);
      st.current.w = c.clientWidth; st.current.h = c.clientHeight; c.width = Math.round(c.clientWidth * d); c.height = Math.round(c.clientHeight * d); st.current.key = '';
    });
    ro.observe(c); return () => ro.disconnect();
  }, []);

  const draw = (lead: number, dt: number) => {
    const s = st.current, c = cv.current; if (!c || !s.w) return;
    let moving = 0;
    for (let i = 0; i < 29; i++) { const g = s.to[i] - s.v[i]; s.v[i] += g * (1 - Math.exp(-dt * 7)); moving += Math.abs(g); }
    const key = `${lead.toFixed(3)}|${moving > 0.2}`;
    if (key === s.key && moving <= 0.2) return;
    s.key = key;
    const g = c.getContext('2d')!, d = c.width / s.w, W = s.w - PAD * 2, H = s.h, base = H - 3, top = 7;
    g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, s.w, H);
    const gap = W / 28;
    for (let i = 0; i < 29; i++) {
      const near = Math.exp(-Math.pow((i - lead) / 1.35, 2)), x = PAD + i * gap + Math.tanh((i - lead) * 0.9) * near * gap * 0.55;
      const w = Math.min(gap * 0.52, 5.5) + near * 3.2, h = Math.max(3, (s.v[i] / 100) * (base - top) * (0.84 + near * 0.16)), past = i <= lead + 0.5;
      g.fillStyle = heatColor(s.v[i], past ? 1 : 0.42 + near * 0.58);
      if (near > 0.25) { g.shadowColor = heatColor(s.v[i], 0.75 * near); g.shadowBlur = 12 * near; }
      g.beginPath(); g.roundRect(x - w / 2, base - h, w, h, w / 2); g.fill(); g.shadowBlur = 0;
    }
    if (thumb.current) thumb.current.style.transform = `translate3d(${(PAD + lead * gap - 17).toFixed(2)}px, 0, 0)`;
    const k = Math.floor(lead), f = lead - k, val = s.v[k] * (1 - f) + s.v[Math.min(28, k + 1)] * f;
    num.current?.set(Math.round((lead < 1 ? s.v[1] : val) * 100) / 100);
    const r = Math.round(lead);
    if (r !== s.day) { s.day = r; setDay(r); }
    if (input.current && document.activeElement !== input.current) input.current.value = String(lead);
  };
  useImperativeHandle(ref, () => ({ frame: draw, glass: () => (panel.current && orb.current && thumb.current ? { panel: panel.current, orb: orb.current, thumb: thumb.current } : null) }));

  const key = (e: React.KeyboardEvent<HTMLInputElement>) => {
    const jump: Record<string, number> = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 7, PageDown: -7 };
    const v = e.key in jump ? day + jump[e.key] : e.key === 'Home' ? 0 : e.key === 'End' ? 28 : null;
    if (v == null) return;
    e.preventDefault(); const n = Math.max(0, Math.min(28, v)); e.currentTarget.value = String(n); onDay(n);
  };
  const date = fmtDate(addDays(issued, day)), chance = Math.round(dayValues(site)[day]);
  return (
    <div className="dock glass-panel" data-glass ref={panel} role="group" aria-label="Forecast day">
      <button className="orb glass" data-glass ref={orb} type="button" aria-label={playing ? 'Pause' : 'Play the four-week forecast'} onClick={onPlay}>
        <svg viewBox="0 0 20 20" aria-hidden="true">{playing ? <path d="M6 4h2.6v12H6zM11.4 4H14v12h-2.6z" /> : <path d="M6.2 3.6v12.8L16.4 10z" />}</svg>
      </button>
      <div className="wave">
        <canvas ref={cv} aria-hidden="true" />
        <span className="thumb glass" data-glass ref={thumb} aria-hidden="true" />
        <input ref={input} type="range" min={0} max={28} step="any" defaultValue={14} aria-label="Forecast day"
          aria-valuetext={day === 0 ? `Today: ${site.name} is at level ${LEVEL_LABEL[site.level]}` : `Day ${day}, ${date}: ${chance} percent chance at ${site.name}`}
          onInput={(e) => onDay(Number(e.currentTarget.value))} onKeyDown={key} />
        <div className="marks" aria-hidden="true"><span>Today</span><span>1 wk</span><span>2 wk</span><span>3 wk</span><span>4 wk</span></div>
      </div>
      <div className="read" aria-hidden="true">
        <span className={`read-n${day === 0 ? ' obs' : ''}`}><span className="pc"><Digits ref={num} digits={3} /><small>%</small></span><span className={`lv lvl ${site.level}`}>{LEVEL_LABEL[site.level]}</span></span>
        <span className="read-l"><b>{site.name.replace(/ \(.*\)/, '')}</b><span>{day === 0 ? 'observed today' : date}</span></span>
      </div>
    </div>
  );
}
