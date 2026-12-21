import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { addDays, fmtDate, type Fields, type Forecast, type History, type Skill } from '../data';

const HeatSea = lazy(() => import('./HeatSea'));

const RAMP_P = 'linear-gradient(90deg,#0d3d45,#2a4548 25%,#7a3b31 50%,#b5443a 62.5%,#e35e3e 75%,#ff946b 87.5%,#ffe2d2)';
const RAMP_A = 'linear-gradient(90deg,#2b6bd1,#3d4447 50%,#e04848)';

interface Props {
  f: Forecast; h: History; s: Skill; fields: Fields | null; lead: number; setLead: (v: number) => void;
  mode: number; setMode: (m: number) => void; selected: string; setSelected: (id: string) => void; webgl: boolean;
}

export default function Hero({ f, h, s, fields, lead, setLead, mode, setMode, selected, setSelected, webgl }: Props) {
  const [playing, setPlaying] = useState(false);
  const raf = useRef(0);
  const leadRef = useRef(lead);
  leadRef.current = lead;
  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const step = (t: number) => {
      const dt = (t - last) / 1000;
      last = t;
      let v = leadRef.current + dt * 3.2;
      if (v >= 28) { v = 28; setPlaying(false); }
      setLead(v);
      if (v < 28) raf.current = requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf.current);
  }, [playing, setLead]);

  const d = Math.round(lead);
  const top = h.top_events?.[0];
  const ongoing = top && top.end === f.window?.[1];
  const bss = (k: string) => s.models[k]?.arabian_sea.bss_vs_climatology;
  const ours = bss('unet')?.[13] ?? 0;
  const gbm = s.models.gbm ? bss('gbm')?.[s.models.gbm.leads.indexOf(14)] ?? 0 : 0;
  const when = d === 0 ? <>Today · satellite data of <b>{fmtDate(f.issued)}</b></> : <>Forecast for <b>{fmtDate(addDays(f.issued, d))}</b> · day {d}</>;
  const regionChips = f.regions.filter((r) => r.id !== 'arabian_sea').map((r) => {
    const v = d === 0 ? Math.round(r.now * 100) : r.p[d - 1];
    return <span className="chip" key={r.id}>{r.label} <b>{v}%</b></span>;
  });
  return (
    <section className="band hero" id="top">
      <div className="wrap">
        <div>
          <h1>The sea off Karnataka now spends four months a year in a heatwave</h1>
          <p className="lede">
            In the 1980s it was about {Math.round(h.karnataka.early)} days a year. KadalCast forecasts these marine heatwaves up to four weeks
            ahead for 20 fishing harbours on India's west coast, from 45 years of NOAA satellite sea temperatures and a deep-learning model.
          </p>
          <div className="figs">
            <div className="fig"><b className="num">{Math.round(h.karnataka.late)}<em>days</em></b><span>a year in a heatwave on the Karnataka shelf, 2017–2026</span></div>
            {top && <div className="fig"><b className="num">{top.duration_days}<em>days</em></b><span>{ongoing ? 'and counting: ' : ''}the {top.category.toLowerCase()} heatwave that began {fmtDate(top.start)}</span></div>}
            <div className="fig"><b className="num">{ours.toFixed(2)}</b><span>Brier skill two weeks ahead, against {gbm.toFixed(2)} for the best benchmark</span></div>
          </div>
          <div className="ctas">
            <a className="pill solid" href="#harbours">See your harbour</a>
            <a className="pill" href="lite/">Low-data phone version</a>
          </div>
        </div>
        <div>
          <div className="stage">
            <div className="view">
            {webgl && fields ? (
              <Suspense fallback={<div className="canvas-box" />}>
                <HeatSea fields={fields} sites={f.sites} lead={lead} mode={mode} selected={selected} onSelect={setSelected}
                  label={`3D map of the Arabian Sea. ${d === 0 ? 'Today' : `Day ${d}`}: shading shows the chance of heatwave conditions; height shows the temperature anomaly.`} />
              </Suspense>
            ) : (
              <div className="canvas-box fallback"><img src="outlook.png" alt="Maps of the chance of heatwave conditions at 7, 14, 21 and 28 days" /></div>
            )}
            <div className="hud">
              <span className="when">{when}</span>
              <span className="seg" role="group" aria-label="Map shows">
                <button type="button" aria-pressed={mode === 0} onClick={() => setMode(0)}>Heatwave chance</button>
                <button type="button" aria-pressed={mode === 1} onClick={() => setMode(1)}>Temperature anomaly</button>
              </span>
            </div>
            <div className="legend" aria-hidden="true">
              {mode === 0 ? 'Chance of heatwave conditions' : 'Sea temperature vs normal'}
              <div className="ramp" style={{ background: mode === 0 ? RAMP_P : RAMP_A }} />
              <div className="ticks">{mode === 0 ? <><span>0%</span><span>50%</span><span>100%</span></> : <><span>−2.4 °C</span><span>0</span><span>+2.4 °C</span></>}</div>
            </div>
            </div>
            <div className="scrub">
              <button className="play" type="button" aria-label={playing ? 'Pause' : 'Play the 4-week forecast'}
                onClick={() => { if (!playing && lead >= 27.9) setLead(0); setPlaying(!playing); }}>
                {playing ? <svg viewBox="0 0 16 16"><rect x="3" y="2" width="4" height="12" rx="1" /><rect x="9" y="2" width="4" height="12" rx="1" /></svg>
                  : <svg viewBox="0 0 16 16"><path d="M4 2.5v11l9.5-5.5z" /></svg>}
              </button>
              <div>
                <label className="small" htmlFor="lead" style={{ position: 'absolute', left: -9999 }}>Forecast day</label>
                <input id="lead" className="range" type="range" min={0} max={28} step={1} value={d}
                  onChange={(e) => { setPlaying(false); setLead(Number(e.target.value)); }} />
                <div className="marks"><span>Today</span><span>Week 1</span><span>Week 2</span><span>Week 3</span><span>Week 4</span></div>
              </div>
            </div>
          </div>
          <div className="regions">{regionChips}</div>
          <p className="small" style={{ marginTop: 8 }}>Drag to turn the sea, scroll or pinch to zoom, hover for a 25 km cell's numbers. Pins are fishing harbours and reefs.</p>
        </div>
      </div>
    </section>
  );
}
