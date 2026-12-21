// Typed loaders for the files written by `python -m kadalcast.site` into site/data/.

export type Level = 'none' | 'watch' | 'alert' | 'warning';

export interface Site {
  id: string; name: string; kn: string; state: string; lat: number; lon: number;
  sst: number; anom: number; thr: number; level: Level; category: string;
  p: number[]; pa: number[]; pw: number[]; exp: number[]; lo: number[]; hi: number[]; thrs: number[]; clim: number[];
  bulletin: { en?: string; kn?: string };
}
export interface Region { id: string; label: string; bounds: number[]; now: number; anom: number; p: number[]; area50: number[] }
export interface Grid { cols: number; rows: number; n: number; lat0: number; lon0: number; step: number; anom_scale: number; anom_offset: number }
export interface Forecast {
  issued: string; generated: string; window: string[]; status: { state: string; reason: string | null } | null;
  age: number; targets: string[]; indices: { nino34_anom: number; dmi: number }; model: string; calibrated: boolean;
  levels: Record<string, number>; grid: Grid; sites: Site[]; regions: Region[];
}
export interface History {
  annual: Record<string, { years: number[]; days: number[] }>;
  karnataka: { early: number; late: number; trend: number; events_early: number; events_late: number };
  arabian_sea: { early: number; late: number; trend: number };
  data: string[];
  calendar?: { years: number[]; rows: string[] };
  top_events?: { start: string; end: string; duration_days: number; max_intensity_c: number; category: string }[];
}
export interface ModelSkill { leads: number[]; arabian_sea: Record<string, (number | null)[]>; karnataka_coast: Record<string, (number | null)[]> }
export interface Skill {
  period: string[]; n_issues: number; models: Record<string, ModelSkill>;
  audit?: {
    by_month_d14: Record<string, number[]>; by_year_d14: Record<string, number[]> & { years: number[] };
    onsets: { n: number; auc7: number; auc7_persistence: number; hit30_7: number; far30_7: number; hit50_7: number };
    calibration_pct: Record<string, number>; cells_positive: number; importance: Record<string, number[]>;
  };
}

async function json<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}

export function loadAll() {
  return Promise.all([json<Forecast>('data/forecast.json'), json<History>('data/history.json'), json<Skill>('data/skill.json')]);
}

/** Per-cell fields decoded from the PNG atlases: index = row * n + col, row 0 = north, col 0 = west. */
export interface Fields { n: number; tiles: number; prob: Float32Array[]; anom: Float32Array[]; ocean: Uint8Array }

async function pixels(src: string): Promise<{ data: Uint8ClampedArray; w: number; h: number }> {
  const img = new Image();
  img.src = src;
  await img.decode();
  const c = document.createElement('canvas');
  c.width = img.naturalWidth;
  c.height = img.naturalHeight;
  const ctx = c.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(img, 0, 0);
  return { data: ctx.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height };
}

export async function loadFields(g: Grid): Promise<Fields> {
  const [p, a, m] = await Promise.all([pixels('data/prob.png'), pixels('data/anom.png'), pixels('data/mask.png')]);
  const n = g.n, tiles = 29;
  const cut = (img: { data: Uint8ClampedArray; w: number }, k: number, f: (v: number) => number) => {
    const out = new Float32Array(n * n);
    const c0 = (k % g.cols) * n, r0 = Math.floor(k / g.cols) * n;
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) out[r * n + c] = f(img.data[((r0 + r) * img.w + c0 + c) * 4]);
    return out;
  };
  const prob: Float32Array[] = [], anom: Float32Array[] = [];
  for (let k = 0; k < tiles; k++) {
    prob.push(cut(p, k, (v) => v / 255));
    anom.push(cut(a, k, (v) => (v - g.anom_offset) / g.anom_scale));
  }
  const ocean = new Uint8Array(n * n);
  for (let i = 0; i < n * n; i++) ocean[i] = m.data[i * 4] > 127 ? 1 : 0;
  return { n, tiles, prob, anom, ocean };
}

// ---------------------------------------------------------------- formatting helpers
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export function fmtDate(iso: string, withYear = true): string {
  const [y, m, d] = iso.split('-').map(Number);
  return `${d} ${MONTHS[m - 1]}${withYear ? ' ' + y : ''}`;
}
export function addDays(iso: string, n: number): string {
  const [y, m, d] = iso.split('-').map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + n));
  return t.toISOString().slice(0, 10);
}
export const pct = (v: number) => `${Math.round(v)}%`;
export const weekMean = (p: number[], w: number) => p.slice(7 * w, 7 * w + 7).reduce((s, v) => s + v, 0) / 7;

export const LEVEL_LABEL: Record<Level, string> = { none: 'Normal', watch: 'Watch', alert: 'Alert', warning: 'Warning' };
export const LEVEL_KN: Record<Level, string> = { none: 'ಸಾಮಾನ್ಯ', watch: 'ನಿಗಾ', alert: 'ಎಚ್ಚರ', warning: 'ಎಚ್ಚರಿಕೆ' };
