import { useEffect, useState } from 'react';
import Harbours from './components/Harbours';
import History from './components/History';
import { Field, Footer, How, Strip } from './components/Sections';
import Skill from './components/Skill';
import Voyage from './components/Voyage';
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

  // Glass that answers the pointer: a soft sheen follows it across whichever control it is over.
  useEffect(() => {
    const move = (e: PointerEvent) => {
      const el = (e.target as Element | null)?.closest?.<HTMLElement>('.glass, .glass-coral, .sheen');
      if (!el) return;
      const b = el.getBoundingClientRect();
      el.style.setProperty('--gx', `${e.clientX - b.left}px`); el.style.setProperty('--gy', `${e.clientY - b.top}px`);
    };
    window.addEventListener('pointermove', move, { passive: true });
    return () => window.removeEventListener('pointermove', move);
  }, []);

  // One passive scroll listener, at most one update per frame.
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
          <a className="brand glass" data-glass href="#top"><b>KadalCast</b><span>ಕಡಲ್‌ಕಾಸ್ಟ್</span></a>
          <nav className="nav glass" data-glass aria-label="Sections">
            {NAV.map(([id, label]) => <a key={id} href={`#${id}`} className={active === id ? 'on' : undefined} aria-current={active === id ? 'true' : undefined}>{label}</a>)}
          </nav>
          <a className="pill glass" data-glass href="lite/" onClick={() => { try { localStorage.setItem('kc-mode', 'lite'); } catch { /* private mode */ } }}>
            <span className="long">Low-data version</span><span className="short">Lite version</span></a>
        </div>
        <i className="progress" aria-hidden="true" />
      </header>
      <main>
        <Voyage f={f} h={h} s={s} fields={fields} selected={selected} setSelected={setSelected} webgl={webgl} go={go} />
        {(REDUCED || !webgl) && <Strip f={f} h={h} s={s} />}
        <Harbours f={f} selected={selected} setSelected={setSelected} />
        <History h={h} />
        <Skill s={s} />
        <How />
        <Field />
      </main>
      <Footer f={f} />
    </>
  );
}
