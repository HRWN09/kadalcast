import { useRef } from 'react';
import type { Forecast, History, Skill } from '../data';
import { fmtDate } from '../data';
import { delay, Reveal, SectionHead, useInView } from '../motion';
import { CountUp } from '../Roll';

/** The hero's supporting numbers, moved out of the hero so the first screen has one message. */
export function Strip({ f, h, s }: { f: Forecast; h: History; s: Skill }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref);
  const top = h.top_events?.[0];
  const ongoing = top && top.end === h.data[1];
  const bss = (k: string) => s.models[k]?.arabian_sea.bss_vs_climatology;
  const ours = bss('unet')?.[13] ?? 0;
  const gbm = s.models.gbm ? bss('gbm')?.[s.models.gbm.leads.indexOf(14)] ?? 0 : 0;
  return (
    <section className="band strip" aria-label="KadalCast in three numbers">
      <div ref={ref} className={`wrap rv${seen ? ' in' : ''}`}>
        {top && (
          <div className="stat fx" style={delay(0)}>
            <b><CountUp to={top.duration_days} run={seen} /><em>days{ongoing ? ' and counting' : ''}</em></b>
            <span>The {top.category.toLowerCase()} heatwave on the Karnataka shelf that began on {fmtDate(top.start)}: the longest since 1982.</span>
          </div>
        )}
        <div className="stat fx" style={delay(140)}>
          <b><CountUp to={28} run={seen} delay={140} /><em>days ahead</em></b>
          <span>A fresh forecast every morning for {f.sites.length} harbours and reefs, with an SMS bulletin in English and Kannada.</span>
        </div>
        <div className="stat fx" style={delay(280)}>
          <b><CountUp to={ours} decimals={2} run={seen} delay={280} /><em>Brier skill</em></b>
          <span>Two weeks ahead on 2019–2026, years it never saw, against {gbm.toFixed(2)} for the best benchmark.</span>
        </div>
      </div>
    </section>
  );
}

const STEPS = [
  { n: '16,423 days', t: 'Satellite record', d: "NOAA's daily sea temperature, 1982 to today, streamed from AWS Open Data." },
  { n: '90th pct', t: 'Heatwave rule', d: 'Hobday et al. (2016): warmer than 90% of past years for the date, five days or more.' },
  { n: '24 inputs', t: 'What it sees', d: 'Two months of anomaly maps, background warming, ENSO and the Indian Ocean Dipole, season.' },
  { n: '2 U-Nets', t: 'Deep learning', d: 'A probabilistic ensemble gives a mean, a spread and a heatwave chance for every cell and day.' },
  { n: 'Calibrated', t: 'Honest odds', d: 'Recalibrated on 2015–18, then checked once on 2019–26 years it never saw.' },
  { n: '10:17 IST', t: 'Every morning', d: 'A GitHub Action fetches the new day, forecasts in seconds and publishes this site and the phone app.' },
];

export function How() {
  return (
    <section className="band" id="how">
      <div className="wrap">
        <SectionHead title="From satellite pixels to a harbour forecast in six steps">
          <p className="lede fx">Everything runs on open data and free infrastructure: no GPU, no paid servers. The daily update downloads about 1.6 MB and finishes in seconds on one CPU core.</p>
        </SectionHead>
        <Reveal className="steps">
          {STEPS.map((s, i) => (
            <div className="step fx" key={s.t} style={delay(200 + i * 110)}><span className="n">{s.n}</span><b>{s.t}</b><p>{s.d}</p></div>
          ))}
        </Reveal>
      </div>
    </section>
  );
}

export function Field() {
  return (
    <section className="band deep" id="field">
      <div className="wrap field">
        <div>
          <SectionHead title="Built for a budget phone at the harbour, not a laptop">
            <p className="lede fx">Phones that are slow, low on memory, saving data, offline or without JavaScript are sent automatically to KadalCast Lite: a 10 KB Kannada and English app that keeps working with no signal. These figures were measured on an emulated budget Android phone.</p>
          </SectionHead>
          <Ticks />
        </div>
        <Reveal className="phone-wrap"><div className="phone fx" aria-hidden="true"><div className="scr"><img src="data/phone.webp" alt="" decoding="async" width="480" height="1014" /></div></div></Reveal>
      </div>
    </section>
  );
}

function Ticks() {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref);
  return (
    <div ref={ref} className={`rv${seen ? ' in' : ''}`}>
      <div className="ticks">
        <div className="fx" style={delay(0)}><b><CountUp to={3} decimals={1} run={seen} dur={1100} /> s</b><span>to a usable forecast over 2G, CPU slowed six times</span></div>
        <div className="fx" style={delay(110)}><b><CountUp to={10.6} decimals={1} run={seen} dur={1100} delay={110} /> KB</b><span>first visit; repeat visits use no data at all</span></div>
        <div className="fx" style={delay(220)}><b>Offline</b><span>opens with no network, and says how old the forecast is</span></div>
        <div className="fx" style={delay(330)}><b>1 SMS</b><span>bulletin per harbour, in English and ಕನ್ನಡ, ready to forward</span></div>
      </div>
      <div className="ctas fx" style={delay(440)}><a className="pill solid glass-coral" href="lite/">Open KadalCast Lite</a><a className="pill" href="details.html">Classic analyst page</a></div>
    </div>
  );
}

export function Footer({ f }: { f: Forecast }) {
  return (
    <footer className="band">
      <div className="wrap cols">
        <div>
          <h3>KadalCast <span className="kn muted" style={{ fontWeight: 400 }}>ಕಡಲ್‌ಕಾಸ್ಟ್</span></h3>
          <p>Marine-heatwave forecasts for India's west coast. Forecast issued from satellite data of {fmtDate(f.issued)}{f.calibrated ? ', calibrated' : ''}.</p>
        </div>
        <div>
          <h3>Data and method</h3>
          <ul>
            <li>NOAA OISST v2.1 daily sea temperature (AWS Open Data)</li>
            <li>Hobday et al. 2016 and 2018 heatwave definition and categories</li>
            <li>Probabilistic U-Net ensemble, tested on 2019–2026</li>
          </ul>
        </div>
        <div>
          <h3>Use with care</h3>
          <p>A research and decision-support tool, not an official warning. Follow INCOIS and Fisheries Department advisories. <a href="lite/">Low-data version</a> · <a href="details.html">Analyst page</a></p>
        </div>
      </div>
    </footer>
  );
}
