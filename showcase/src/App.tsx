import { useEffect, useState } from 'react';
import Harbours from './components/Harbours';
import Hero from './components/Hero';
import History from './components/History';
import { Field, Footer, How } from './components/Sections';
import Skill from './components/Skill';
import { loadAll, loadFields, type Fields, type Forecast, type History as H, type Skill as S } from './data';

function hasWebGL() {
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch { return false; }
}

export default function App() {
  const [data, setData] = useState<{ f: Forecast; h: H; s: S } | null>(null);
  const [fields, setFields] = useState<Fields | null>(null);
  const [err, setErr] = useState('');
  const [lead, setLead] = useState(0);
  const [mode, setMode] = useState(0);
  const [selected, setSelected] = useState('malpe');
  const [webgl] = useState(hasWebGL);

  useEffect(() => {
    loadAll().then(([f, h, s]) => {
      setData({ f, h, s });
      if (webgl) loadFields(f.grid).then(setFields).catch(() => setFields(null));
    }).catch((e: Error) => setErr(e.message));
  }, [webgl]);

  // opening move: sweep from today to two weeks ahead, unless the reader prefers less motion
  useEffect(() => {
    if (!fields) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { setLead(14); return; }
    let raf = 0; const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 2600);
      setLead(14 * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [fields]);

  if (err) return <p className="band">Could not load the forecast ({err}). <a href="lite/">Open the low-data version</a>.</p>;
  if (!data) return <p className="band muted">Loading the forecast…</p>;
  const { f, h, s } = data;
  return (
    <>
      <header className="top">
        <div className="wrap">
          <a className="brand" href="#top"><b>KadalCast</b><span>ಕಡಲ್‌ಕಾಸ್ಟ್</span></a>
          <nav className="nav" aria-label="Sections">
            <a href="#harbours">Harbours</a><a href="#history">45 years</a><a href="#skill">Does it work</a><a href="#how">How</a><a href="#field">In the field</a>
          </nav>
          <a className="pill" href="lite/" onClick={() => { try { localStorage.setItem('kc-mode', 'lite'); } catch { /* private mode */ } }}>
            <span className="long">Low-data version</span><span className="short">Lite version</span></a>
        </div>
      </header>
      <main>
        <Hero f={f} h={h} s={s} fields={fields} lead={lead} setLead={setLead} mode={mode} setMode={setMode}
          selected={selected} setSelected={setSelected} webgl={webgl} />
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
