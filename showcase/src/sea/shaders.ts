/** GLSL for the 3D sea. World units are degrees: x = lon - 64, z = 14 - lat, so every position is a real place. */

export const SPAN = 27.75;
export const BASE_Y = -3.6;
export const WATER_Y = -3.25;
const F = (v: number) => v.toFixed(4);

/** Data lookups shared by the surface, its walls, the sparks and the harbour lights. */
const data = /* glsl */ `
precision highp sampler2DArray;
uniform sampler2DArray uField;   // 29 layers (today + 28 days): r = heatwave chance, g = temperature anomaly in deg C
uniform sampler2D uRelief;       // r = sqrt(land height / 4000 m), g = signed distance to the coast; last 4 rows = edge depths
uniform float uLead, uRise, uMode, uTime, uIgnite;
vec2 toUV(vec2 xz) { return xz / ${F(SPAN)} + .5; }
vec2 field(vec2 uv) {
  vec2 f = (uv * 111. + .5) / 112.;
  float k = floor(uLead);
  return mix(texture(uField, vec3(f, k)).rg, texture(uField, vec3(f, min(k + 1., 28.))).rg, uLead - k);
}
vec2 relief(vec2 uv) { return texture(uRelief, (clamp(uv, 0., 1.) * 639. + .5) / vec2(640., 644.)).rg; }
float shore(float g) { return (g * 255. - 128.) / 6.; }                 // relief pixels from the coast, sea positive
// opening: heat catches at Malpe and spreads across the basin; x = how lit, y = the burning front
vec2 ignite(vec2 xz) { float w = uIgnite * 1.35 - length(xz - vec2(10.7, .65)) / 33.; return vec2(smoothstep(0., .20, w), exp(-pow((w - .035) * 17., 2.)) * step(uIgnite, .999)); }
float seaY(float anom) { return .2 + clamp(anom, -1.6, 3.2) * .85; }
float landY(float r) { return 1.24 + r * r * 3.0; }
float heightAt(vec2 uv) {
  vec2 r = relief(uv);
  float s = shore(r.g), sea = seaY(field(uv).g), inland = smoothstep(.2, -9., s);
  return mix(.75, mix(sea, max(sea, landY(r.r)), inland), uRise);
}`;

const ramps = /* glsl */ `
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
vec3 ramp5(float t, vec3 a, vec3 b, vec3 c, vec3 d, vec3 e) {
  t = clamp(t, 0., 1.) * 4.;
  if (t < 1.) return mix(a, b, t); if (t < 2.) return mix(b, c, t - 1.);
  if (t < 3.) return mix(c, d, t - 2.); return mix(d, e, t - 3.);
}
vec3 heat(float p) { // same stops as the legend; lightness rises monotonically
  p = clamp(p, 0., 1.);
  if (p < .5) return ramp5(p / .5, vec3(.051,.239,.271), vec3(.090,.255,.275), vec3(.165,.271,.282), vec3(.290,.255,.247), vec3(.478,.231,.192));
  return ramp5((p - .5) / .5, vec3(.478,.231,.192), vec3(.710,.267,.196), vec3(.890,.369,.243), vec3(1.,.580,.420), vec3(1.,.886,.824));
}
vec3 diverge(float a) {
  float t = clamp(a / 2.4, -1., 1.);
  vec3 n = vec3(.239,.267,.278);
  return t < 0. ? mix(n, vec3(.169,.420,.820), -t) : mix(n, vec3(.878,.282,.282), t);
}
vec3 dataColor(vec2 f) { return lin(mix(heat(f.r), diverge(f.g), uMode)); }`;

/** Night sky with a warm band low in the west; also what the water and the glassy sea reflect. */
const sky = /* glsl */ `
uniform float uWarm;
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
vec3 skyColor(vec3 d) {
  float h = max(d.y, 0.);
  vec3 c = mix(vec3(.010,.052,.062), vec3(.0022,.0125,.0165), smoothstep(0., .42, h));
  float dawn = pow(max(0., dot(normalize(d.xz + 1e-5), normalize(vec2(.80, -.60)))), 4.);
  c += (vec3(1.10,.250,.095) * exp(-h * 26.) * .85 + vec3(.42,.085,.110) * exp(-h * 9.) * .30) * (.02 + dawn) * uWarm;
  c += vec3(.020,.088,.100) * exp(-h * 8.) * .75;
  return c;
}`;

