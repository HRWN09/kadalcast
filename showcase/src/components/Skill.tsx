import { useRef, useState } from 'react';
import LineChart, { Keys } from '../charts/LineChart';
import type { Skill as S } from '../data';
import { delay, Reveal, SectionHead, useInView } from '../motion';
import { CountUp } from '../Roll';

const MODELS: { key: string; label: string; color: string; dash?: string; width?: number }[] = [
  { key: 'unet', label: 'KadalCast', color: '#ec5a3a', width: 3 },
  { key: 'gbm', label: 'LightGBM', color: '#338ced' },
  { key: 'damped_persistence', label: 'Damped persistence', color: '#d28e05' },
  { key: 'persistence', label: 'Persistence', color: '#9887ef' },
  { key: 'climatology', label: 'Climatology', color: '#7fa39d', dash: '5 4' },
];
const METRICS = {
  bss_vs_climatology: { label: 'Brier skill', note: 'Quality of the heatwave probabilities. Higher is better; 0 means no better than climatology.', ticks: [-0.2, 0, 0.2, 0.4, 0.6, 0.8], min: -0.2, max: 0.9, fmt: (v: number) => v.toFixed(2) },
  rmse: { label: 'Error (°C)', note: 'Root-mean-square error of the temperature-anomaly forecast. Lower is better.', ticks: [0.2, 0.4, 0.6, 0.8, 1.0], min: 0.1, max: 1.0, fmt: (v: number) => `${v.toFixed(2)} °C` },
  auc: { label: 'ROC AUC', note: 'How well it ranks heatwave days above quiet days. 0.5 is chance, 1 is perfect.', ticks: [0.5, 0.6, 0.7, 0.8, 0.9, 1.0], min: 0.5, max: 1.0, fmt: (v: number) => v.toFixed(2) },
} as const;
type MK = keyof typeof METRICS;
const MON = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'];

