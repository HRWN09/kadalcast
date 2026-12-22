import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { addDays, fmtDate, LEVEL_KN, LEVEL_LABEL, weekMean, type Fields, type Forecast, type History, type Site, type Skill } from '../data';
import { showDay } from '../day';
import { REDUCED, Split } from '../motion';
import type { FrameInfo, Hover, Sea } from '../sea/engine';
import { Digits, type RollHandle } from '../Roll';
import Dock, { heatColor, type DockHandle } from './Dock';

const WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];
const RAMP_P = 'linear-gradient(90deg,#0d3d45,#2a4548 25%,#7a3b31 50%,#b5443a 62.5%,#e35e3e 75%,#ff946b 87.5%,#ffe2d2)';
const RAMP_A = 'linear-gradient(90deg,#2b6bd1,#3d4447 50%,#e04848)';
const d = (ms: number) => ({ ['--d' as string]: ms }) as CSSProperties;
const clamp = (v: number, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const span = (p: number, a: number, b: number) => clamp((p - a) / (b - a));

/** Forecast day the story shows at each point of the scroll: two weeks out, back to today, then all 28 days. */
function script(p: number) {
  if (p < 0.06) return 14;
  if (p < 0.21) return 14 * (1 - span(p, 0.06, 0.21));
  if (p < 0.43) return 0;
  if (p < 0.76) return p < 0.52 ? span(p, 0.43, 0.50) : 1 + 27 * span(p, 0.52, 0.76);
  return 28 - 14 * span(p, 0.78, 0.89);
}
/** How present each part of the story is: fades in over [a, b] and out over [c, d]. */
const WINDOWS = { hero: [-2, -1, 0.025, 0.095], now: [0.175, 0.24, 0.375, 0.43], month: [0.465, 0.525, 0.755, 0.80], harbour: [0.845, 0.905, 2, 3], dock: [-2, -1, 0.79, 0.85], legend: [-2, -1, 0.05, 0.11] } as const;
type Part = keyof typeof WINDOWS;
const presence = (k: Part, p: number) => { const [a, b, c, e] = WINDOWS[k]; return span(p, a, b) * (1 - span(p, c, e)); };

interface Props {
  f: Forecast; h: History; s: Skill; fields: Fields | null; selected: string; setSelected: (id: string) => void; webgl: boolean; go: boolean;
}

export default function Voyage({ f, h, s, fields, selected, setSelected, webgl, go }: Props) {
  const root = useRef<HTMLElement>(null), stage = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null);
  const sea = useRef<Sea | null>(null), dock = useRef<DockHandle>(null), label = useRef<HTMLDivElement>(null);
  const parts = useRef<Partial<Record<Part, HTMLElement | null>>>({});
  const numNow = useRef<HTMLDivElement>(null), numMonth = useRef<HTMLDivElement>(null), monthWhen = useRef<HTMLSpanElement>(null), card = useRef<HTMLDivElement>(null);
  const weeks = useRef<(RollHandle | null)[]>([]);
  const [live, setLive] = useState(false), [lost, setLost] = useState(false), [mode, setMode] = useState(0), [playing, setPlaying] = useState(false);
  const [hover, setHover] = useState<Hover | null>(null), [near, setNear] = useState<Site | null>(null);
  const site = f.sites.find((x) => x.id === selected) ?? f.sites[0];
  const story = webgl && !lost && !REDUCED;     // reduced motion and no-WebGL get one still screen; the facts follow as plain text
  const region = useMemo(() => f.regions.find((r) => /karnataka/i.test(r.id)) ?? f.regions[0], [f]);
  const regionDays = useMemo(() => [region.now * 100, ...region.p], [region]);
  const top = h.top_events?.[0], ongoing = !!top && top.end === h.data[1];

  // everything the frame loop reads, kept out of React's way
  const live$ = useRef({ manual: null as null | { day: number; p: number }, playing: false, count: 0, p: 0, week: [0, 0, 0, 0], regionDays, days: top?.duration_days ?? 0, site, dayShown: -1, mode: 0 });
  Object.assign(live$.current, { playing, regionDays, days: top?.duration_days ?? 0, site, mode });

  const frame = useCallback((i: FrameInfo) => {
    const S = sea.current, L = live$.current, el = root.current;
    if (!S || !el) return;
    const b = el.getBoundingClientRect(), p = story ? clamp(-b.top / Math.max(1, b.height - window.innerHeight)) : 0;
    L.p = p; S.setProgress(p);
    if (L.manual && Math.abs(p - L.manual.p) > 0.012) { L.manual = null; if (L.playing) setPlaying(false); }
    if (L.playing) {
      const next = Math.min(28, i.lead + i.dt * 3.4);
      L.manual = { day: next + 0.12, p }; if (next >= 27.95) setPlaying(false);
    }
    const want = L.manual ? L.manual.day : script(i.p);
    S.setTarget(want, L.playing ? 26 : L.manual ? 13 : i.p > 0.04 ? 9 : i.t < 7 ? 1.35 : 4);
    showDay(i.lead);
    dock.current?.frame(i.lead, i.dt);

    if (!REDUCED) for (const k of Object.keys(WINDOWS) as Part[]) {
      const n = parts.current[k]; if (!n) continue;
      const a = presence(k, i.p), was = n.dataset.a, now = a.toFixed(3);
      if (was !== now) { n.dataset.a = now; n.style.setProperty('--a', now); n.style.visibility = a < 0.004 ? 'hidden' : 'visible'; n.inert = a < 0.5; }
    }
    S.setScrim(Math.max(presence('hero', i.p), presence('now', i.p), presence('month', i.p)) * (window.innerWidth >= 900 ? 1 : 0),
      window.innerWidth >= 900 ? 0 : Math.max(presence('hero', i.p), presence('now', i.p), presence('month', i.p)));

    // "right now" is about how warm the water is, so the sea shows temperature there; dawn brightens near the coast
    const aNow = presence('now', i.p), aMonth = presence('month', i.p);
    S.setMode(aNow > 0.05 ? 1 : L.mode); S.setWarm(aNow > 0.05 ? 1 : presence('harbour', i.p) > 0.05 ? 0.015 : 0.03);

    // glass numerals
    if (aNow > 0.02) {
      L.count = Math.min(L.days, L.count + Math.max((L.days - L.count) * (1 - Math.exp(-i.dt * 2.8)), i.dt * 9)); // quick at first, and always lands
      S.setNumeral(numNow.current, { value: L.count, digits: String(L.days).length, align: 'left' }, aNow);
    } else { L.count = 0; }
    if (aMonth > 0.02) {
      const k = Math.floor(i.lead), v = L.regionDays[k] * (1 - (i.lead - k)) + L.regionDays[Math.min(28, k + 1)] * (i.lead - k);
      S.setNumeral(numMonth.current, { value: v, digits: 3, suffix: '%', align: 'left' }, aMonth);
      const dd = Math.round(i.lead);
      if (dd !== L.dayShown && monthWhen.current) { L.dayShown = dd; monthWhen.current.textContent = dd === 0 ? `Today, ${fmtDate(f.issued)}` : `Day ${dd}, ${fmtDate(addDays(f.issued, dd))}`; }
    }
    if (aNow <= 0.02 && aMonth <= 0.02) S.setNumeral(null, null);
    const aCard = presence('harbour', i.p);
    [0, 1, 2, 3].forEach((w) => { const to = aCard > 0.3 ? Math.round(weekMean(L.site.p, w)) : 0; const gap = to - L.week[w], by = Math.max(Math.abs(gap) * (1 - Math.exp(-i.dt * (4.2 - w * 0.4))), i.dt * 7); L.week[w] = Math.abs(gap) <= by ? to : L.week[w] + Math.sign(gap) * by; weeks.current[w]?.set(L.week[w]); });
    document.documentElement.classList.toggle('gl', b.bottom > 76);
  }, [f, story]);

  useEffect(() => {
    if (!webgl || lost || !fields || !go || !canvas.current || !stage.current) return;
    let off = false;
    const html = document.documentElement;
    import('../sea/engine').then(async (m) => {
      const relief = await m.loadRelief();
      if (off || !canvas.current || !stage.current) return;
      const q = /[?&]q=([012])/.exec(window.location.search);
      const S = sea.current = new m.Sea({
        canvas: canvas.current, stage: stage.current, fields, relief, sites: f.sites, reduced: REDUCED, quality: q ? Number(q[1]) : undefined,
        onFrame: frame, onHover: setHover, onPick: setSelected, onSite: setNear, onReady: () => setLive(true), onLost: () => { setLost(true); setLive(false); html.classList.remove('gl'); },
      });
      S.setLabel(label.current);
      const g = dock.current?.glass(), D = () => (REDUCED ? 1 : presence('dock', live$.current.p));
      const bar = () => (html.classList.contains('gl') ? 1 : 0);
      const find = (q0: string) => document.querySelector<HTMLElement>(q0);
      const items = [
        ...['.top .brand', '.top .nav', '.top .pill'].map((x, i) => ({ el: find(x), frost: 0.85, delay: 0.05 + i * 0.1, show: bar })),
        { el: find('.hero-copy .solid'), frost: 1, tint: 'coral' as const, delay: 0.35, show: () => presence('hero', live$.current.p) },
        { el: find('.hero-copy .ghost'), frost: 0.55, delay: 0.5, show: () => presence('hero', live$.current.p) },
        { el: card.current, frost: 0.95, show: () => presence('harbour', live$.current.p) },
        { el: label.current, frost: 0.9, show: () => Number(label.current?.style.opacity || 0) },
        ...(g ? [{ el: g.panel, frost: 0.92, delay: 0.7, show: D }, { el: g.orb, frost: 0, tint: 'lens' as const, delay: 1.0, show: D }, { el: g.thumb, frost: 0, tint: 'lens' as const, delay: 1.15, show: D }] : []),
      ].filter((x): x is typeof x & { el: HTMLElement } => !!x.el && x.el.offsetWidth > 0);
      S.setGlass(items);
    }).catch(() => setLost(true));
    return () => { off = true; sea.current?.dispose(); sea.current = null; html.classList.remove('gl'); };
    // the engine lives as long as the data does; selection and mode are pushed in below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webgl, lost, fields, go, f]);
  useEffect(() => { sea.current?.setSelected(site); }, [site, live]);

  const setDay = (v: number) => { setPlaying(false); live$.current.manual = { day: v, p: live$.current.p }; sea.current?.setTarget(v, 13); };
  const play = () => { const L = live$.current; if (!playing && (sea.current?.day ?? 0) > 27.5) L.manual = { day: 0, p: L.p }; setPlaying(!playing); };
  const months = WORDS[Math.min(12, Math.round(h.karnataka.late / 30.44))];
  const ours = s.models.unet?.arabian_sea.bss_vs_climatology[13] ?? 0;
  const gbm = s.models.gbm?.arabian_sea.bss_vs_climatology[s.models.gbm.leads.indexOf(14)] ?? 0;
  const part = (k: Part) => (n: HTMLElement | null) => { parts.current[k] = n; };

  return (
    <section className={`voyage${story ? ' story' : ''}`} id="top" ref={root}>
      <div className={`stage${go ? ' in' : ''}${live ? ' live' : ''}`} ref={stage}>
        {webgl && !lost && <canvas ref={canvas} className="sea" role="img"
          aria-label="3D view of the Arabian Sea with India's west coast and its mountains. Colour shows the chance of heatwave conditions, height shows how far the water is above its normal temperature. Harbours are marked with lights." />}
        {(!webgl || lost) && <div className="hero-fallback"><img src="outlook.png" alt="Maps of the chance of heatwave conditions at 7, 14, 21 and 28 days" /></div>}

        <div className="ch hero-copy" ref={part('hero')}>
          <p className="kicker fx" style={d(0)}>Marine-heatwave forecasts for India's west coast</p>
          <h1><Split text={`${months} months a year in a heatwave`} delay={140} /></h1>
          <p className="lede fx" style={d(680)}>
            That is how long the sea off Karnataka now spends in heatwave conditions each year, up from about {Math.round(h.karnataka.early)} days in the 1980s.
          </p>
          <div className="ctas fx" style={d(860)}>
            <a className="pill solid glass-coral" data-glass href="#harbours">See your harbour</a>
            <a className="pill ghost glass" data-glass href="#how">How it works</a>
          </div>
        </div>

        {story && (
          <>
            {top && (
              <div className="ch now" ref={part('now')}>
                <p className="kicker">Right now, off Karnataka</p>
                <div className="numeral" ref={numNow}><span className="sr">{top.duration_days}</span></div>
                <h2>{ongoing ? 'days and counting' : 'days, start to end'}</h2>
                <p className="lede">The longest marine heatwave here since 1982 began on {fmtDate(top.start)} and peaked {top.max_intensity_c.toFixed(1)} °C above normal.{ongoing ? ` It was still running on ${fmtDate(h.data[1])}.` : ''}</p>
              </div>
            )}
            <div className="ch month" ref={part('month')}>
              <p className="kicker"><span ref={monthWhen}>Today</span></p>
              <div className="numeral pc" ref={numMonth}><span className="sr">{region.p[13]} percent on day 14</span></div>
              <h2>chance of heatwave conditions on the Karnataka shelf</h2>
              <p className="lede">Keep scrolling to move through the next 28 days. Two weeks out the forecast scores {ours.toFixed(2)} on Brier skill; the best benchmark manages {gbm.toFixed(2)}.</p>
            </div>
            <div className="ch harbour" ref={part('harbour')}>
              <div className="hcardx glass-panel" data-glass ref={card}>
                <p className="kicker">Your harbour</p>
                <h2>{site.name} <span className="kn">{site.kn}</span></h2>
                <p className="now-line"><b>{site.sst.toFixed(1)} °C</b> today, {site.anom >= 0 ? '+' : ''}{site.anom.toFixed(1)} °C against normal. <span className={`lvl ${site.level}`}>{LEVEL_LABEL[site.level]} · <span className="kn">{LEVEL_KN[site.level]}</span></span></p>
                <ol className="wk4">
                  {[0, 1, 2, 3].map((w) => {
                    const v = Math.round(weekMean(site.p, w));
                    return <li key={w} style={{ ['--v' as string]: v / 100, ['--c' as string]: heatColor(v) }}><span className="sr">Week {w + 1}: {v} percent</span>
                      <b aria-hidden="true"><Digits ref={(x) => { weeks.current[w] = x; }} digits={3} /><small>%</small></b><i aria-hidden="true" /><span aria-hidden="true">week {w + 1}</span></li>;
                  })}
                </ol>
                <a className="pill solid glass-coral" href="#harbours">See all {f.sites.length} harbours</a>
              </div>
            </div>
          </>
        )}

        <div className="key fx" style={d(1500)} ref={part('legend')}>
          <span className="seg" role="group" aria-label="Sea colour shows">
            <button type="button" aria-pressed={mode === 0} onClick={() => setMode(0)}>Heatwave chance</button>
            <button type="button" aria-pressed={mode === 1} onClick={() => setMode(1)}>Temperature</button>
          </span>
          <span className="ramp" aria-hidden="true" style={{ background: mode === 0 ? RAMP_P : RAMP_A }} />
          <span className="kt" aria-hidden="true">{mode === 0 ? <><span>0%</span><span>50%</span><span>100%</span></> : <><span>−2.4 °C</span><span>normal</span><span>+2.4 °C</span></>}</span>
        </div>
        <div className="dockwrap fx" style={d(1250)} ref={part('dock')}>
          <Dock ref={dock} site={site} issued={f.issued} playing={playing} onPlay={play} onDay={setDay} />
        </div>
        <div className="pinlabel glass" data-glass ref={label} aria-hidden="true"><b>{(near ?? site).name}</b> <span className="kn">{(near ?? site).kn}</span></div>
        {hover && (
          <div className={`tip${hover.x > (stage.current?.clientWidth ?? 9999) - 280 ? ' flip' : ''}`} style={{ left: hover.x, top: hover.y }}>
            {hover.land ? 'Land' : <><b>{Math.round(hover.p * 100)}%</b> chance of heatwave conditions<br />{hover.anom >= 0 ? '+' : ''}{hover.anom.toFixed(1)} °C against normal<br /><span className="small">{hover.lat.toFixed(2)}°N {hover.lon.toFixed(2)}°E</span></>}
          </div>
        )}
      </div>
    </section>
  );
}