export const surfaceVert = /* glsl */ `
${data}
varying vec3 vP; varying vec4 vClip;
void main() {
  vec3 p = position;
  p.y = heightAt(toUV(p.xz));
  vP = p;
  gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(p, 1.);
}`;

export const surfaceFrag = /* glsl */ `
${data}
${ramps}
${sky}
uniform vec3 uEye; uniform sampler2D uNoise; uniform vec2 uHover; uniform float uHoverOn; uniform vec3 uPick; uniform float uDetail;
varying vec3 vP;
float line(float v, float w) { float d = abs(fract(v - .5) - .5) / fwidth(v); return 1. - smoothstep(0., w, d); }
void main() {
  vec2 uv = toUV(vP.xz);
  vec2 f = field(uv), r = relief(uv);
  float s = shore(r.g), ocean = smoothstep(-.35, .35, s);
  vec3 V = normalize(uEye - vP);
  float dist = length(uEye - vP);

  // the sea: slope of the real anomaly field, plus fine moving ripples that only touch the light, never the height
  float e = .28 / ${F(SPAN)};
  float gx = seaY(field(uv + vec2(e, 0.)).g) - seaY(field(uv - vec2(e, 0.)).g);
  float gz = seaY(field(uv + vec2(0., e)).g) - seaY(field(uv - vec2(0., e)).g);
  vec2 rip = texture(uNoise, vP.xz * .23 + uTime * vec2(.010, .006)).rg + texture(uNoise, vP.zx * .61 - uTime * vec2(.016, .011)).rg
    + .55 * uDetail * smoothstep(34., 6., dist) * (texture(uNoise, vP.xz * 1.6 + uTime * vec2(-.03, .021)).rg - .5) - 1.;
  vec3 nSea = normalize(vec3(-gx * 4.2 * uRise + rip.x * .10, 1., -gz * 4.2 * uRise + rip.y * .10));

  // the land: hillshade from real elevation
  float q = 1.4 / 639.;
  float lx = landY(relief(uv + vec2(q, 0.)).r) - landY(relief(uv - vec2(q, 0.)).r);
  float lz = landY(relief(uv + vec2(0., q)).r) - landY(relief(uv - vec2(0., q)).r);
  vec2 grit = (texture(uNoise, vP.xz * .85).rg - .5) * .5 + (texture(uNoise, vP.zx * 2.7).rg - .5) * .45 * smoothstep(40., 5., dist);
  vec3 nLand = normalize(vec3(-lx * 12. * uRise + grit.x, 1., -lz * 12. * uRise + grit.y));

  vec3 K = normalize(vec3(.42, .50, -.62));                 // moon, behind the block: rims and glitter
  vec3 S = normalize(vec3(-.72, .42, .30));                 // soft key from the south-west
  // sea
  vec2 ig = ignite(vP.xz);
  vec3 base = mix(vec3(.0030,.024,.028), dataColor(f), ig.x);
  float dif = .46 + .86 * pow(max(dot(nSea, S), 0.), 1.35) * 1.45;
  vec3 sea = base * dif;
  float hot = smoothstep(.45, .95, f.r) * (1. - uMode) * ig.x;
  sea += base * hot * (.05 + .10 * smoothstep(.3, 1.2, rip.x + rip.y + .8));
  vec3 R = reflect(-V, nSea);
  float fres = .02 + .98 * pow(1. - clamp(dot(nSea, V), 0., 1.), 5.);
  sea = mix(sea, skyColor(vec3(R.x, abs(R.y), R.z)) * 1.6 + base * .12, fres * .55);
  float rk = clamp(dot(R, K), 0., 1.);
  float dust = smoothstep(.56, .80, texture(uNoise, vP.xz * 5.7 + uTime * vec2(.05, -.04)).b * .5 + texture(uNoise, vP.zx * 9.1 - uTime * .06).b * .5);
  sea += mix(vec3(.95, .93, .88), vec3(1., .66, .46), uWarm) * (pow(rk, 90.) * dust * .95 + pow(rk, 26.) * .030);
  float grat = max(line((vP.x + 64.) / 5., 1.), line((14. - vP.z) / 5., 1.));
  sea = mix(sea, vec3(.55,.75,.72), grat * .055);
  sea += vec3(1.6,.42,.16) * ig.y * (.30 + .55 * texture(uNoise, vP.xz * .083 + uTime * .02).b + .45 * texture(uNoise, vP.zx * mat2(.8, .6, -.6, .8) * .19 - uTime * .03).b);
  // surf: thin foam lines that wash toward the coast
  float w = s + .9 * texture(uNoise, vP.xz * .9).b;
  float surf = exp(-max(s, 0.) * .55) * smoothstep(.62, 1., sin(w * 2.1 + uTime * 1.15) * .5 + .5);
  sea += vec3(.50,.66,.63) * surf * .30;

  // land
  float lit = max(dot(nLand, S), 0.), rim = pow(max(dot(nLand, K), 0.), 2.);
  vec3 rock = mix(vec3(.0060,.0195,.0205), vec3(.040,.066,.062), smoothstep(.05, .62, r.r));
  vec3 land = rock * (.16 + 2.05 * lit * lit + .35 * lit) + vec3(.035,.085,.090) * rim * .85;
  land += vec3(.95,.30,.14) * pow(max(dot(nLand, normalize(vec3(.80, .28, -.60))), 0.), 2.5) * uWarm * uWarm * .34;
  float c = line(r.r * r.r * 13.3, .9) * smoothstep(.16, .3, r.r);   // 300 m contours
  land += vec3(.07,.13,.13) * c * .16;
  vec3 col = mix(land, sea, ocean);
  float coast = 1. - smoothstep(.0, 1.25, abs(s) / max(fwidth(s), .35));
  col += vec3(.62,.86,.82) * coast * .42;

  // rings spreading from the chosen harbour, and the cell under the pointer
  float d = length(vP.xz - uPick.xy);
  float wave = fract(uTime * .33);
  col += vec3(1.,.55,.38) * uPick.z * ocean * (exp(-pow((d - wave * 2.6) * 9., 2.)) * (1. - wave) * .75 + exp(-pow((d - fract(wave + .5) * 2.6) * 9., 2.)) * (1. - fract(wave + .5)) * .75);
  vec2 cell = abs(vP.xz - uHover) ;
  float sq = max(cell.x, cell.y);
  col = mix(col, vec3(1.), uHoverOn * (1. - smoothstep(.0, .022, abs(sq - .15))) * .9);
  float hv = exp(-pow(length(vP.xz - uHover) * 1.5, 2.)) * uHoverOn;
  col *= 1. + hv * .35;
  float air = (1. - exp(-dist * .028)) * smoothstep(13., 3.5, uEye.y);
  col = mix(col, skyColor(normalize(vec3(-V.x, .035, -V.z))) * .9, air * mix(.78, .38, ocean));
  gl_FragColor = vec4(col, 1.);
}`;

