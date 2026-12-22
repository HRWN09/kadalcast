import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CanvasTexture, DataArrayTexture, DataTexture, DataUtils, DoubleSide, Group,
  HalfFloatType, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, LinearMipmapLinearFilter, LinearSRGBColorSpace, Matrix4, Mesh,
  NoBlending, NoColorSpace, NoToneMapping, PerspectiveCamera, Points, RepeatWrapping, RGBAFormat, RGFormat, Scene, ShaderMaterial, Texture,
  UnsignedByteType, Vector2, Vector3, Vector4, WebGLRenderer, WebGLRenderTarget, type IUniform, type TextureDataType,
} from 'three';
import type { Fields, Site } from '../data';
import { drawNumeral, type Numeral } from './numeral';
import { Rig } from './rig';
import * as G from './shaders';

const { SPAN, BASE_Y, WATER_Y, MAX_GLASS } = G;
export const toX = (lon: number) => lon - 64;
export const toZ = (lat: number) => 14 - lat;
const seaY = (a: number) => 0.2 + Math.max(-1.6, Math.min(3.2, a)) * 0.85;

export interface Hover { x: number; y: number; lat: number; lon: number; p: number; anom: number; land: boolean }
/** A DOM element that the last render pass draws as glass. `tint`: smoke, coral, or a clear lens nested in a panel. */
export interface GlassItem { el: HTMLElement; frost?: number; tint?: 'smoke' | 'coral' | 'lens'; delay?: number; show?: () => number }
export interface FrameInfo { t: number; dt: number; lead: number; p: number }

export interface SeaOptions {
  canvas: HTMLCanvasElement; stage: HTMLElement; fields: Fields; relief: HTMLImageElement; sites: Site[]; reduced: boolean; quality?: number;
  onFrame: (f: FrameInfo) => void; onHover: (h: Hover | null) => void; onPick: (id: string) => void; onSite: (s: Site | null) => void; onReady: () => void; onLost: () => void;
}

const TIERS = [
  { dpr: 0.75, msaa: 0, mirror: 0, mesh: 150, sparks: 500 },
  { dpr: 1.25, msaa: 2, mirror: 0.4, mesh: 220, sparks: 1400 },
  { dpr: 1.6, msaa: 4, mirror: 0.5, mesh: 330, sparks: 2600 },
];

function startTier(r: WebGLRenderer) {
  const gl = r.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info');
  const name = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : '';
  if (/swiftshader|llvmpipe|software|basic render/i.test(name)) return 0;
  // phones and integrated laptop graphics start one step down; adapt() handles the rest
  return window.matchMedia('(pointer: coarse)').matches || window.innerWidth < 800 || /intel|mali|adreno|powervr|videocore|vega \d\b/i.test(name) ? 1 : 2;
}

/** Tiling noise built once in the browser: r, g = slope, b = height, all 0..1. */
function noiseTexture() {
  const n = 256, h = new Float32Array(n * n), waves: number[][] = [];
  let s = 7;
  const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
  for (let i = 0; i < 46; i++) {
    const f = 1 + Math.floor(rnd() * rnd() * 22), a = rnd() * Math.PI * 2;
    waves.push([Math.round(Math.cos(a) * f), Math.round(Math.sin(a) * f), rnd() * 6.283, 1 / (1.5 + f * 0.55)]);
  }
  let lo = 1e9, hi = -1e9;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    let v = 0;
    for (const [kx, ky, ph, am] of waves) v += Math.sin(((x * kx + y * ky) / n) * 6.28318 + ph) * am;
    h[y * n + x] = v; lo = Math.min(lo, v); hi = Math.max(hi, v);
  }
  const d = new Uint8Array(n * n * 4), at = (x: number, y: number) => h[((y + n) % n) * n + ((x + n) % n)];
  let sum = 0; for (let y = 0; y < n; y += 3) for (let x = 0; x < n; x += 3) sum += (at(x + 1, y) - at(x - 1, y)) ** 2;
  const steep = 0.36 / Math.sqrt(sum / Math.ceil(n / 3) ** 2);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const k = (y * n + x) * 4;
    d[k] = 127.5 + Math.max(-1, Math.min(1, (at(x + 1, y) - at(x - 1, y)) * steep)) * 127;
    d[k + 1] = 127.5 + Math.max(-1, Math.min(1, (at(x, y + 1) - at(x, y - 1)) * steep)) * 127;
    d[k + 2] = ((h[y * n + x] - lo) / (hi - lo)) * 255;
    d[k + 3] = 255;
  }
  const t = new DataTexture(d, n, n, RGBAFormat);
  t.wrapS = t.wrapT = RepeatWrapping; t.magFilter = LinearFilter; t.minFilter = LinearMipmapLinearFilter; t.generateMipmaps = true; t.needsUpdate = true;
  return t;
}

/** Forecast fields as one texture array. Land cells borrow the nearest sea value so the shoreline blends cleanly, and a light
 *  3-cell blur hides the 25 km steps in the picture. Tooltips, labels and charts always read the exact values. */
