import { lazy, Suspense, useEffect, useRef, useState, type CSSProperties } from 'react';
import { addDays, fmtDate, type Fields, type Forecast, type History } from '../data';
import { Split } from '../motion';

const HeatSea = lazy(() => import('./HeatSea'));

const RAMP_P = 'linear-gradient(90deg,#0d3d45,#2a4548 25%,#7a3b31 50%,#b5443a 62.5%,#e35e3e 75%,#ff946b 87.5%,#ffe2d2)';
const RAMP_A = 'linear-gradient(90deg,#2b6bd1,#3d4447 50%,#e04848)';
const WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];

interface Props {
  f: Forecast; h: History; fields: Fields | null; lead: number; setLead: (v: number) => void;
  mode: number; setMode: (m: number) => void; selected: string; setSelected: (id: string) => void; webgl: boolean; go: boolean;
}

const d = (ms: number) => ({ ['--d' as string]: ms }) as CSSProperties;

export default function Hero({ f, h, fields, lead, setLead, mode, setMode, selected, setSelected, webgl, go }: Props) {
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

  const day = Math.round(lead);
  const months = WORDS[Math.min(12, Math.round(h.karnataka.late / 30.44))];
  const when = day === 0 ? <>Today · <b>{fmtDate(f.issued)}</b></> : <>Forecast for <b>{fmtDate(addDays(f.issued, day))}</b> · day {day}</>;
  const key = (e: React.KeyboardEvent<HTMLInputElement>) => {
    const jump: Record<string, number> = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 7, PageDown: -7 };
    let v: number | null = null;
    if (e.key in jump) v = day + jump[e.key];
    if (e.key === 'Home') v = 0;
    if (e.key === 'End') v = 28;
    if (v == null) return;
    e.preventDefault();
    setPlaying(false);
    setLead(Math.max(0, Math.min(28, v)));
  };

  return (
    <section className={`hero${go ? ' in' : ''}`} id="top">
      <div className="hero-stage">
        {webgl && fields && (
          <Suspense fallback={null}>
            <HeatSea fields={fields} sites={f.sites} lead={lead} mode={mode} selected={selected} onSelect={setSelected} start={go}
              label={`3D map of the Arabian Sea. ${day === 0 ? 'Today' : `Day ${day}`}: colour shows the chance of heatwave conditions; height shows the temperature anomaly.`} />
          </Suspense>
        )}
        {!webgl && <div className="hero-fallback"><img src="outlook.png" alt="Maps of the chance of heatwave conditions at 7, 14, 21 and 28 days" /></div>}
      </div>

      <div className="hero-copy">
        <div className="wrap">
          <div className="copy">
            <p className="kicker fx" style={d(0)}>Marine-heatwave forecasts for India's west coast</p>
            <h1><Split text={`${months} months a year in a heatwave`} delay={120} /></h1>
            <p className="lede fx" style={d(620)}>
              That is how long the sea off Karnataka has spent in heatwave conditions each year since 2017, up from about {Math.round(h.karnataka.early)} days
              in the 1980s. KadalCast forecasts them four weeks ahead for {f.sites.length} fishing harbours.
            </p>
            <div className="ctas fx" style={d(780)}>
              <a className="pill solid" href="#harbours">See your harbour</a>
              <a className="pill" href="#how">How it works</a>
            </div>
          </div>
        </div>
      </div>

      <div className="hero-foot">
        <div className="wrap">
          <div className="key fx" style={d(1050)} aria-hidden="true">
            <span className="ramp" style={{ background: mode === 0 ? RAMP_P : RAMP_A }} />
            <span className="kt">{mode === 0 ? <><span>0%</span><span>50%</span><span>100%</span></> : <><span>−2.4 °C</span><span>0</span><span>+2.4 °C</span></>}</span>
            <span>{mode === 0 ? 'Colour: chance of heatwave conditions.' : 'Colour: sea temperature against normal.'} Height: temperature against normal.
              <span className="hint m"> Drag to turn, hover for numbers, Ctrl + scroll to zoom.</span>
              <span className="hint t"> Swipe sideways to turn, pinch to zoom, tap a pin.</span></span>
          </div>
          <div className="timeline fx" style={d(1150)}>
            <div className="tl-top">
              <span className="when" aria-live="polite">{when}</span>
              <span className="seg" role="group" aria-label="Map colour shows">
                <button type="button" aria-pressed={mode === 0} onClick={() => setMode(0)}>Chance</button>
                <button type="button" aria-pressed={mode === 1} onClick={() => setMode(1)}>Temperature</button>
              </span>
            </div>
            <div className="tl-row">
              <button className="play" type="button" aria-label={playing ? 'Pause' : 'Play the 4-week forecast'}
                onClick={() => { if (!playing && lead >= 27.9) setLead(0); setPlaying(!playing); }}>
                {playing ? <svg viewBox="0 0 16 16"><rect x="3" y="2" width="4" height="12" rx="1" /><rect x="9" y="2" width="4" height="12" rx="1" /></svg>
                  : <svg viewBox="0 0 16 16"><path d="M4 2.5v11l9.5-5.5z" /></svg>}
              </button>
              <div>
                <label className="sr" htmlFor="lead">Forecast day</label>
                <input id="lead" className="range" type="range" min={0} max={28} step="any" value={lead}
                  aria-valuetext={day === 0 ? 'Today' : `Day ${day}, ${fmtDate(addDays(f.issued, day))}`}
                  style={{ ['--p' as string]: `${(lead / 28) * 100}%` }} onKeyDown={key}
                  onChange={(e) => { setPlaying(false); setLead(Math.round(Number(e.target.value))); }} />
                <div className="marks"><span>Today</span><span>Week 1</span><span>Week 2</span><span>Week 3</span><span>Week 4</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