/** Cut sides of the block: warm layer on top, light falling through the water, and the real seabed below. */
export const wallVert = /* glsl */ `
${data}
attribute vec4 aEdge;            // edge row, position along it (0..1), top flag, unused
varying vec3 vP; varying vec3 vE; varying float vTop;
void main() {
  vec3 p = position;
  vTop = heightAt(toUV(clamp(p.xz, -${F(SPAN / 2)}, ${F(SPAN / 2)})));
  p.y = mix(${F(BASE_Y)}, vTop, aEdge.z);
  vP = p; vE = aEdge.xyz;
  gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(p, 1.);
}`;

export const wallFrag = /* glsl */ `
${data}
${ramps}
uniform sampler2D uNoise; uniform vec3 uEye;
varying vec3 vP; varying vec3 vE; varying float vTop;
void main() {
  vec2 uv = toUV(vP.xz);
  vec2 f = field(uv);
  float land = smoothstep(.5, -.5, shore(relief(uv).g));
  float dk = texture(uRelief, vec2((vE.y * 639. + .5) / 640., (640.5 + vE.x) / 644.)).r;
  float metres = dk * dk * 5500.;
  float bed = mix(.05 - metres / 5500. * ${F(-BASE_Y - 0.45)}, vTop - .06, land);
  bed = mix(vTop - .3, bed, uRise);
  float along = vE.y * ${F(SPAN)};
  float down = max(vTop - vP.y, 0.);
  // light shafts, slowly drifting
  float sh = texture(uNoise, vec2(along * .16 + down * .05 + uTime * .008, .13 + uTime * .004)).b * texture(uNoise, vec2(along * .37 - uTime * .011, .61)).b;
  vec2 ig = ignite(vP.xz);
  vec3 hot = dataColor(f) * ig.x + vec3(1.2,.3,.1) * ig.y;
  vec3 water = mix(vec3(.010,.105,.118), vec3(.0012,.0115,.0155), smoothstep(0., 3.6, down));
  water += vec3(.030,.150,.150) * sh * exp(-down * .85) * 2.1;
  water += hot * (exp(-down * 5.2) * .95 + exp(-down * 1.45) * .22);
  float speck = texture(uNoise, vec2(along * 1.3, vP.y * 1.3 + uTime * .03)).b;
  water += vec3(.10,.28,.27) * smoothstep(.80, .95, speck) * exp(-down * .9) * .18;
  // seabed: layered sediment under a lit crest
  float under = bed - vP.y;
  float strata = texture(uNoise, vec2(along * .05, under * .55 + .2)).b;
  vec3 rock = mix(vec3(.0125,.0165,.0165), vec3(.0045,.0065,.0072), smoothstep(0., 1.8, under)) * (.65 + .9 * strata);
  rock += vec3(.055,.120,.115) * exp(-max(under, 0.) * 16.);
  float aa = fwidth(vP.y) + 1e-4;
  vec3 col = mix(water, rock, smoothstep(-aa, aa, under));
  col += vec3(.85,.95,.92) * exp(-pow(down / .022, 2.)) * .35 * (1. - land);                    // bright waterline
  float corner = min(vE.y, 1. - vE.y) * ${F(SPAN)};
  col += vec3(.14,.34,.34) * exp(-corner * 14.) * .55;                                            // glassy corners
  col *= mix(.72, 1., step(vE.x, 2.5) * step(1.5, vE.x));
  gl_FragColor = vec4(clamp(col, 0., 6.), 1.);
}`;

