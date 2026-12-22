/** Rolling numbers: the same odometer maths for the glass numerals (canvas) and the page's own digits (CSS). */

export interface Numeral { value: number; digits: number; suffix?: string; align?: 'left' | 'center' }

/** Each wheel's position, lowest digit first. A wheel turns only while the one below it passes from 9 to 0. */
export function wheels(value: number, digits: number): number[] {
  const out: number[] = [], v = Math.max(0, value);
  for (let i = 0; i < digits; i++) {
    const unit = 10 ** i, whole = Math.floor(v / unit + 1e-9), rest = v - whole * unit;
    let f = i === 0 ? rest : Math.max(0, rest - (unit - 1));
    f = f * f * (3 - 2 * f);
    out.push(whole + f);
  }
  return out;
}

const FACE = '"Archivo Variable", Archivo, system-ui, sans-serif';

/** White digits on black, sized to fill the box; the glass pass turns them into lenses. */
export function drawNumeral(c: HTMLCanvasElement, n: Numeral, boxW: number, boxH: number) {
  const g = c.getContext('2d')!, k = c.width / boxW, ky = c.height / boxH;
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-over'; g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height);
  g.setTransform(k, 0, 0, ky, 0, 0);
  let px = boxH * 1.06;
  const face = (s: number) => { g.font = `850 ${s}px ${FACE}`; (g as CanvasRenderingContext2D & { fontStretch?: string }).fontStretch = 'expanded'; };
  face(px);
  const adv = () => Math.max(...'0123456789'.split('').map((d) => g.measureText(d).width)) * 0.955, suf = () => (n.suffix ? g.measureText(n.suffix).width : 0);
  const pad = boxH * 0.06, fit = (boxW - pad * 2) / (adv() * n.digits + suf());
  if (fit < 1) { px *= fit; face(px); }
  const a = adv(), total = a * n.digits + suf(), w = wheels(n.value, n.digits), line = px * 1.02, base = boxH / 2 + px * 0.355;
  const shown = Math.max(1, String(Math.floor(n.value + 0.5)).length);
  let x = n.align === 'center' ? (boxW - total) / 2 + ((n.digits - shown) * a) / -2 : pad - (n.digits - shown) * a;
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  for (let i = n.digits - 1; i >= 0; i--) {
    const v = w[i], d = Math.floor(v), f = v - d;
    if (i < shown) {
      g.save(); g.beginPath(); g.rect(x - a * 0.04, base - px * 0.80, a * 1.08, px * 0.90); g.clip();
      if (d > 0 || i === 0 || n.value >= 10 ** i) g.fillText(String(d % 10), x + a / 2, base - f * line);
      if (f > 0) g.fillText(String((d + 1) % 10), x + a / 2, base + (1 - f) * line);
      g.restore();
    }
    x += a;
  }
  if (n.suffix) { g.textAlign = 'left'; g.fillText(n.suffix, x, base); }
}
