import { useEffect, useState } from 'react';
import { delay, Reveal, SectionHead } from '../motion';
import DayBars from '../charts/DayBars';
import LineChart, { Keys } from '../charts/LineChart';
import { addDays, fmtDate, LEVEL_KN, LEVEL_LABEL, weekMean, type Forecast } from '../data';

function heatColor(p: number) {
  // same ramp as the map, as CSS
  const stops: [number, number[]][] = [[0, [13, 61, 69]], [25, [51, 74, 77]], [50, [168, 81, 60]], [75, [242, 113, 79]], [100, [255, 213, 195]]];
  for (let i = 1; i < stops.length; i++) {
    if (p <= stops[i][0]) {
      const [a, ca] = stops[i - 1], [b, cb] = stops[i], t = (p - a) / (b - a);
      return `rgb(${ca.map((v, j) => Math.round(v + (cb[j] - v) * t)).join(',')})`;
    }
  }
  return 'rgb(255,213,195)';
}

export default function Harbours({ f, lead, selected, setSelected }: { f: Forecast; lead: number; selected: string; setSelected: (id: string) => void }) {
  const [copied, setCopied] = useState('');
  const day = Math.round(lead);
  const ka = f.sites.filter((s) => s.state === 'Karnataka');
  const likely = ka.filter((s) => weekMean(s.p, 3) >= 50).length;
  const site = f.sites.find((s) => s.id === selected) ?? f.sites[0];
  const states = [...new Set(f.sites.map((s) => s.state))];
  const others = states.filter((st) => st !== 'Karnataka');
  const [showAll, setShowAll] = useState(true);
  useEffect(() => { setShowAll(window.matchMedia('(min-width: 981px)').matches); }, []);
  const x = Array.from({ length: 28 }, (_, i) => i + 1);
  const yt = niceTicks(Math.min(...site.lo, ...site.clim), Math.max(...site.hi, ...site.thrs));
  const copy = (t: string, key: string) => { navigator.clipboard?.writeText(t).then(() => setCopied(key)).catch(() => {}); };
  return (
    <section className="band deep" id="harbours">
      <div className="wrap">
        <SectionHead title={`${likely} of ${ka.length} Karnataka harbours are more likely than not to be in a heatwave by week four`}>
          <p className="lede fx">Chance of heatwave conditions at the sea off each harbour, week by week, from the forecast issued with satellite data of {fmtDate(f.issued)}. Pick a harbour for its daily outlook and a ready-to-forward SMS bulletin.</p>
          <p className="regions fx" style={delay(120)}>
            <span className="small">Whole-region chance, {day === 0 ? 'today' : `day ${day} (${fmtDate(addDays(f.issued, day), false)})`}:</span>
            {f.regions.filter((r) => r.id !== 'arabian_sea').map((r) => (
              <span className="chip" key={r.id}>{r.label} <b>{day === 0 ? Math.round(r.now * 100) : r.p[day - 1]}%</b></span>
            ))}
          </p>
        </SectionHead>
        <div className="harb">
          <div>
            {['Karnataka', ...(showAll ? others : [])].map((st) => (
              <Reveal key={st}>
                <p className="group fx">{st}</p>
                <div className="hlist">
                  {f.sites.filter((s) => s.state === st).map((s, i) => (
                    <div className="fx" key={s.id} style={delay(60 + Math.min(i, 9) * 55)}>
                    <button type="button" className="hcard" aria-pressed={s.id === site.id} onClick={() => setSelected(s.id)}>
                      <span className="nm"><b>{s.name}</b><span className="kn">{s.kn}</span></span>
                      <span className={`lvl ${s.level}`}>Now: {LEVEL_LABEL[s.level]} · {s.sst.toFixed(1)} °C</span>
                      <span className="weeks">
                        {[0, 1, 2, 3].map((w) => {
                          const v = Math.round(weekMean(s.p, w));
                          return <span className="wk" key={w}><i style={{ ['--h' as string]: `${v}%`, ['--heat' as string]: heatColor(v) }} /><span>W{w + 1}<b>{v}%</b></span></span>;
                        })}
                      </span>
                    </button>
                    </div>
                  ))}
                </div>
              </Reveal>
            ))}
            <button type="button" className="pill" style={{ marginTop: 14 }} aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
              {showAll ? 'Show Karnataka only' : `Show all ${f.sites.length} harbours (${others.join(', ')})`}
            </button>
          </div>
          <Reveal className="card detail fx" style={delay(180)}>
            <div aria-live="polite">
            <h3>{site.name} <span className="kn muted" style={{ fontSize: 15, fontWeight: 400 }}>{site.kn}</span></h3>
            <p className="small">{site.state} · nearest 25 km ocean cell {site.lat.toFixed(2)}°N {site.lon.toFixed(2)}°E</p>
            <div className="stat3">
              <div><b className="num">{site.sst.toFixed(1)} °C</b><span>sea today</span></div>
              <div><b className="num">{site.anom >= 0 ? '+' : ''}{site.anom.toFixed(1)} °C</b><span>vs normal</span></div>
              <div><b className={`num`}>{LEVEL_LABEL[site.level]}</b><span>level now · <span className="kn">{LEVEL_KN[site.level]}</span></span></div>
            </div>
            <p className="small" style={{ margin: '14px 0 6px' }}>Chance of heatwave conditions each day (dark part: Alert level or higher)</p>
            <DayBars p={site.p} pa={site.pa} issued={f.issued} lead={lead} />
            <p className="small" style={{ margin: '14px 0 6px' }}>Sea temperature outlook, °C</p>
            <Keys items={[{ label: 'Forecast, 80% range shaded', color: '#ec5a3a' }, { label: 'Heatwave line', color: '#fbb315', dash: true }, { label: 'Normal for the date', color: '#7fa39d' }]} />
            <LineChart height={200} endLabels={false} ariaLabel={`Sea temperature forecast for ${site.name}`}
              series={[
                { id: 'clim', label: 'Normal', color: '#7fa39d', x, y: site.clim },
                { id: 'thr', label: 'Heatwave line', color: '#fbb315', dash: '5 4', x, y: site.thrs },
                { id: 'exp', label: 'Forecast', color: '#ec5a3a', width: 2.5, x, y: site.exp, band: { lo: site.lo, hi: site.hi } },
              ]}
              xTicks={[1, 7, 14, 21, 28]} xFmt={(v) => (v === 1 ? 'day 1' : String(v))} tipX={(v) => `Day ${v} · ${fmtDate(addDays(f.issued, v), false)}`}
              yTicks={yt} yMin={yt[0]} yMax={yt[yt.length - 1]} yFmt={(v) => v.toFixed(1)} tipY={(v) => `${v.toFixed(1)} °C`}
              marker={Math.round(lead) || undefined} />
            {site.bulletin.en && (
              <>
                <p className="bul">{site.bulletin.en}</p>
                <p className="bul kn">{site.bulletin.kn}</p>
                <div className="row">
                  <button type="button" className="pill" onClick={() => copy(site.bulletin.en!, 'en')}>{copied === 'en' ? 'Copied' : 'Copy English SMS'}</button>
                  <button type="button" className="pill" onClick={() => copy(site.bulletin.kn!, 'kn')}><span className="kn">{copied === 'kn' ? 'ನಕಲಿಸಲಾಗಿದೆ' : 'ಕನ್ನಡ SMS ನಕಲಿಸಿ'}</span></button>
                  <a className="pill" href={`lite/#site=${site.id}`}>Open in phone app</a>
                </div>
              </>
            )}
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function niceTicks(lo: number, hi: number) {
  const a = Math.floor(lo * 2) / 2, b = Math.ceil(hi * 2) / 2;
  const step = b - a > 3 ? 1 : 0.5;
  const out: number[] = [];
  for (let v = a; v <= b + 1e-9; v += step) out.push(Math.round(v * 10) / 10);
  return out;
}