/** Open water around the block, with a true mirror image of it broken up by ripples. */
export const waterVert = /* glsl */ `
varying vec3 vP; varying vec4 vClip;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.);
  vP = w.xyz; vClip = projectionMatrix * viewMatrix * w; gl_Position = vClip;
}`;
export const waterFrag = /* glsl */ `
uniform sampler2D uMirror, uNoise; uniform vec3 uEye, uGlow; uniform float uTime, uMirrorOn;
${sky}
varying vec3 vP; varying vec4 vClip;
void main() {
  vec3 V = normalize(uEye - vP);
  float dist = length(uEye - vP), near = smoothstep(120., 8., dist);
  vec2 n = (texture2D(uNoise, vP.xz * .055 + uTime * vec2(.006, .004)).rg - .5) * 1.2
         + (texture2D(uNoise, vP.zx * .16 - uTime * vec2(.013, .009)).rg - .5) * .8
         + (texture2D(uNoise, vP.xz * .47 + uTime * vec2(-.02, .026)).rg - .5) * near * .55;
  n *= mix(.22, 1., smoothstep(105., 12., dist));
  vec3 N = normalize(vec3(n.x * .30, 1., n.y * .30));
  vec3 R = reflect(-V, N); R.y = abs(R.y);
  float fres = .035 + .965 * pow(1. - clamp(dot(N, V), 0., 1.), 4.2);
  vec2 suv = vClip.xy / vClip.w * .5 + .5;
  vec3 refl = skyColor(R);
  if (uMirrorOn > .5) {
    vec2 o = vec2(n.x * .020, n.y * .034);        // a soft mirror, stretched downward the way calm water smears light
    refl = .40 * texture2D(uMirror, clamp(suv + o, .002, .998)).rgb + .32 * texture2D(uMirror, clamp(suv + o * 1.5 + vec2(0., .012), .002, .998)).rgb
         + .28 * texture2D(uMirror, clamp(suv + o * 2. + vec2(0., .030), .002, .998)).rgb;
  }
  vec3 deep = vec3(.0016,.0125,.0160);
  // warmth the block throws on the water around it
  vec2 q = max(abs(vP.xz) - ${F(SPAN / 2)}, 0.);
  float edge = length(q);
  vec3 col = deep + uGlow * exp(-edge * .42) * (.055 + .10 * max(0., n.x + n.y + .35));
  col = mix(col, refl, clamp(fres * 1.25 + .16, 0., 1.));
  vec3 K = normalize(vec3(.42, .50, -.62));
  col += vec3(.30,.46,.47) * pow(clamp(dot(R, K), 0., 1.), 420.) * .40 * near;
  col = clamp(col, 0., 8.);
  vec3 far = skyColor(normalize(vec3(-V.x, .004, -V.z)));
  col = mix(col, far, smoothstep(45., 210., dist));
  gl_FragColor = vec4(col, 1.);
}`;

