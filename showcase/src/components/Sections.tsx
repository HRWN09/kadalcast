import type { Forecast } from '../data';
import { fmtDate } from '../data';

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
        <div className="head">
          <h2>From satellite pixels to a harbour forecast in six steps</h2>
          <p className="lede">Everything runs on open data and free infrastructure: no GPU, no paid servers. The daily update downloads about 1.6 MB and finishes in seconds on one CPU core.</p>
        </div>
        <div className="steps">
          {STEPS.map((s) => (
            <div className="step" key={s.t}><span className="n">{s.n}</span><b>{s.t}</b><p>{s.d}</p></div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Field() {
  return (
    <section className="band deep" id="field">
      <div className="wrap field">
        <div>
          <h2>Built for a budget phone at the harbour, not a laptop</h2>
          <p className="lede">Phones that are slow, low on memory, saving data, offline or without JavaScript are sent automatically to KadalCast Lite: a 10 KB Kannada and English app that keeps working with no signal. These figures were measured on an emulated budget Android phone.</p>
          <div className="ticks">
            <div><b>3.0 s</b><span>to a usable forecast over 2G, CPU slowed six times</span></div>
            <div><b>10.6 KB</b><span>first visit; repeat visits use no data at all</span></div>
            <div><b>Offline</b><span>opens with no network, and says how old the forecast is</span></div>
            <div><b>1 SMS</b><span>bulletin per harbour, in English and ಕನ್ನಡ, ready to forward</span></div>
          </div>
          <div className="ctas"><a className="pill solid" href="lite/">Open KadalCast Lite</a><a className="pill" href="details.html">Classic analyst page</a></div>
        </div>
        <div className="phone" aria-hidden="true"><div className="scr"><img src="data/phone.webp" alt="" decoding="async" width="480" height="1014" /></div></div>
      </div>
    </section>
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