function fieldTexture(f: Fields) {
  const n = f.n, N = n * n, near = new Int32Array(N).fill(-1);
  let ring: number[] = [];
  for (let k = 0; k < N; k++) if (f.ocean[k]) { near[k] = k; ring.push(k); }
  while (ring.length) {
    const next: number[] = [];
    for (const k of ring) {
      const c = k % n, r = (k - c) / n;
      for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const C = c + dc, R = r + dr, j = R * n + C;
        if (C >= 0 && R >= 0 && C < n && R < n && near[j] < 0) { near[j] = near[k]; next.push(j); }
      }
    }
    ring = next;
  }
  const out = new Uint16Array(N * f.tiles * 2), a = new Float32Array(N), b = new Float32Array(N), W = [0.06, 0.24, 0.40, 0.24, 0.06];
  const blur = (src: Float32Array, to: number) => {
    for (let k = 0; k < N; k++) a[k] = src[near[k]];
    for (let pass = 0; pass < 2; pass++) {
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) { let v = 0; for (let i = -2; i < 3; i++) v += W[i + 2] * a[r * n + Math.max(0, Math.min(n - 1, c + i))]; b[r * n + c] = v; }
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) { let v = 0; for (let i = -2; i < 3; i++) v += W[i + 2] * b[Math.max(0, Math.min(n - 1, r + i)) * n + c]; a[r * n + c] = v; if (pass) out[to + (r * n + c) * 2] = DataUtils.toHalfFloat(v); }
    }
  };
  for (let t = 0; t < f.tiles; t++) { blur(f.prob[t], t * N * 2); blur(f.anom[t], t * N * 2 + 1); }
  const tex = new DataArrayTexture(out, n, n, f.tiles);
  tex.format = RGFormat; tex.type = HalfFloatType; tex.minFilter = tex.magFilter = LinearFilter; tex.needsUpdate = true;
  return tex;
}

function gridGeometry(n: number) {
  const pos = new Float32Array((n + 1) * (n + 1) * 3), idx = new Uint32Array(n * n * 6);
  let p = 0, i = 0;
  for (let r = 0; r <= n; r++) for (let c = 0; c <= n; c++) { pos[p++] = (c / n - 0.5) * SPAN; pos[p++] = 0; pos[p++] = (r / n - 0.5) * SPAN; }
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
    const a = r * (n + 1) + c, b = a + 1, d = a + n + 1, e = d + 1;
    idx[i++] = a; idx[i++] = d; idx[i++] = b; idx[i++] = b; idx[i++] = d; idx[i++] = e;
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(pos, 3)); g.setIndex(new BufferAttribute(idx, 1));
  return g;
}