export const skyVert = /* glsl */ `
uniform mat4 uInvPV; uniform vec3 uEye; varying vec3 vD;
void main() { vec4 w = uInvPV * vec4(position.xy, 1., 1.); vD = w.xyz / w.w - uEye; gl_Position = vec4(position.xy, .99999, 1.); }`;
export const skyFrag = /* glsl */ `
uniform float uFlip, uTime; varying vec3 vD;
${sky}
void main() {
  vec3 d = normalize(vD); d.y *= uFlip;
  vec3 c = skyColor(d);
  vec2 a = vec2(atan(d.x, d.z) * 90., d.y * 150.), id = floor(a);
  float h = hash(id);
  float star = step(.965, h) * smoothstep(.10, .0, length(fract(a) - .5 - (vec2(hash(id + 3.), hash(id + 7.)) - .5) * .6)) * smoothstep(.03, .25, d.y);
  c += vec3(.5,.62,.62) * star * (.45 + .55 * sin(uTime * (1. + h) + h * 40.)) * .55;
  gl_FragColor = vec4(c, 1.);
}`;

/** Sparks: each belongs to one real 25 km cell and shows only while that cell's chance beats its own random draw,
 *  so where the sea is 80 percent likely to be in a heatwave, 80 percent of its sparks are alight. */
export const sparkVert = /* glsl */ `
${data}
attribute vec4 aSeed; uniform float uPx; varying float vA; varying float vH;
void main() {
  vec2 xz = position.xz, uv = toUV(xz);
  vec2 f = field(uv);
  float life = fract(aSeed.x + uTime * (.055 + .06 * aSeed.y));
  float up = life * (1.3 + 2.4 * aSeed.z);
  vec3 p = vec3(xz.x + sin(uTime * .5 + aSeed.w * 40.) * .16 * life, seaY(f.g) + .04 + up, xz.y + cos(uTime * .42 + aSeed.y * 40.) * .16 * life);
  vA = smoothstep(0., .08, life) * pow(1. - life, 1.6) * smoothstep(aSeed.w - .05, aSeed.w + .05, f.r) * uRise * (1. - uMode);
  vH = f.r;
  vec4 mv = viewMatrix * modelMatrix * vec4(p, 1.);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = clamp(uPx * (.030 + .045 * aSeed.z) / -mv.z, 1., 9.);
}`;
export const sparkFrag = /* glsl */ `
varying float vA; varying float vH;
void main() {
  float d = length(gl_PointCoord - .5) * 2.;
  float a = exp(-d * d * 3.5) * vA;
  gl_FragColor = vec4(mix(vec3(1.,.30,.10), vec3(1.,.72,.48), vH) * a * 1.25, 1.);
}`;

/** Harbour lights: a thin standing beam and a lamp for each harbour. */
export const beamVert = /* glsl */ `
${data}
attribute vec4 aPin;             // x, z, selected, hover
uniform vec3 uEye; varying vec2 vQ; varying float vS;
void main() {
  vec2 xz = aPin.xy;
  float on = aPin.z, tall = mix(1.05, 2.5, on) + aPin.w * .35, wide = mix(.050, .080, on);
  float y0 = heightAt(toUV(xz));
  vec3 side = normalize(cross(vec3(0., 1., 0.), uEye - vec3(xz.x, y0, xz.y)));
  vec3 p = vec3(xz.x, y0, xz.y) + side * position.x * wide * 3.4 + vec3(0., position.y * tall * smoothstep(.55, 1., uRise), 0.);
  vQ = vec2(position.x, position.y); vS = max(on, aPin.w * .6);
  gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(p, 1.);
}`;
export const beamFrag = /* glsl */ `
varying vec2 vQ; varying float vS; uniform float uTime;
void main() {
  float core = exp(-vQ.x * vQ.x * 60.), halo = exp(-vQ.x * vQ.x * 7.);
  float up = pow(1. - vQ.y, 1.25);
  vec3 c = mix(vec3(.55,.86,.82), vec3(1.,.36,.18), smoothstep(.3, 1., vS));
  float foot = exp(-vQ.y * 13.) * .8;
  gl_FragColor = vec4(c * (core * 1.35 + halo * .30) * (up + foot) * mix(.62, 1.5, vS), 1.);
}`;

