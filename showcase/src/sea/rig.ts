import { Vector3, type PerspectiveCamera } from 'three';

/** One camera position. Angles in radians, `dist` in degrees of longitude, `sx`/`sy` push the picture right/down (share of the frame). */
interface Shot { yaw: number; pitch: number; dist: number; x: number; y: number; z: number; fov: number; sx: number; sy: number }
interface Stop { from: number; to: number; wide: Shot; tall: Shot }

/** The voyage: where the camera rests for each stretch of scrolling. It flies between them. */
const STOPS: Stop[] = [
  { // the whole basin
    from: 0, to: 0.06,
    wide: { yaw: -0.50, pitch: 0.385, dist: 69, x: 0.4, y: -0.6, z: 0.6, fov: 32, sx: 0.158, sy: -0.025 },
    tall: { yaw: -0.46, pitch: 0.60, dist: 97, x: 0.6, y: 0, z: 0, fov: 32, sx: 0.0, sy: 0.085 },
  },
  { // low over the water off Karnataka, looking at the harbour lights and the Western Ghats
    from: 0.24, to: 0.38,
    wide: { yaw: -0.98, pitch: 0.20, dist: 11.5, x: 9.9, y: 1.5, z: 0.5, fov: 40, sx: 0.215, sy: 0.075 },
    tall: { yaw: -1.02, pitch: 0.30, dist: 15, x: 9.6, y: 1.3, z: 0.6, fov: 42, sx: 0.0, sy: 0.10 },
  },
  { // from above, for the four weeks
    from: 0.52, to: 0.76,
    wide: { yaw: -0.12, pitch: 1.02, dist: 58, x: 0, y: 0, z: 0.4, fov: 32, sx: 0.185, sy: 0.0 },
    tall: { yaw: -0.10, pitch: 1.10, dist: 96, x: 0.4, y: 0, z: 0, fov: 32, sx: 0.0, sy: 0.10 },
  },
  { // one harbour
    from: 0.90, to: 1,
    wide: { yaw: -0.72, pitch: 0.33, dist: 8.2, x: 0, y: 1.7, z: 0, fov: 38, sx: -0.16, sy: 0.05 },
    tall: { yaw: -0.72, pitch: 0.38, dist: 11.5, x: 0, y: 1.4, z: 0, fov: 40, sx: 0.0, sy: -0.13 },
  },
];

const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const ease = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);

function blend(a: Shot, b: Shot, t: number): Shot {
  const e = ease(t), out = {} as Shot;
  for (const k of Object.keys(a) as (keyof Shot)[]) out[k] = mix(a[k], b[k], e);
  out.dist = Math.exp(mix(Math.log(a.dist), Math.log(b.dist), e));          // even-feeling zoom
  // travel over the ground while still high, so a dive lands on its target
  const g = a.dist > b.dist ? 1 - Math.pow(1 - e, 1.8) : Math.pow(e, 1.8);
  out.x = mix(a.x, b.x, g); out.z = mix(a.z, b.z, g);
  return out;
}

export class Rig {
  aspect = 1.6; wide = true; calm = false;
  progress = 0;            // scroll, 0..1
  at = 0;                  // eased progress the camera is really at
  focus: [number, number] | null = null;
  private intro: number;
  private yaw = 0; private pitch = 0; private vy = 0; private vp = 0; private z = 1; private zt = 1;
  private lx = 0; private ly = 0; private tx = 0; private ty = 0;
  private fx = 10.7; private fz = 0.6;
  private aim = new Vector3();

  constructor(private reduced: boolean) { this.intro = reduced ? 1 : 0; }
  look(x: number, y: number) { this.tx = x; this.ty = y; }
  drag(dx: number, dy: number) { this.vy = -dx * 2.6; this.vp = dy * 1.6; this.yaw += this.vy; this.pitch += this.vp; }
  zoom(f: number) { this.zt = Math.max(0.45, Math.min(1.35, this.zt * f)); }

  private shot(p: number): Shot {
    const pick = (s: Stop) => {
      const v = { ...(this.wide ? s.wide : s.tall) };
      if (s === STOPS[STOPS.length - 1]) { v.x = this.fx; v.z = this.fz; }
      if (!this.wide) v.dist *= Math.max(0.82, Math.min(1.5, 0.56 / this.aspect));
      return v;
    };
    for (let i = 0; i < STOPS.length; i++) {
      const s = STOPS[i], n = STOPS[i + 1];
      if (p <= s.to || !n) return pick(s);
      if (p < n.from) return blend(pick(s), pick(n), (p - s.to) / (n.from - s.to));
    }
    return pick(STOPS[0]);
  }

  update(cam: PerspectiveCamera, dt: number, t: number, w: number, h: number) {
    const k = (r: number) => (this.reduced ? 1 : 1 - Math.exp(-dt * r));
    this.at += (this.progress - this.at) * k(6.5);
    if (Math.abs(this.progress - this.at) < 1e-5) this.at = this.progress;
    if (this.focus) { this.fx += (this.focus[0] - this.fx) * k(3.2); this.fz += (this.focus[1] - this.fz) * k(3.2); }
    if (this.intro < 1) this.intro = Math.min(1, this.intro + dt / 3.6);
    this.lx += (this.tx - this.lx) * k(3); this.ly += (this.ty - this.ly) * k(3);
    this.vy *= Math.exp(-dt * 4); this.vp *= Math.exp(-dt * 4);
    this.yaw = Math.max(-0.9, Math.min(0.9, this.yaw + this.vy * dt * 6)); this.pitch = Math.max(-0.32, Math.min(0.5, this.pitch + this.vp * dt * 6));
    this.z += (this.zt - this.z) * k(8);
    // away from the opening shot, hand-turned angles relax so each chapter stays framed
    const away = Math.min(1, Math.max(0, (this.at - 0.05) / 0.1)); this.yaw *= 1 - away * k(1.6); this.pitch *= 1 - away * k(1.6);
    if (away > 0.5) this.zt += (1 - this.zt) * k(1.6);

    const s = this.shot(this.at), i = 1 - Math.pow(1 - this.intro, 4), sway = this.reduced || this.calm ? 0 : 1;
    const yaw = s.yaw + this.yaw - this.lx * 0.10 + sway * Math.sin(t * 0.13) * 0.055 + (1 - i) * 0.75;
    const pitch = Math.max(0.05, Math.min(1.45, mix(0.045, s.pitch, i) + this.pitch + this.ly * 0.05 + sway * Math.sin(t * 0.17 + 1) * 0.012));
    const dist = s.dist * this.z * mix(0.52, 1, i), c = Math.cos(pitch);
    this.aim.set(s.x, s.y, s.z);
    cam.position.set(s.x + Math.sin(yaw) * c * dist, s.y + Math.sin(pitch) * dist, s.z + Math.cos(yaw) * c * dist);
    cam.position.y = Math.max(cam.position.y, -2.4);
    cam.up.set(0, 1, 0); cam.lookAt(this.aim);
    cam.fov = s.fov; cam.aspect = w / h;
    cam.setViewOffset(w, h, -s.sx * w, -s.sy * h, w, h);
    cam.updateProjectionMatrix();
  }
}
