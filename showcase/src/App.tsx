import { useEffect, useState } from 'react';
import Harbours from './components/Harbours';
import Hero from './components/Hero';
import History from './components/History';
import { Field, Footer, How, Strip } from './components/Sections';
import Skill from './components/Skill';
import { loadAll, loadFields, type Fields, type Forecast, type History as H, type Skill as S } from './data';
import { REDUCED } from './motion';

function hasWebGL() {
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch { return false; }
}

const NAV = [['harbours', 'Harbours'], ['history', '45 years'], ['skill', 'Does it work'], ['how', 'How'], ['field', 'In the field']] as const;

export function Splash() {
  return (
    <div className="splash" role="status">
      <b>KadalCast</b>
      <span>Loading today's sea forecast</span>
      <a href="lite/">Low-data version</a>
    </div>
  );
}

export default function App() {
  const [data, setData] = useState<{ f: Forecast; h: H; s: S } | null>(null);
  const [fields, setFields] = useState<Fields | null>(null);
  const [err, setErr] = useState('');
  const [lead, setLead] = useState(REDUCED ? 14 : 0);
  const [mode, setMode] = useState(0);
  const [selected, setSelected] = useState('malpe');
  const [webgl] = useState(hasWebGL);
  const [go, setGo] = useState(false);
  const [solid, setSolid] = useState(false);
  const [active, setActive] = useState('');

  useEffect(() => {
    loadAll().then(([f, h, s]) => {
      setData({ f, h, s });
      if (webgl) loadFields(f.grid).then(setFields).catch(() => setFields(null));
    }).catch((e: Error) => setErr(e.message));
  }, [webgl]);

  // Start the entrance only once the web fonts are in, so words never re-flow mid-animation (capped at 0.9 s).
  useEffect(() => {
    if (!data) return;
    let off = false;
    const fonts = (document as Document & { fonts?: FontFaceSet }).fonts?.ready ?? Promise.resolve();
    Promise.race([fonts, new Promise((r) => setTimeout(r, 900))]).then(() => {
      requestAnimationFrame(() => { if (!off) setGo(true); });
    });
    return () => { off = true; };
  }, [data]);

  // Opening move: once the sea has risen, sweep the forecast from today to two weeks ahead.
  useEffect(() => {
    if (!fields || !go || REDUCED) return;
    let raf = 0, t0 = 0;
    const step = (t: number) => {
      if (!t0) t0 = t + 900;
      const k = Math.max(0, Math.min(1, (t - t0) / 2600));
      setLead(14 * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [fields, go]);

  // Header turns solid once the page leaves the top; one passive listener, at most one update per frame.
  useEffect(() => {
    let raf = 0;
    const on = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; setSolid(window.scrollY > 12); }); };
    on();
    window.addEventListener('scroll', on, { passive: true });
    return () => { window.removeEventListener('scroll', on); cancelAnimationFrame(raf); };
  }, []);

  // Highlight the section being read.
  useEffect(() => {
    if (!data) return;
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) setActive(e.target.id); }),
      { rootMargin: '-45% 0px -50% 0px' });
    NAV.forEach(([id]) => { const el = document.getElementById(id); if (el) io.observe(el); });
    const top = document.getElementById('top');
    if (top) io.observe(top);
    return () => io.disconnect();
  }, [data]);

  if (err) return <p className="band">Could not load the forecast ({err}). <a href="lite/">Open the low-data version</a>.</p>;
  if (!data) return <Splash />;
  const { f, h, s } = data;
  return (
    <>
      <header className={`top${solid ? ' solid' : ''}${go ? ' go' : ''}`}>
        <div className="wrap">
          <a className="brand" href="#top"><b>KadalCast</b><span>ಕಡಲ್‌ಕಾಸ್ಟ್</span></a>
          <nav className="nav" aria-label="Sections">
            {NAV.map(([id, label]) => <a key={id} href={`#${id}`} className={active === id ? 'on' : undefined} aria-current={active === id ? 'true' : undefined}>{label}</a>)}
          </nav>
          <a className="pill" href="lite/" onClick={() => { try { localStorage.setItem('kc-mode', 'lite'); } catch { /* private mode */ } }}>
            <span className="long">Low-data version</span><span className="short">Lite version</span></a>
        </div>
        <i className="progress" aria-hidden="true" />
      </header>
      <main>
        <Hero f={f} h={h} fields={fields} lead={lead} setLead={setLead} mode={mode} setMode={setMode}
          selected={selected} setSelected={setSelected} webgl={webgl} go={go} />
        <Strip f={f} h={h} s={s} />
        <Harbours f={f} lead={lead} selected={selected} setSelected={setSelected} />
        <History h={h} />
        <Skill s={s} />
        <How />
        <Field />
      </main>
      <Footer f={f} />
    </>
  );
}