export const quadVert = /* glsl */ `varying vec2 vUv; void main() { vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }`;

/** 9-tap separable blur; run small, it serves both the frosted glass and the glow. */
export const blurFrag = /* glsl */ `
uniform sampler2D uSrc; uniform vec2 uStep; varying vec2 vUv;
void main() {
  vec4 c = texture2D(uSrc, vUv) * .2270270;
  c += (texture2D(uSrc, vUv + uStep * 1.3846154) + texture2D(uSrc, vUv - uStep * 1.3846154)) * .3162162;
  c += (texture2D(uSrc, vUv + uStep * 3.2307692) + texture2D(uSrc, vUv - uStep * 3.2307692)) * .0702703;
  gl_FragColor = clamp(c, 0., 12.);
}`;

/**
 * Final pass: the rendered sea seen through liquid glass.
 *
 * The lens follows the idea in the author's portfolio (herw.in, from the refract-rain-glass skill): bend the view with a real
 * refraction at a rounded lip, split it slightly by colour, and add a key and a return highlight. Rewritten here for many panels
 * with their own radius, frosted centres with grain, clear lenses nested in frosted panels, beads of water, and glass numerals.
 */
export const MAX_GLASS = 10;
export const compositeFrag = /* glsl */ `
#define N ${MAX_GLASS}
uniform sampler2D uScene, uSoft, uType; uniform vec2 uView;  // uView in CSS pixels
uniform vec4 uRect[N];     // centre x, centre y (from the bottom), half width, half height
uniform vec4 uSkin[N];     // corner radius, frost 0..1, presence 0..1, tint: 0 smoke, 1 coral, 2 clear lens
uniform vec4 uTouch;       // pointer in CSS pixels, strength, press
uniform vec4 uTypeRect; uniform float uTypeOn, uTime, uWet, uScrim, uScrimY, uGrain, uBeads;
varying vec2 vUv;
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
vec2 h22(vec2 p) { float n = h21(p); return vec2(n, h21(p + n + 17.)); }
vec3 neutral(vec3 c) {       // Khronos neutral: keeps the data colours true to the legend
  float x = min(c.r, min(c.g, c.b)), o = x < .08 ? x - 6.25 * x * x : .04; c -= o;
  float p = max(c.r, max(c.g, c.b)); if (p < .76) return c;
  float d = .24, np = 1. - d * d / (p + d - .76); c *= np / p;
  float g = 1. - 1. / (.15 * (p - np) + 1.); return mix(c, vec3(np), g);
}
vec3 shade(vec3 c) { return pow(neutral(max(c, 0.)), vec3(1. / 2.2)); }
float box(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
vec2 boxN(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; vec2 n = (q.x > 0. && q.y > 0.) ? normalize(q) : (q.x > q.y ? vec2(1., 0.) : vec2(0., 1.)); return n * sign(p); }
// darker where the words sit, so they read over a burning sea
float scrim(vec2 uv) { return mix(1., mix(1., .16, smoothstep(.56, .02, uv.x)), uScrim) * mix(1., mix(1., .14, smoothstep(.42, .80, uv.y)), uScrimY); }
vec3 sharp(vec2 uv) { uv = clamp(uv, .001, .999); return texture2D(uScene, uv).rgb * scrim(uv); }
vec3 soft(vec2 uv) { uv = clamp(uv, .001, .999); return texture2D(uSoft, uv).rgb * scrim(uv); }

// beads of water: xy bends the view, z is the bead's body
vec3 beads(vec2 px, float size, float t, float amount) {
  vec2 g = px / size, id = floor(g), f = fract(g) - .5;
  vec2 r = h22(id);
  float keep = step(r.y, amount);
  float life = fract(r.x * 7. + t * (.03 + .05 * r.y)), rad = (.12 + .26 * r.x) * smoothstep(0., .2, life) * smoothstep(1., .86, life);
  vec2 c = (h22(id + 9.) - .5) * (1. - 2. * rad) * .8, d = (f - c) * vec2(1., .88);
  float body = smoothstep(rad, rad * .72, length(d)) * keep;
  return vec3(d / max(rad, .02) * body, body);
}
// drops that let go and run down, leaving a trail
vec3 runs(vec2 px, float w, float t, float amount) {
  vec2 g = px / vec2(w, w * 5.2); float col = floor(g.x), n = h21(vec2(col, 3.));
  g.y += t * (.22 + .5 * n) + n * 13.;
  vec2 id = floor(g), f = fract(g); vec2 r = h22(id + .7);
  if (r.y > amount) return vec3(0.);
  float x = .5 + (r.x - .5) * .55 + sin(f.y * 9. + r.x * 30.) * .035, y = .16;
  vec2 d = vec2((f.x - x), (f.y - y) * 5.2);
  float rad = .15 + .09 * r.x, body = smoothstep(rad, rad * .6, length(d * vec2(1., .72)));
  float tail = smoothstep(rad * .62, .0, abs(d.x)) * smoothstep(y, y + .03, f.y) * smoothstep(.95, y, f.y);
  return vec3(d / rad * body + vec2(d.x * tail * 2.4, 0.), max(body, tail * .45));
}
void main() {
  vec2 px = vUv * uView, uv = vUv;
  float shadow = 0., frost = 0., cover = 0., coral = 0., smoke = 0., rimLit = 0., rimDark = 0., back = 0., clear = 0.;
  vec2 bend = vec2(0.), mirror = vec2(0.); float grad = 0.;
  for (int i = 0; i < N; i++) {
    vec4 R = uRect[i], K = uSkin[i];
    if (K.z < .004 || R.z < 2.) continue;
    vec2 p = px - R.xy;
    if (abs(p.x) > R.z + 60. || abs(p.y) > R.w + 70.) continue;
    float rad = min(K.x, min(R.z, R.w)), sd = box(p, R.zw, rad);
    bool lens = K.w > 1.5;
    if (!lens) shadow = max(shadow, K.z * .55 * exp(-max(box(p + vec2(0., 14.), R.zw, rad), 0.) / 20.) * step(0., sd));
    float inset = -sd; if (inset <= -1.) continue;
    float aa = clamp(inset + .5, 0., 1.) * K.z;
    vec2 n = boxN(p, R.zw, rad);
    float lip = clamp(rad * .55, 7., 20.), t = clamp(1. - inset / lip, 0., 1.);
    float slope = t * t * (2.25 - 1.27 * t);
    vec3 N3 = vec3(n * slope, sqrt(max(0., 1. - slope * slope)));
    // a finger or cursor dents the glass under it
    vec2 td = px - uTouch.xy; float dent = uTouch.z * exp(-dot(td, td) / 2600.);
    N3 = normalize(vec3(N3.xy - td / 90. * dent * (.55 + uTouch.w), N3.z));
    vec3 ray = refract(vec3(0., 0., -1.), N3, 1. / 1.48);
    vec2 off = lip * (lens ? 1.5 : 2.5) * ray.xy / max(.15, -ray.z);
    if (lens) off += -p * .30 * (1. - t);                      // the thumb magnifies what lies under it
    bend = mix(bend, (lens ? bend : vec2(0.)) + off, aa);
    float fres = .04 + .96 * pow(clamp(1. - N3.z, 0., 1.), 5.);
    float band = exp(-pow(abs(inset - 1.2) / .95, 2.)), inner = exp(-pow(abs(inset - 3.6) / 1.7, 2.));
    vec2 L = normalize(vec2(-.52, .85));
    float inc = dot(n, L), key = pow(max(0., inc), 2.6), ret = pow(max(0., -inc), 4.);
    rimLit = mix(rimLit * (lens ? 1. : 0.), band * (.06 + .62 * key + .34 * ret + .35 * dent) + inner * (.10 * ret + .10 * dent), aa);
    rimDark = mix(rimDark * (lens ? 1. : 0.), inner * (.05 + .16 * key), aa);
    back = mix(back * (lens ? .3 : 0.), t * (.10 + fres * .42), aa);
    mirror = mix(mirror, n * (4. + lip * (1. + t)), aa);
    frost = mix(frost, lens ? 0. : K.y * smoothstep(0., lip * 1.1, inset), aa);
    smoke = mix(smoke, lens ? .0 : 1., aa); clear = mix(clear, lens ? 1. : 0., aa);
    coral = mix(coral, clamp(K.w, 0., 1.) * (lens ? 0. : 1.), aa);
    grad = mix(grad, p.y / R.w, aa);
    cover = max(cover, aa);
  }

  // water: a wet lens on arrival, beads that settle on the glass
  vec3 wet = vec3(0.);
  if (uWet > .002) { wet += runs(px, 74., uTime * 1.5, uWet) * 1.; wet += runs(px + 31., 43., uTime * 1.9, uWet * .8) * .7 * (1. - wet.z); wet += beads(px, 26., uTime * 3., uWet * .7) * .6 * (1. - wet.z); }
  if (uBeads > .002 && cover > .2 && clear < .5) { vec3 b = beads(px, 17., uTime, uBeads * .34) + beads(px + 40., 9., uTime * .8, uBeads * .30) * .8; wet += b * cover * (1. - wet.z); }

  // glass numerals: a lens shaped like the digits
  float ink = 0., dome = 0.; vec2 tg = vec2(0.);
  if (uTypeOn > .004) {
    vec2 q = (px - uTypeRect.xy) / (uTypeRect.zw * 2.) + .5;
    if (all(greaterThan(q, vec2(0.))) && all(lessThan(q, vec2(1.)))) {
      vec2 st = 1.6 / (uTypeRect.zw * 2.);
      vec4 T = texture2D(uType, q);
      ink = T.r * uTypeOn; dome = T.g;
      tg = vec2(texture2D(uType, q - vec2(st.x, 0.)).g - texture2D(uType, q + vec2(st.x, 0.)).g, texture2D(uType, q - vec2(0., st.y)).g - texture2D(uType, q + vec2(0., st.y)).g);
      shadow = max(shadow, texture2D(uType, q + vec2(-.004, .022)).b * .62 * uTypeOn * (1. - T.r));
    }
  }
  vec2 tn = tg * 11.; float tl = length(tn); tn = tl > 1. ? tn / tl : tn;

  float jit = h21(px + fract(uTime) * 61.);
  vec2 grain = (h22(px * 1.7 + 3.) - .5) * uGrain;
  vec2 o = (bend + grain * frost * 5. - wet.xy * 24. * wet.z - tn * 46. * ink) / uView;
  vec2 q = uv + o, split = o * mix(.055, .10, ink) * (1. - .7 * frost);
  vec3 a = vec3(sharp(q + split).r, sharp(q).g, sharp(q - split).b);
  float blurry = max(frost * .94, uWet * .85 * (1. - min(1., wet.z * 1.3)));
  vec3 col = mix(a, soft(q), clamp(blurry, 0., 1.));
  col = mix(col, soft(uv + mirror * 2. / uView) * 1.25, back);
  vec3 glow = soft(uv); col += max(glow - .34, 0.) * .24 * (1. - cover * .7);          // bloom
  col *= 1. - shadow;
  // materials
  float lu = dot(col, vec3(.3, .55, .15));
  col = mix(col, col * (.46 / (1. + 5.5 * lu)) + vec3(.0035,.0115,.0130), smoke * max(frost, .55 * clear) * (1. - coral));
  col = mix(col, mix(vec3(.62,.062,.022), vec3(1.,.235,.120), smoothstep(-.9, .9, grad)) * (.86 + .6 * clamp(dot(col, vec3(.4)), 0., 1.)), coral * .94);
  col = mix(col, col * 1.7 + .028, clear * .75);
  // numerals: pale, lit from the upper left, with a bright bevel
  float kl = dot(tn, normalize(vec2(-.50, .86))), rim = ink * smoothstep(.62, .30, dome);
  float upper = uTypeOn > .004 ? smoothstep(.10, .95, (px.y - uTypeRect.y) / (2. * uTypeRect.w) + .5) : 0.;
  vec3 body = col * 1.12 + mix(vec3(.050,.105,.108), vec3(.30,.40,.39), upper) * (.62 + .38 * dome);
  col = mix(col, body, ink);
  col += ink * (vec3(.95,1.,.98) * (pow(max(kl, 0.), 1.6) * .95 + rim * .30) + vec3(1.,.60,.42) * pow(max(-kl, 0.), 2.) * .34);
  col *= 1. - ink * pow(max(-kl, 0.), 1.2) * .30;

  float vig = 1. - .34 * pow(length((vUv - .5) * vec2(1.05, 1.15)), 2.2); col *= vig;
  vec3 c = shade(col);
  c *= 1. - rimDark; c += rimLit * mix(vec3(1.), vec3(1.,.86,.78), coral);
  float bl = dot(wet.xy, normalize(vec2(-.5, .8)));
  c += wet.z * (pow(max(bl, 0.), 3.) * .42 + pow(max(-bl, 0.), 2.) * .10); c *= 1. - wet.z * .10;
  c += (jit - .5) * .018;
  gl_FragColor = vec4(c, 1.);
}`;