function wallGeometry(n: number) {
  const pos: number[] = [], edge: number[] = [], idx: number[] = [], h = SPAN / 2;
  for (let e = 0; e < 4; e++) for (let k = 0; k <= n; k++) {
    const s = k / n, v = (s - 0.5) * SPAN;
    const [x, z] = e === 0 ? [v, -h] : e === 1 ? [h, v] : e === 2 ? [v, h] : [-h, v];
    for (const top of [1, 0]) { pos.push(x, 0, z); edge.push(e, s, top, 0); }
    if (k < n) { const a = (e * (n + 1) + k) * 2; idx.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('aEdge', new BufferAttribute(new Float32Array(edge), 4)); g.setIndex(idx);
  return g;
}

export class Sea {
  private r: WebGLRenderer;
  private cam = new PerspectiveCamera(32, 1, 0.12, 520);
  private rig: Rig;
  private world = new Scene();
  private block = new Group();
  private post = new Scene();
  private quad: Mesh;
  private U: Record<string, IUniform>;
  private mats: Record<string, ShaderMaterial> = {};
  private surface: Mesh; private water: Mesh; private sparks: Points;
  private pins: InstancedBufferAttribute;
  private rt: Record<string, WebGLRenderTarget> = {};
  private hdr: TextureDataType;
  private tier: number; private forced: boolean;
  private w = 1; private h = 1; private dpr = 1;
  private glass: (GlassItem & { a: number; born: number; r: number; on: boolean })[] = [];
  private typeCanvas = document.createElement('canvas'); private typeTex: CanvasTexture; private typeEl: HTMLElement | null = null; private typeKey = ''; private typeShow = 0; private typeWant = 0;
  private raf = 0; private last = 0; private t = 0; private frames = 0; private slow = 0; private visible = true; private dead = false;
  private riseT = 0; private heat = 0;
  private lead = 1; private target = 14; private leadRate = 1.35;
  private mode = 0; private warm = 0.3; private selected: Site | null = null; private hoverSite: Site | null = null; private hover: Hover | null = null;
  private mouse = new Vector2(-1e4, -1e4); private touch = new Vector4(0, 0, 0, 0); private pressing = 0; private overGlass = false;
  private labelEl: HTMLElement | null = null; private v = new Vector3(); private inv = new Matrix4(); private eye = new Vector3();
  private stop: (() => void)[] = [];
  private wet: number; private needs = 3;

  constructor(private o: SeaOptions) {
    const r = this.r = new WebGLRenderer({ canvas: o.canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' });
    r.outputColorSpace = LinearSRGBColorSpace; r.toneMapping = NoToneMapping; r.autoClear = false; r.info.autoReset = true;
    this.hdr = r.extensions.has('EXT_color_buffer_float') || r.extensions.has('EXT_color_buffer_half_float') ? HalfFloatType : UnsignedByteType;
    this.forced = o.quality != null; this.tier = o.quality ?? startTier(r);
    this.rig = new Rig(o.reduced);
    this.wet = o.reduced ? 0 : 1;
    if (o.reduced) { this.lead = 14; this.riseT = 1; this.heat = 1; }

    const relief = new Texture(o.relief);
    relief.colorSpace = NoColorSpace; relief.flipY = false; relief.generateMipmaps = false; relief.minFilter = relief.magFilter = LinearFilter; relief.needsUpdate = true;
    this.U = {
      uField: { value: fieldTexture(o.fields) }, uRelief: { value: relief }, uNoise: { value: noiseTexture() },
      uLead: { value: this.lead }, uRise: { value: o.reduced ? 1 : 0 }, uIgnite: { value: o.reduced ? 1 : 0 }, uMode: { value: 0 }, uTime: { value: 0 }, uWarm: { value: 0.9 },
      uEye: { value: new Vector3() }, uHover: { value: new Vector2() }, uHoverOn: { value: 0 }, uPick: { value: new Vector3() }, uDetail: { value: this.tier ? 1 : 0 },
      uPx: { value: 900 }, uInvPV: { value: this.inv }, uFlip: { value: 1 }, uGlow: { value: new Vector3(0.5, 0.12, 0.05).multiplyScalar(o.reduced ? 1 : 0) }, uMirror: { value: null }, uMirrorOn: { value: 0 },
    };
    const mat = (name: string, vertexShader: string, fragmentShader: string, extra: object = {}, uniforms: Record<string, IUniform> = this.U) =>
      (this.mats[name] = new ShaderMaterial({ vertexShader, fragmentShader, uniforms, ...extra }));

    const add = (m: Mesh | Points, parent: Group | Scene, order: number) => { m.frustumCulled = false; m.renderOrder = order; m.matrixAutoUpdate = false; parent.add(m); return m; };
    const tri = new BufferGeometry();
    tri.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    add(new Mesh(tri, mat('sky', G.skyVert, G.skyFrag, { depthWrite: false, depthTest: false })), this.world, 0);
    this.surface = add(new Mesh(new BufferGeometry(), mat('surface', G.surfaceVert, G.surfaceFrag)), this.block, 1) as Mesh;
    add(new Mesh(wallGeometry(260), mat('wall', G.wallVert, G.wallFrag, { side: DoubleSide })), this.block, 1);
    const plane = new BufferGeometry(), S = 260;
    plane.setAttribute('position', new BufferAttribute(new Float32Array([-S, WATER_Y, -S, -S, WATER_Y, S, S, WATER_Y, -S, S, WATER_Y, S]), 3)); plane.setIndex([0, 1, 2, 2, 1, 3]);
    this.water = add(new Mesh(plane, mat('water', G.waterVert, G.waterFrag)), this.world, 2) as Mesh;

    const glow = { transparent: true, depthWrite: false, blending: AdditiveBlending };
    const bg = new InstancedBufferGeometry();
    bg.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, -1, 1, 0, 1, 1, 0]), 3)); bg.setIndex([0, 1, 2, 2, 1, 3]);
    this.pins = new InstancedBufferAttribute(new Float32Array(o.sites.flatMap((s) => [toX(s.lon), toZ(s.lat), 0, 0])), 4);
    bg.setAttribute('aPin', this.pins); bg.instanceCount = o.sites.length;
    add(new Mesh(bg, mat('beam', G.beamVert, G.beamFrag, { ...glow, side: DoubleSide })), this.block, 4);
    this.sparks = add(new Points(new BufferGeometry(), mat('spark', G.sparkVert, G.sparkFrag, glow)), this.block, 5) as Points;
    this.block.matrixAutoUpdate = false;
    this.world.add(this.block);
    this.world.matrixWorldAutoUpdate = false;

    // post passes
    const flat = { depthTest: false, depthWrite: false, blending: NoBlending };
    mat('blur', G.quadVert, G.blurFrag, flat, { uSrc: { value: null }, uStep: { value: new Vector2() } });
    mat('type', G.quadVert, `uniform sampler2D uInk, uDome, uWide; varying vec2 vUv; void main(){ gl_FragColor = vec4(texture2D(uInk, vUv).r, texture2D(uDome, vUv).r, texture2D(uWide, vUv).r, 1.); }`,
      flat, { uInk: { value: null }, uDome: { value: null }, uWide: { value: null } });
    const vec = () => Array.from({ length: MAX_GLASS }, () => new Vector4());
    mat('final', G.quadVert, G.compositeFrag, flat, {
      uScene: { value: null }, uSoft: { value: null }, uType: { value: null }, uView: { value: new Vector2(1, 1) }, uRect: { value: vec() }, uSkin: { value: vec() },
      uTouch: { value: this.touch }, uTypeRect: { value: new Vector4() }, uTypeOn: { value: 0 }, uTime: this.U.uTime, uWet: { value: this.wet },
      uScrim: { value: 1 }, uScrimY: { value: 0 }, uGrain: { value: 1 }, uBeads: { value: 1 },
    });
    this.quad = add(new Mesh(tri, this.mats.final), this.post, 0) as Mesh;
    this.typeCanvas.width = 1024; this.typeCanvas.height = 512;
    this.typeTex = new CanvasTexture(this.typeCanvas); this.typeTex.colorSpace = NoColorSpace; this.typeTex.generateMipmaps = false; this.typeTex.minFilter = LinearFilter;
    for (const k of ['ta', 'tb', 'tc', 'type']) this.rt[k] = new WebGLRenderTarget(1024, 512, { type: this.hdr, depthBuffer: false });

    this.build();
    this.listen();
    this.size();
    this.raf = requestAnimationFrame(this.tick);
  }

  // ------------------------------------------------------------------ controls used by the page
  setProgress(p: number) { if (p !== this.rig.progress) { this.rig.progress = p; this.needs = 2; } }
  /** Day the sea should settle on; `rate` is how briskly it gets there. */
  setTarget(day: number, rate = 7) { this.target = Math.max(0, Math.min(28, day)); this.leadRate = rate; if (this.o.reduced && this.lead !== this.target) { this.lead = this.target; this.needs = 3; } }
  setMode(m: number) { if (m === this.mode) return; this.mode = m; this.needs = 3; if (this.o.reduced) this.U.uMode.value = m; }
  setSelected(s: Site | null) { this.selected = s; this.rig.focus = s ? [toX(s.lon), toZ(s.lat)] : null; this.needs = 3; }
  setLabel(el: HTMLElement | null) { this.labelEl = el; }
  setWarm(v: number) { this.warm = v; }
  setScrim(x: number, y: number) { const u = this.mats.final.uniforms; u.uScrim.value = x; u.uScrimY.value = y; }
  setGlass(items: GlassItem[]) {
    const old = new Map(this.glass.map((g) => [g.el, g]));
    this.glass = items.slice(0, MAX_GLASS).map((g) => {
      const was = old.get(g.el);
      return { ...g, a: was?.a ?? (this.o.reduced ? 1 : 0), born: was?.born ?? -1, on: was?.on ?? false, r: parseFloat(getComputedStyle(g.el).borderTopLeftRadius) || 0 };
    });
    this.needs = 3;
  }
  /** Large glass numeral drawn over `el`'s box. */
  setNumeral(el: HTMLElement | null, n: Numeral | null, show = 1) {
    this.typeWant = el && n ? show : 0;
    if (!el || !n) return;
    this.typeEl = el;
    const box = el.getBoundingClientRect(), key = `${n.value.toFixed(3)}|${n.suffix}|${n.digits}|${n.align}|${Math.round(box.width)}x${Math.round(box.height)}`;
    if (key === this.typeKey || box.width < 4) return;
    this.typeKey = key;
    drawNumeral(this.typeCanvas, n, box.width, box.height);
    this.typeTex.needsUpdate = true;
    const { ta, tb, tc, type } = this.rt, k = 1024 / box.width / 1.0;
    const d = Math.max(0.8, (box.height * 0.021) * k / 2.4);
    this.blur(this.typeTex, ta, d * 0.45 / 1024, 0); this.blur(ta.texture, tb, 0, d * 0.45 / 512);
    for (const m of [0.8, 1.2, 1.7]) { this.blur(tb.texture, ta, d * m / 1024, 0); this.blur(ta.texture, tb, 0, d * m / 512); }
    this.blur(tb.texture, ta, d * 3 / 1024, 0); this.blur(ta.texture, tc, 0, d * 3 / 512);
    const u = this.mats.type.uniforms; u.uInk.value = this.typeTex; u.uDome.value = tb.texture; u.uWide.value = tc.texture;
    this.pass('type', type);
    this.needs = 3;
  }
  get day() { return this.lead; }
  touched() { this.rig.calm = true; }

  // ------------------------------------------------------------------ setup
  private build() {
    const q = TIERS[this.tier], n = this.o.fields.n;
    this.surface.geometry.dispose(); this.surface.geometry = gridGeometry(q.mesh);
    const sea: number[] = [];
    for (let k = 0; k < n * n; k++) if (this.o.fields.ocean[k]) sea.push(k);
    const pos = new Float32Array(q.sparks * 3), seed = new Float32Array(q.sparks * 4);
    let s = 99; const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
    for (let i = 0; i < q.sparks; i++) {
      const k = sea[Math.floor(rnd() * sea.length)];
      pos[i * 3] = (((k % n) + rnd() - 0.5) / (n - 1) - 0.5) * SPAN; pos[i * 3 + 2] = ((Math.floor(k / n) + rnd() - 0.5) / (n - 1) - 0.5) * SPAN;
      for (let j = 0; j < 4; j++) seed[i * 4 + j] = rnd();
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(pos, 3)); g.setAttribute('aSeed', new BufferAttribute(seed, 4));
    this.sparks.geometry.dispose(); this.sparks.geometry = g;
    this.U.uDetail.value = this.tier ? 1 : 0;
    this.mats.final.uniforms.uBeads.value = this.tier ? 1 : 0;
  }

  private size = () => {
    const b = this.o.stage.getBoundingClientRect();
    this.w = Math.max(1, Math.round(b.width)); this.h = Math.max(1, Math.round(b.height));
    const q = TIERS[this.tier];
    this.dpr = Math.min(window.devicePixelRatio || 1, q.dpr);
    if (this.forced && this.tier === 2) this.dpr = window.devicePixelRatio || 1;
    this.r.setPixelRatio(this.dpr); this.r.setSize(this.w, this.h, false);
    const W = Math.round(this.w * this.dpr), H = Math.round(this.h * this.dpr);
    for (const k of ['scene', 'mirror', 'm1', 'm2', 'h1', 'q1', 'q2']) this.rt[k]?.dispose();
    const type = this.hdr;
    this.rt.scene = new WebGLRenderTarget(W, H, { type, samples: q.msaa, depthBuffer: true });
    this.rt.mirror = new WebGLRenderTarget(Math.max(1, Math.round(W * (q.mirror || 0.01))), Math.max(1, Math.round(H * (q.mirror || 0.01))), { type, depthBuffer: true });
    this.rt.m1 = new WebGLRenderTarget(Math.max(1, this.rt.mirror.width >> 1), Math.max(1, this.rt.mirror.height >> 1), { type, depthBuffer: false });
    this.rt.m2 = this.rt.m1.clone();
    this.rt.h1 = new WebGLRenderTarget(W >> 1 || 1, H >> 1 || 1, { type, depthBuffer: false });
    this.rt.q1 = new WebGLRenderTarget(W >> 2 || 1, H >> 2 || 1, { type, depthBuffer: false });
    this.rt.q2 = this.rt.q1.clone();
    this.U.uMirror.value = this.rt.m2.texture; this.U.uMirrorOn.value = q.mirror ? 1 : 0;
    const u = this.mats.final.uniforms;
    u.uScene.value = this.rt.scene.texture; u.uSoft.value = this.rt.q1.texture; u.uType.value = this.rt.type.texture; (u.uView.value as Vector2).set(this.w, this.h);
    this.U.uPx.value = H / (2 * Math.tan((16 * Math.PI) / 180));
    this.rig.aspect = this.w / this.h; this.rig.wide = this.w >= 900 && this.w / this.h > 1.15;
    for (const g of this.glass) g.r = parseFloat(getComputedStyle(g.el).borderTopLeftRadius) || 0;
    this.typeKey = ''; this.needs = 4;
  };

  private listen() {
    const { stage, canvas } = this.o;
    const on = <K extends keyof HTMLElementEventMap>(el: HTMLElement, k: K, f: (e: HTMLElementEventMap[K]) => void, opt?: AddEventListenerOptions) => {
      el.addEventListener(k, f as EventListener, opt); this.stop.push(() => el.removeEventListener(k, f as EventListener, opt));
    };
    let id = -1, x = 0, y = 0, moved = 0;
    const pinch = new Map<number, [number, number]>(); let gap = 0;
    on(stage, 'pointermove', (e) => {
      const b = canvas.getBoundingClientRect();
      this.mouse.set(e.clientX - b.left, e.clientY - b.top);
      this.overGlass = !!(e.target as HTMLElement).closest?.('[data-glass]');
      this.touch.z = Math.max(this.touch.z, 0.01);
      if (e.pointerType === 'mouse') this.rig.look(this.mouse.x / this.w - 0.5, this.mouse.y / this.h - 0.5);
      if (pinch.has(e.pointerId)) pinch.set(e.pointerId, [e.clientX, e.clientY]);
      if (pinch.size === 2) {
        const [a, c] = [...pinch.values()], d = Math.hypot(a[0] - c[0], a[1] - c[1]);
        if (gap) this.rig.zoom(gap / d);
        gap = d; this.needs = 3; return;
      }
      if (e.pointerId === id) {
        const dx = e.clientX - x, dy = e.clientY - y; x = e.clientX; y = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
        this.rig.drag(dx / this.w, e.pointerType === 'touch' ? 0 : dy / this.h);
      }
      this.needs = 3;
    });
    on(stage, 'pointerleave', () => { this.mouse.set(-1e4, -1e4); this.rig.look(0, 0); this.needs = 3; });
    on(stage, 'pointerdown', (e) => {
      this.pressing = 1;
      if (e.target !== canvas) return;
      if (e.pointerType === 'touch') pinch.set(e.pointerId, [e.clientX, e.clientY]);
      id = e.pointerId; x = e.clientX; y = e.clientY; moved = 0; this.rig.calm = true;
      const b = canvas.getBoundingClientRect(); this.mouse.set(e.clientX - b.left, e.clientY - b.top);
      if (e.pointerType === 'mouse') canvas.setPointerCapture(e.pointerId);
    });
    const up = (e: PointerEvent) => {
      this.pressing = 0; pinch.delete(e.pointerId); gap = 0;
      if (e.pointerId === id) {
        id = -1;
        if (moved < 6 && e.type === 'pointerup') { this.pointAt(); if (this.hoverSite) this.o.onPick(this.hoverSite.id); }
        if (e.pointerType === 'touch') this.mouse.set(-1e4, -1e4);
      }
      this.needs = 3;
    };
    on(stage, 'pointerup', up); on(stage, 'pointercancel', up);
    on(stage, 'wheel', (e) => { if (e.ctrlKey || e.metaKey) { e.preventDefault(); this.rig.zoom(Math.exp(e.deltaY * 0.004)); this.needs = 3; } }, { passive: false });
    on(canvas, 'webglcontextlost' as keyof HTMLElementEventMap, (e) => { e.preventDefault(); this.dispose(); this.o.onLost(); });
    const ro = new ResizeObserver(this.size); ro.observe(stage); this.stop.push(() => ro.disconnect());
    const io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; if (!this.visible) this.handBack(); this.wake(); }); io.observe(stage); this.stop.push(() => io.disconnect());
    const vis = () => this.wake(); document.addEventListener('visibilitychange', vis); this.stop.push(() => document.removeEventListener('visibilitychange', vis));
  }
  /** The stage has left the screen and stops drawing: every control gets its CSS glass back at once. */
  private handBack() { for (const g of this.glass) { g.a = 0; g.on = false; g.el.removeAttribute('data-gl'); } }
  private wake() { if (!this.raf && !this.dead && this.visible && !document.hidden) { this.last = 0; this.raf = requestAnimationFrame(this.tick); } }

  // ------------------------------------------------------------------ per frame
  private pass(name: string, to: WebGLRenderTarget | null) {
    this.quad.material = this.mats[name]; this.r.setRenderTarget(to); this.r.render(this.post, this.cam);
  }
  private blur(from: Texture, to: WebGLRenderTarget, sx: number, sy: number) {
    const u = this.mats.blur.uniforms; u.uSrc.value = from; (u.uStep.value as Vector2).set(sx, sy); this.pass('blur', to);
  }

  /** What lies under the pointer: nearest harbour lamp on screen, else the 25 km cell. */
  private pointAt() {
    const m = this.mouse, was = this.hoverSite; this.hoverSite = null;
    let best = 26;
    if (m.x > -1e3 && !this.overGlass) for (const s of this.o.sites) {
      const y0 = this.siteY(s);
      for (const dy of [0.1, 0.55, 1]) {
        this.v.set(toX(s.lon), y0 + dy, toZ(s.lat)).project(this.cam);
        const d = Math.hypot((this.v.x * 0.5 + 0.5) * this.w - m.x, (0.5 - this.v.y * 0.5) * this.h - m.y);
        if (this.v.z < 1 && d < best) { best = d; this.hoverSite = s; }
      }
    }
    if (was !== this.hoverSite) this.o.onSite(this.hoverSite);
    let hit: Hover | null = null;
    if (m.x > -1e3 && !this.overGlass && !this.hoverSite) {
      const f = this.o.fields, n = f.n, k0 = Math.floor(this.lead), k1 = Math.min(28, k0 + 1), w = this.lead - k0;
      const dir = this.v.set((m.x / this.w) * 2 - 1, 1 - (m.y / this.h) * 2, 0.5).unproject(this.cam).sub(this.cam.position).normalize();
      let y = 1.1;
      for (let i = 0; i < 4 && dir.y < -0.01; i++) {
        const t = (y - this.cam.position.y) / dir.y, X = this.cam.position.x + dir.x * t, Z = this.cam.position.z + dir.z * t;
        const c = Math.round((X / SPAN + 0.5) * (n - 1)), r = Math.round((Z / SPAN + 0.5) * (n - 1));
        if (c < 0 || r < 0 || c >= n || r >= n) { hit = null; break; }
        const k = r * n + c, a = f.anom[k0][k] * (1 - w) + f.anom[k1][k] * w, land = !f.ocean[k];
        y = land ? 1.4 : seaY(a);
        hit = { x: m.x, y: m.y, lat: 27.875 - r * 0.25, lon: 50.125 + c * 0.25, p: f.prob[k0][k] * (1 - w) + f.prob[k1][k] * w, anom: a, land };
      }
    }
    if (hit) (this.U.uHover.value as Vector2).set(toX(hit.lon), toZ(hit.lat));
    this.U.uHoverOn.value = hit && !hit.land ? 1 : 0;
    if (hit || this.hover) this.o.onHover(hit);
    this.hover = hit;
    this.o.canvas.style.cursor = this.hoverSite ? 'pointer' : 'grab';
  }
  private siteY(s: Site) { return Math.max(1.1, seaY(s.anom)) * this.U.uRise.value; }

  private tick = (now: number) => {
    this.raf = 0;
    if (this.dead || !this.visible || document.hidden) return;
    this.raf = requestAnimationFrame(this.tick);
    if (this.o.reduced && this.needs <= 0) return;
    this.needs--;
    const raw = this.last ? (now - this.last) / 1000 : 1 / 60, dt = Math.min(raw, 0.1);
    this.last = now; this.t += this.o.reduced ? 0 : dt;
    this.adapt(raw);
    const U = this.U, k = (rate: number) => 1 - Math.exp(-dt * rate);

    // entrance: water drains off the lens while the block swells out of the flat sea
    if (this.riseT < 1 && this.frames > 2) { this.riseT = Math.min(1, this.riseT + dt / 2.6); U.uRise.value = 1 - Math.pow(1 - this.riseT, 3); }
    if (this.heat < 1 && this.riseT > 0.28) { this.heat = Math.min(1, this.heat + dt / 2.7); U.uIgnite.value = this.heat; (U.uGlow.value as Vector3).set(0.5, 0.12, 0.05).multiplyScalar(this.heat); }
    if (this.wet > 0 && this.frames > 2) this.wet = Math.max(0, this.wet - dt / 3.4);
    this.mats.final.uniforms.uWet.value = Math.pow(this.wet, 1.5);
    if (this.riseT > 0.35 || this.o.reduced) {
      const gap = this.target - this.lead;
      this.lead = Math.abs(gap) < 0.002 ? this.target : this.lead + gap * k(this.leadRate);
    }
    U.uTime.value = this.t; U.uLead.value = this.lead; U.uMode.value += (this.mode - U.uMode.value) * k(3.4); U.uWarm.value += (this.warm - U.uWarm.value) * (this.o.reduced ? 1 : k(2));

    this.rig.update(this.cam, dt, this.t, this.w, this.h);
    this.cam.updateMatrixWorld();
    this.eye.copy(this.cam.position);
    this.inv.copy(this.cam.projectionMatrix).multiply(this.cam.matrixWorldInverse).invert();
    if (!this.o.reduced || this.mouse.x > -1e3 || this.hover) this.pointAt();

    // selected harbour: lamp, rings and its floating label
    const sel = this.selected, a = this.pins.array as Float32Array;
    this.o.sites.forEach((s, i) => { a[i * 4 + 2] += ((s === sel ? 1 : 0) - a[i * 4 + 2]) * (this.o.reduced ? 1 : k(6)); a[i * 4 + 3] += ((s === this.hoverSite ? 1 : 0) - a[i * 4 + 3]) * k(12); });
    this.pins.needsUpdate = true;
    if (sel) (U.uPick.value as Vector3).set(toX(sel.lon), toZ(sel.lat), this.o.reduced ? 0 : this.riseT);
    this.place();

    this.o.onFrame({ t: this.t, dt, lead: this.lead, p: this.rig.at });
    this.lenses(dt);
    this.draw();
    if (++this.frames === 3) this.o.onReady();
  };

  private place() {
    const el = this.labelEl; if (!el) return;
    const s = this.hoverSite ?? this.selected; if (!s) { el.style.opacity = '0'; return; }
    this.v.set(toX(s.lon), this.siteY(s) + (s === this.selected ? 2.35 : 1.35), toZ(s.lat)).project(this.cam);
    const x = (this.v.x * 0.5 + 0.5) * this.w, y = (0.5 - this.v.y * 0.5) * this.h, half = el.offsetWidth / 2;
    const cx = Math.max(half + 10, Math.min(this.w - half - 10, x)), off = this.v.z > 1 || x < -40 || x > this.w + 40 || y < 40 || (!this.rig.wide && this.rig.at < 0.84); // on a phone the words own that space
    el.style.opacity = off ? '0' : String(Math.max(0, Math.min(1, (this.riseT - 0.6) * 4)));
    el.style.transform = `translate3d(${cx.toFixed(1)}px, ${Math.max(el.offsetHeight + 70, y).toFixed(1)}px, 0) translate(-50%, -112%)`;
  }

  private lenses(dt: number) {
    const u = this.mats.final.uniforms, rects = u.uRect.value as Vector4[], skins = u.uSkin.value as Vector4[], c = this.o.canvas.getBoundingClientRect();
    for (let i = 0; i < MAX_GLASS; i++) {
      const g = this.glass[i];
      if (!g) { skins[i].set(0, 0, 0, 0); continue; }
      if (g.born < 0 && this.frames > 2) g.born = this.t;
      const due = this.o.reduced || (g.born >= 0 && this.t - g.born >= (g.delay ?? 0)); // with reduced motion time stands still
      const want = (g.show ? g.show() : 1) * (due ? 1 : 0);
      g.a += (want - g.a) * (this.o.reduced ? 1 : 1 - Math.exp(-dt * 5.5));
      // the control keeps its plain CSS glass until the drawn glass is really there, so its label is readable throughout
      const on = g.a > 0.5; if (on !== g.on) { g.on = on; g.el.toggleAttribute('data-gl', on); }
      if (g.a < 0.004) { skins[i].set(0, 0, 0, 0); continue; }
      const b = g.el.getBoundingClientRect(), grow = 1 - 0.22 * Math.pow(1 - g.a, 2);
      rects[i].set(b.left - c.left + b.width / 2, c.bottom - b.bottom + b.height / 2, (b.width / 2) * grow, (b.height / 2) * grow);
      skins[i].set(Math.min(g.r || 999, b.height / 2), g.frost ?? 1, Math.min(1, g.a * 1.15), g.tint === 'coral' ? 1 : g.tint === 'lens' ? 2 : 0);
    }
    this.touch.x = this.mouse.x; this.touch.y = this.h - this.mouse.y;
    this.touch.z += ((this.overGlass && this.mouse.x > -1e3 ? 1 : 0) - this.touch.z) * (1 - Math.exp(-dt * 9));
    this.touch.w += (this.pressing - this.touch.w) * (1 - Math.exp(-dt * 16));
    this.typeShow += (this.typeWant - this.typeShow) * (this.o.reduced ? 1 : 1 - Math.exp(-dt * 6));
    u.uTypeOn.value = this.typeShow < 0.004 ? 0 : this.typeShow;
    if (this.typeEl && this.typeShow > 0.004) {
      const b = this.typeEl.getBoundingClientRect();
      (u.uTypeRect.value as Vector4).set(b.left - c.left + b.width / 2, c.bottom - b.bottom + b.height / 2, b.width / 2, b.height / 2);
    }
  }

  private draw() {
    const { r, U, rt, world, block, cam } = this, q = TIERS[this.tier];
    const eye = U.uEye.value as Vector3;
    if (q.mirror) {
      block.matrix.makeScale(1, -1, 1).setPosition(0, 2 * WATER_Y, 0); world.updateMatrixWorld(true);
      eye.set(this.eye.x, 2 * WATER_Y - this.eye.y, this.eye.z); U.uFlip.value = -1; this.water.visible = false; this.sparks.visible = false;
      // the sky pass needs the true eye; it is recovered from the inverse matrix, so shift it back for that material only
      this.mats.sky.uniforms = { ...U, uEye: { value: this.eye } };
      r.setRenderTarget(rt.mirror); r.clear(); r.render(world, cam);
      this.blur(rt.mirror.texture, rt.m1, 0.8 / rt.m1.width, 0); this.blur(rt.m1.texture, rt.m2, 0, 1.3 / rt.m1.height);
      this.water.visible = true; this.sparks.visible = true; U.uFlip.value = 1;
    }
    block.matrix.identity(); world.updateMatrixWorld(true); eye.copy(this.eye);
    r.setRenderTarget(rt.scene); r.clear(); r.render(world, cam);
    const h = rt.h1, a = rt.q1, b = rt.q2;
    this.blur(rt.scene.texture, h, 1 / h.width, 0); this.blur(h.texture, a, 0, 1 / h.height);
    this.blur(a.texture, b, 1 / a.width, 0); this.blur(b.texture, a, 0, 1 / a.height);
    this.blur(a.texture, b, 1.7 / a.width, 0); this.blur(b.texture, a, 0, 1.7 / a.height);
    this.pass('final', null);
  }

  /** Steps the picture quality down until frames are comfortable; never a slideshow, never a fan. */
  private adapt(raw: number) {
    if (this.forced || this.o.reduced || raw > 1.5 || this.frames < 12) return;
    this.slow = this.slow * 0.94 + raw * 0.06;
    if (this.frames > 45 && this.tier > 0 && this.slow > 0.026) { this.tier--; this.slow = 0; this.frames = 12; this.build(); this.size(); }
  }

  dispose() {
    if (this.dead) return;
    this.dead = true; this.handBack(); cancelAnimationFrame(this.raf); this.stop.forEach((f) => f());
    Object.values(this.rt).forEach((t) => t.dispose()); Object.values(this.mats).forEach((m) => m.dispose());
    this.world.traverse((m) => (m as Mesh).geometry?.dispose());
    for (const k of ['uField', 'uRelief', 'uNoise']) (this.U[k].value as Texture).dispose();
    this.typeTex.dispose(); this.r.dispose();
  }
}

export async function loadRelief() { const i = new Image(); i.src = 'relief.png'; await i.decode(); return i; }
export { BASE_Y };