export default function Skill({ s }: { s: S }) {
  const [metric, setMetric] = useState<MK>('bss_vs_climatology');
  const [region, setRegion] = useState<'arabian_sea' | 'karnataka_coast'>('arabian_sea');
  const M = METRICS[metric];
  const models = MODELS.filter((m) => s.models[m.key] && s.models[m.key][region][metric] && !(metric === 'bss_vs_climatology' && m.key === 'climatology'));
  const series = models.map((m) => ({ id: m.key, label: m.label, color: m.color, dash: m.dash, width: m.width, x: s.models[m.key].leads, y: s.models[m.key][region][metric] }));
  const a = s.audit;
  const bss14 = s.models.unet.arabian_sea.bss_vs_climatology[13] ?? 0;
  const gbm14 = s.models.gbm?.arabian_sea.bss_vs_climatology[s.models.gbm.leads.indexOf(14)] ?? 0;
  const yrs = a?.by_year_d14;
  const positiveYears = yrs ? (yrs.unet_cal as number[]).filter((v) => v > 0).length : 0;
  const persistYears = yrs ? (yrs.persistence as number[]).filter((v) => v > 0).length : 0;
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref);
  return (
    <section className="band raised" id="skill">
      <div className="wrap">
        <SectionHead title="It beats every benchmark from day 3 to day 28, on eight years it never saw">
          <p className="lede fx">Scored on {s.n_issues.toLocaleString('en-IN')} daily forecasts from {s.period[0].slice(0, 4)} to {s.period[1].slice(0, 4)}, kept out of training, tuning and model choice. Benchmarks: today's anomaly persisting, a damped statistical forecast, a LightGBM model with 26 hand-built features, and the long-term average.</p>
        </SectionHead>
        <div ref={ref} className={`figs4 rv${seen ? ' in' : ''}`}>
          <div className="fig fx" style={delay(0)}><b className="num"><CountUp to={bss14} decimals={2} run={seen} /></b><span>Brier skill 14 days ahead, against {gbm14.toFixed(2)} for LightGBM</span></div>
          {a && <div className="fig fx" style={delay(110)}><b className="num"><CountUp to={Math.round(a.cells_positive * 100)} run={seen} delay={110} />%</b><span>of the sea's 25 km cells have positive skill at 14 days</span></div>}
          {yrs && <div className="fig fx" style={delay(220)}><b className="num"><CountUp to={positiveYears} run={seen} delay={220} dur={900} /> of {yrs.years.length}</b><span>test years with positive skill; plain persistence managed {persistYears}</span></div>}
          {a && <div className="fig fx" style={delay(330)}><b className="num"><CountUp to={Math.round(a.onsets.hit30_7 * 100)} run={seen} delay={330} />%</b><span>of {a.onsets.n} heatwave starts flagged a week ahead at a 30% chance</span></div>}
        </div>
        <Reveal className="grid2" style={{ alignItems: 'start' }}>
          <div className="card fx">
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
              <span className="seg" role="group" aria-label="Score">
                {(Object.keys(METRICS) as MK[]).map((k) => <button key={k} type="button" aria-pressed={metric === k} onClick={() => setMetric(k)}>{METRICS[k].label}</button>)}
              </span>
              <span className="seg" role="group" aria-label="Region">
                <button type="button" aria-pressed={region === 'arabian_sea'} onClick={() => setRegion('arabian_sea')}>Arabian Sea</button>
                <button type="button" aria-pressed={region === 'karnataka_coast'} onClick={() => setRegion('karnataka_coast')}>Karnataka shelf</button>
              </span>
            </div>
            <Keys items={models.map((m) => ({ label: m.label, color: m.color, dash: !!m.dash }))} />
            <LineChart height={300} series={series} animKey={metric + region} ariaLabel={`${M.label} against forecast lead for each model`}
              xTicks={[1, 7, 14, 21, 28]} xFmt={(v) => (v === 1 ? 'day 1' : `${v}`)} tipX={(v) => `${v} days ahead`}
              yTicks={[...M.ticks]} yMin={M.min} yMax={M.max} yFmt={(v) => (metric === 'rmse' ? v.toFixed(1) : v.toFixed(1))} tipY={M.fmt} zero />
            <p className="small" style={{ marginTop: 8 }}>{M.note} LightGBM was scored at days 1, 3, 7, 14, 21 and 28. At day 1 it edges KadalCast on Brier skill (0.83 vs 0.81).</p>
          </div>
          {a && (
            <div className="card fx" style={delay(160)}>
              <h3 style={{ marginBottom: 6 }}>Where it struggles</h3>
              <p className="muted weak" style={{ marginBottom: 14 }}>The monsoon months are the hardest season, and the exact day a heatwave starts is harder than one already under way. Read a 30% chance as “watch for a heatwave starting”: at that bar it caught {Math.round(a.onsets.hit30_7 * 100)}% of starts a week ahead; at 50% only {Math.round(a.onsets.hit50_7 * 100)}%.</p>
              <Keys items={[{ label: 'KadalCast', color: '#ec5a3a' }, { label: 'Damped persistence', color: '#d28e05' }, { label: 'Persistence', color: '#9887ef' }]} />
              <LineChart height={220} endLabels={false} ariaLabel="Brier skill 14 days ahead by month of the year"
                series={[
                  { id: 'u', label: 'KadalCast', color: '#ec5a3a', width: 2.5, x: MON.map((_, i) => i), y: a.by_month_d14.unet_cal },
                  { id: 'd', label: 'Damped persistence', color: '#d28e05', x: MON.map((_, i) => i), y: a.by_month_d14.damped_persistence },
                  { id: 'p', label: 'Persistence', color: '#9887ef', x: MON.map((_, i) => i), y: a.by_month_d14.persistence },
                ]}
                xTicks={MON.map((_, i) => i)} xFmt={(v) => MON[v]} tipX={(v) => ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][v]}
                yTicks={[-0.2, 0, 0.2, 0.4, 0.6]} yMin={-0.2} yMax={0.7} yFmt={(v) => v.toFixed(1)} tipY={(v) => v.toFixed(2)} zero />
              <p className="small" style={{ marginTop: 8 }}>Brier skill 14 days ahead, by month of the target day. May to August is the south-west monsoon.</p>
            </div>
          )}
        </Reveal>
      </div>
    </section>
  );
}
