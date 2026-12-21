import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from 'react';
import type { OrbitControls as OrbitImpl } from 'three-stdlib';
import type { Fields, Site } from '../data';

// Geometry: one vertex per 0.25° satellite cell centre (50.125–77.875°E, 0.125–27.875°N), so every facet is real data.
const SPAN = 27.75;
const LON_C = 64, LAT_C = 14;
export const toX = (lon: number) => lon - LON_C;
export const toZ = (lat: number) => -(lat - LAT_C);
const LAND_H = 0.55;
const BASE_Y = -2.2;
export const seaHeight = (anom: number) => 0.2 + Math.max(-1.6, Math.min(3.2, anom)) * 0.85;

/** Entrance: the basin rises from a flat sheet. `v` runs 0 to 1; `y()` is the vertical scale it gives. */
interface Rise { v: number; y: () => number; pins: () => number }
const makeRise = (v: number): Rise => {
  const r: Rise = {
    v,
    y: () => 0.03 + 0.97 * (1 - Math.pow(1 - r.v, 3)),
    pins: () => Math.max(0, Math.min(1, (r.v - 0.55) / 0.45)),
  };
  return r;
};
const WIDE_SHIFT = 0.165; // wide screens: push the basin right of centre, clear of the headline

const vertex = /* glsl */ `
attribute float aProb; attribute float aAnom; attribute float aOcean;
varying float vProb; varying float vAnom; varying float vOcean; varying vec3 vW;
void main() {
  vProb = aProb; vAnom = aAnom; vOcean = aOcean;
  vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;

const fragment = /* glsl */ `
uniform float uMode; uniform vec2 uHover; uniform float uHoverOn;
varying float vProb; varying float vAnom; varying float vOcean; varying vec3 vW;
vec3 ramp5(float t, vec3 a, vec3 b, vec3 c, vec3 d, vec3 e) {
  t = clamp(t, 0.0, 1.0) * 4.0;
  if (t < 1.0) return mix(a, b, t); if (t < 2.0) return mix(b, c, t - 1.0);
  if (t < 3.0) return mix(c, d, t - 2.0); return mix(d, e, t - 3.0);
}
vec3 heat(float p) { // calm sea recedes into the ground; heat glows; lightness rises monotonically
  p = clamp(p, 0.0, 1.0);
  if (p < 0.5) return ramp5(p / 0.5, vec3(0.051,0.239,0.271), vec3(0.090,0.255,0.275), vec3(0.165,0.271,0.282), vec3(0.290,0.255,0.247), vec3(0.478,0.231,0.192));
  return ramp5((p - 0.5) / 0.5, vec3(0.478,0.231,0.192), vec3(0.710,0.267,0.196), vec3(0.890,0.369,0.243), vec3(1.0,0.580,0.420), vec3(1.0,0.886,0.824));
}
vec3 diverge(float a) { // blue <- neutral grey -> red, symmetric arms
  float t = clamp(a / 2.4, -1.0, 1.0);
  vec3 neutral = vec3(0.239,0.267,0.278);
  return t < 0.0 ? mix(neutral, vec3(0.169,0.420,0.820), -t) : mix(neutral, vec3(0.878,0.282,0.282), t);
}
float gridline(float v, float w) { float d = abs(fract(v - 0.5) - 0.5) / fwidth(v); return 1.0 - smoothstep(0.0, w, d); }
void main() {
  vec3 n = normalize(cross(dFdx(vW), dFdy(vW)));
  if (n.y < 0.0) n = -n;
  vec3 L = normalize(vec3(-0.45, 0.85, 0.35));
  float shade = 0.62 + 0.38 * max(dot(n, L), 0.0);
  float ocean = smoothstep(0.35, 0.65, vOcean);
  vec3 sea = mix(heat(vProb), diverge(vAnom), uMode);
  vec3 land = vec3(0.110, 0.157, 0.165);
  vec3 col = mix(land, sea, ocean) * shade;
  float lon = vW.x + 64.0, lat = -vW.z + 14.0;
  float g = max(gridline(lon / 5.0, 1.0), gridline(lat / 5.0, 1.0)) * ocean;
  col = mix(col, vec3(0.75, 0.88, 0.85), g * 0.10);
  float coast = 1.0 - smoothstep(0.0, 1.6, abs(vOcean - 0.5) / max(fwidth(vOcean), 1e-4));
  col = mix(col, vec3(0.82, 0.93, 0.90), coast * 0.8);
  float d = length(vec2(lon, lat) - uHover);
  float ring = (1.0 - smoothstep(0.03, 0.09, abs(d - 0.42))) * uHoverOn;
  col = mix(col, vec3(1.0), ring);
  gl_FragColor = vec4(col, 1.0);
}`;

export interface Hover { x: number; y: number; lat: number; lon: number; p: number; anom: number; land: boolean }

interface SurfaceProps {
  fields: Fields; lead: number; mode: number; onHover: (h: Hover | null) => void;
}

function lerpField(f: Float32Array[], lead: number, k: number) {
  const t0 = Math.floor(lead), t1 = Math.min(t0 + 1, f.length - 1), w = lead - t0;
  return f[t0][k] * (1 - w) + f[t1][k] * w;
}

function Surface({ fields, lead, mode, onHover }: SurfaceProps) {
  const n = fields.n;
  const geo = useMemo(() => {
    const g = new THREE.PlaneGeometry(SPAN, SPAN, n - 1, n - 1);
    g.rotateX(-Math.PI / 2);
    g.setAttribute('aProb', new THREE.BufferAttribute(new Float32Array(n * n), 1));
    g.setAttribute('aAnom', new THREE.BufferAttribute(new Float32Array(n * n), 1));
    g.setAttribute('aOcean', new THREE.BufferAttribute(Float32Array.from(fields.ocean), 1));
    return g;
  }, [fields, n]);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: vertex, fragmentShader: fragment,
    uniforms: { uMode: { value: 0 }, uHover: { value: new THREE.Vector2() }, uHoverOn: { value: 0 } },
  }), []);
  const shown = useRef({ lead: -1, mode: -1 });

  useFrame((_, dt) => {
    const u = mat.uniforms;
    u.uMode.value += (mode - u.uMode.value) * Math.min(1, dt * 6);
    if (Math.abs(shown.current.lead - lead) < 1e-4) return;
    shown.current.lead = lead;
    const pos = geo.attributes.position as THREE.BufferAttribute;
    const ap = geo.attributes.aProb as THREE.BufferAttribute;
    const aa = geo.attributes.aAnom as THREE.BufferAttribute;
    for (let k = 0; k < n * n; k++) {
      const a = lerpField(fields.anom, lead, k);
      ap.array[k] = lerpField(fields.prob, lead, k);
      aa.array[k] = a;
      pos.array[k * 3 + 1] = fields.ocean[k] ? seaHeight(a) : LAND_H;
    }
    pos.needsUpdate = ap.needsUpdate = aa.needsUpdate = true;
    geo.computeBoundingSphere();
  });

  const move = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const lon = e.point.x + LON_C, lat = -e.point.z + LAT_C;
    const col = Math.round((lon - 50.125) / 0.25), row = Math.round((27.875 - lat) / 0.25);
    if (col < 0 || row < 0 || col >= n || row >= n) { onHover(null); return; }
    const k = row * n + col;
    mat.uniforms.uHover.value.set(50.125 + col * 0.25, 27.875 - row * 0.25);
    mat.uniforms.uHoverOn.value = fields.ocean[k] ? 1 : 0;
    const box = (e.nativeEvent.target as HTMLElement).getBoundingClientRect();
    onHover({ x: e.nativeEvent.clientX - box.left, y: e.nativeEvent.clientY - box.top, lat: 27.875 - row * 0.25,
      lon: 50.125 + col * 0.25, p: lerpField(fields.prob, lead, k), anom: lerpField(fields.anom, lead, k), land: !fields.ocean[k] });
  };
  const leave = () => { mat.uniforms.uHoverOn.value = 0; onHover(null); };
  return <mesh geometry={geo} material={mat} onPointerMove={move} onPointerOut={leave} />;
}

const TOP = new THREE.Color('#0e3e45'), BOT = new THREE.Color('#03161a');

/** Side walls of the ocean block: a strip under each edge of the surface, re-shaped as the surface moves. */
function Skirt({ fields, lead }: { fields: Fields; lead: number }) {
  const n = fields.n, step = SPAN / (n - 1), half = SPAN / 2;
  const edge = useMemo(() => {
    const ks: number[] = [], xz: [number, number][] = [];
    for (let c = 0; c < n; c++) { ks.push(c); xz.push([-half + c * step, -half]); }                       // north
    for (let r = 1; r < n; r++) { ks.push(r * n + n - 1); xz.push([half, -half + r * step]); }            // east
    for (let c = n - 2; c >= 0; c--) { ks.push((n - 1) * n + c); xz.push([-half + c * step, half]); }      // south
    for (let r = n - 2; r >= 1; r--) { ks.push(r * n); xz.push([-half, -half + r * step]); }               // west
    return { ks, xz };
  }, [n, half, step]);
  const geo = useMemo(() => {
    const m = edge.ks.length, pos = new Float32Array(m * 2 * 3), col = new Float32Array(m * 2 * 3), idx: number[] = [];
    for (let i = 0; i < m; i++) {
      const [x, z] = edge.xz[i];
      pos.set([x, 0, z, x, BASE_Y, z], i * 6);
      col.set([TOP.r, TOP.g, TOP.b, BOT.r, BOT.g, BOT.b], i * 6);
      const j = (i + 1) % m;
      idx.push(i * 2, j * 2, i * 2 + 1, j * 2, j * 2 + 1, i * 2 + 1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setIndex(idx);
    return g;
  }, [edge]);
  const shown = useRef(-1);
  useFrame(() => {
    if (Math.abs(shown.current - lead) < 1e-4) return;
    shown.current = lead;
    const pos = geo.attributes.position as THREE.BufferAttribute;
    edge.ks.forEach((k, i) => { pos.array[i * 6 + 1] = fields.ocean[k] ? seaHeight(lerpField(fields.anom, lead, k)) : LAND_H; });
    pos.needsUpdate = true;
    geo.computeBoundingSphere();
  });
  return <mesh geometry={geo}><meshBasicMaterial vertexColors side={THREE.DoubleSide} /></mesh>;
}

function Pins({ fields, sites, lead, selected, onSelect, rise }: { fields: Fields; sites: Site[]; lead: number; selected: string; onSelect: (id: string) => void; rise: Rise }) {
  const n = fields.n;
  const g = useRef<THREE.Group>(null);
  useFrame(() => {
    const grp = g.current;
    if (!grp) return;
    const ys = rise.y(), sc = rise.pins();
    grp.children.forEach((c) => { c.position.y = (c.userData.h as number) * ys; c.scale.setScalar(Math.max(1e-3, sc)); });
  });
  const cell = (s: Site) => {
    const col = Math.round((s.lon - 50.125) / 0.25), row = Math.round((27.875 - s.lat) / 0.25);
    return Math.max(0, Math.min(n - 1, row)) * n + Math.max(0, Math.min(n - 1, col));
  };
  return (
    <group ref={g}>
      {sites.map((s) => {
        const k = cell(s), h = seaHeight(lerpField(fields.anom, lead, k)), on = s.id === selected;
        return (
          <group key={s.id} position={[toX(s.lon), h * rise.y(), toZ(s.lat)]} userData={{ h }}>
            <mesh position={[0, 0.55, 0]} onClick={(e) => { e.stopPropagation(); onSelect(s.id); }}>
              <cylinderGeometry args={[0.025, 0.025, 1.1, 6]} />
              <meshBasicMaterial color={on ? '#ff9a80' : '#cfe7e1'} transparent opacity={on ? 1 : 0.7} />
            </mesh>
            <mesh position={[0, 1.12, 0]} onClick={(e) => { e.stopPropagation(); onSelect(s.id); }}>
              <sphereGeometry args={[on ? 0.22 : 0.13, 16, 12]} />
              <meshBasicMaterial color={on ? '#ec5a3a' : '#e9f4f1'} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}

/** Keeps a DOM label pinned above the selected harbour (screen-space projection each frame). */
function Projector({ target, label, rise }: { target: [number, number, number] | null; label: RefObject<HTMLDivElement | null>; rise: Rise }) {
  const { camera, size } = useThree();
  const v = useMemo(() => new THREE.Vector3(), []);
  useFrame(() => {
    const el = label.current;
    if (!el) return;
    if (!target) { el.style.opacity = '0'; return; }
    v.set(target[0], target[1] * rise.y(), target[2]).project(camera);
    const x = (v.x * 0.5 + 0.5) * size.width, y = (-v.y * 0.5 + 0.5) * size.height;
    el.style.opacity = v.z < 1 ? String(rise.pins()) : '0';
    const half = el.offsetWidth / 2;
    const cx = Math.max(half + 8, Math.min(size.width - half - 8, x));
    el.style.transform = `translate(${cx}px, ${Math.max(el.offsetHeight + 8, y)}px) translate(-50%, -130%)`;
  });
  return null;
}

/** Portrait screens need more distance to fit the 28-degree basin; wide ones shift it right of the headline. */
function Fit() {
  const { camera, size } = useThree();
  useEffect(() => {
    const cam = camera as THREE.PerspectiveCamera;
    const aspect = size.width / Math.max(1, size.height);
    const wide = size.width >= 900 && aspect >= 1.3;
    const k = aspect < 1.2 ? Math.min(1.7, 1.0 / aspect + 0.3) : wide ? 1.36 : 1;
    cam.position.set(-15 * k, 29 * k, 40 * k);
    if (wide) cam.setViewOffset(size.width, size.height, -size.width * WIDE_SHIFT, 0, size.width, size.height);
    else cam.clearViewOffset();
    cam.updateProjectionMatrix();
  }, [camera, size.width, size.height]);
  return null;
}

/** Raises the basin once the first frame is on screen: the surface and its walls grow out of a flat sheet. */
function RiseGroup({ rise, start, children }: { rise: Rise; start: boolean; children: ReactNode }) {
  const g = useRef<THREE.Group>(null);
  const t = useRef(0);
  useFrame((_, dt) => {
    if (start && rise.v < 1) {
      t.current += Math.min(dt, 0.05);
      rise.v = Math.max(0, Math.min(1, (t.current - 0.15) / 2.0));
    }
    if (g.current) g.current.scale.y = rise.y();
  });
  return <group ref={g} scale={[1, rise.y(), 1]}>{children}</group>;
}

function Drift({ enabled, ctl }: { enabled: boolean; ctl: RefObject<OrbitImpl | null> }) {
  // Gentle back-and-forth sweep instead of a full spin; stops on interaction and under reduced motion.
  const dir = useRef(1);
  useEffect(() => {
    const el = ctl.current?.domElement as HTMLElement | undefined;
    if (el) el.style.touchAction = 'pan-y';
  }, [ctl]);
  useFrame(() => {
    const c = ctl.current;
    if (!c) return;
    const az = c.getAzimuthalAngle();
    if (az > 0.42) dir.current = -1;
    if (az < -0.42) dir.current = 1;
    c.autoRotateSpeed = 0.22 * dir.current;
  });
  return <OrbitControls ref={ctl} makeDefault target={[1.5, -0.4, 1]} enablePan={false} enableDamping dampingFactor={0.08}
    minDistance={14} maxDistance={110} minPolarAngle={0.25} maxPolarAngle={1.18} minAzimuthAngle={-0.9} maxAzimuthAngle={0.9}
    autoRotate={enabled} rotateSpeed={0.6} zoomSpeed={0.7} enableZoom={false} />;
}

export interface HeatSeaProps {
  fields: Fields; sites: Site[]; lead: number; mode: number; selected: string;
  onSelect: (id: string) => void; label: string; start: boolean;
}

export default function HeatSea({ fields, sites, lead, mode, selected, onSelect, label, start }: HeatSeaProps) {
  const box = useRef<HTMLDivElement>(null);
  const ctl = useRef<OrbitImpl>(null);
  const [live, setLive] = useState(false);
  const [visible, setVisible] = useState(true);
  const [hover, setHover] = useState<Hover | null>(null);
  const [touched, setTouched] = useState(false);
  const reduced = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, []);
  const rise = useMemo(() => makeRise(reduced ? 1 : 0), [reduced]);
  const zoomFor = (on: boolean) => { if (ctl.current) ctl.current.enableZoom = on; };
  const labelRef = useRef<HTMLDivElement>(null);
  const sel = sites.find((s) => s.id === selected);
  const selK = sel ? Math.max(0, Math.min(fields.n - 1, Math.round((27.875 - sel.lat) / 0.25))) * fields.n + Math.max(0, Math.min(fields.n - 1, Math.round((sel.lon - 50.125) / 0.25))) : -1;
  const selH = selK >= 0 ? seaHeight(lerpField(fields.anom, lead, selK)) + 1.35 : 0;
  const selP = selK >= 0 ? Math.round(lerpField(fields.prob, lead, selK) * 100) : 0;
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting && !document.hidden), { threshold: 0.01 });
    io.observe(el);
    const vis = () => setVisible(!document.hidden);
    document.addEventListener('visibilitychange', vis);
    return () => { io.disconnect(); document.removeEventListener('visibilitychange', vis); };
  }, []);
  return (
    <div className={`canvas-box${live ? ' live' : ''}`} ref={box} role="img" aria-label={label}
      onPointerDown={(e) => { setTouched(true); if (e.pointerType === 'touch') zoomFor(true); }}
      onWheelCapture={(e) => zoomFor(e.ctrlKey || e.metaKey)}>
      <Canvas dpr={[1, 2]} frameloop={visible ? 'always' : 'never'} camera={{ position: [-15, 29, 40], fov: 34, near: 0.5, far: 260 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance', preserveDrawingBuffer: true }}
        onCreated={() => requestAnimationFrame(() => requestAnimationFrame(() => setLive(true)))}>
        <fog attach="fog" args={['#062b31', 72, 130]} />
        <RiseGroup rise={rise} start={start && live}>
          <Surface fields={fields} lead={lead} mode={mode} onHover={setHover} />
          <Skirt fields={fields} lead={lead} />
        </RiseGroup>
        <Pins fields={fields} sites={sites} lead={lead} selected={selected} onSelect={onSelect} rise={rise} />
        <Fit />
        <Drift enabled={!reduced && !touched} ctl={ctl} />
        <Projector target={sel ? [toX(sel.lon), selH, toZ(sel.lat)] : null} label={labelRef} rise={rise} />
      </Canvas>
      {sel && (
        <div ref={labelRef} className="pinlabel" aria-hidden="true">
          <b>{sel.name}</b> {selP}% <span className="kn">{sel.kn}</span>
        </div>
      )}
      {hover && (
        <div className={`tip${hover.x > (box.current?.clientWidth ?? 9999) - 300 ? ' flip' : ''}`} style={{ left: hover.x, top: hover.y }}>
          {hover.land ? <span>Land</span> : (
            <>
              <b>{Math.round(hover.p * 100)}%</b> chance of heatwave conditions<br />
              {hover.anom >= 0 ? '+' : ''}{hover.anom.toFixed(1)} °C vs normal<br />
              <span className="small">{hover.lat.toFixed(2)}°N {hover.lon.toFixed(2)}°E</span>
            </>
          )}
        </div>
      )}
    </div>
  );
}
