// Smooth 3D cartoon kit for hand-directed films (film.js). It is the method of the reels made by hand in Claude chats:
// rich characters with bending arms and legs, a lit stage with soft shadows, moves on the music's beat, each speaker's
// own mouth, springy pops, and big word cards on top. Everything here is a pure function of t, so frames can be made
// in any order. See CLAUDE.md › "Directing a film" for how to use it.
import * as THREE from '/kit/three.module.js';
import {RoomEnvironment} from '/kit/addons/RoomEnvironment.js';
import {RoundedBoxGeometry} from '/kit/addons/RoundedBoxGeometry.js';
export {THREE, RoundedBoxGeometry};

// ---------- maths and timing ----------
export const V = THREE.Vector3, v = (x, y, z) => new V(x, y, z);
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k;
export const smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x) };
/** 0 → 1 with a springy overshoot: scale things with pop((t - t0) / 0.4) to make them pop in. */
export const pop = x => x <= 0 ? .001 : x >= 1 ? 1 : Math.max(.001, 1 - Math.pow(2, -9 * x) * Math.cos(x * 9.5));
export const rng = s => { let a = 0; for (const c of String(s)) a = (a * 31 + c.charCodeAt(0)) | 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 } };

let BEATS = {bpm: 104, beats: []};
/** Set by the studio from the music's beat analysis (beats.json). */
export function useBeats(b) { if (b && b.bpm) BEATS = {bpm: b.bpm, beats: b.beats || []} }
/** The beat count at time t: 3.0 is the 4th beat, 3.5 half way to the next. Follows the music's real beats when known. */
export function beat(t) {
  const B = BEATS.beats, p = 60 / BEATS.bpm;
  if (B.length < 2) return t / p;
  if (t <= B[0]) return (t - B[0]) / p;
  if (t >= B[B.length - 1]) return B.length - 1 + (t - B[B.length - 1]) / p;
  let lo = 0, hi = B.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (B[m] <= t) lo = m; else hi = m }
  return lo + (t - B[lo]) / (B[hi] - B[lo]);
}
/** 1 right on a beat, falling to 0 before the next: use it for a bounce, a zoom kick or a flash. */
export const pulse = t => { const k = ((beat(t) % 1) + 1) % 1; return Math.pow(1 - k, 3) };

// ---------- building blocks ----------
const mats = new Map();
/** A cached cartoon material: M('#ffcf33', .4, {metalness: .3}). */
export function M(c, r = .55, o = {}) { const k = c + '|' + r + JSON.stringify(o); if (!mats.has(k)) mats.set(k, new THREE.MeshStandardMaterial({color: c, roughness: r, ...o})); return mats.get(k) }
export function add(p, g, m, x = 0, y = 0, z = 0, sx = 1, sy = sx, sz = sx) { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.scale.set(sx, sy, sz); o.castShadow = o.receiveShadow = true; p.add(o); return o }
export function G(p, x = 0, y = 0, z = 0) { const g = new THREE.Group(); g.position.set(x, y, z); if (p) p.add(g); return g }
export const SPH = new THREE.SphereGeometry(1, 40, 28);
export const cap = (r, l) => new THREE.CapsuleGeometry(r, l, 8, 20);
export const cyl = (a, b, h, open = false) => new THREE.CylinderGeometry(a, b, h, 40, 1, open);
/** A turned shape from [radius, height] points, like a pot, a tumbler or a skirt. */
export const lathe = pts => new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(...p)), 48);
/** A smooth tube through [x, y, z] points: shawls, moustaches, ropes, palm trunks. */
export const tube = (pts, r) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(p => v(...p))), 32, r, 12);
export const rbox = (w, h, d, r = .06) => new RoundedBoxGeometry(w, h, d, 3, r);
/** A flat extruded shape from [x, y] points (flags, bunting, leaves, a star). */
export function extrude(pts, depth = .04) { return new THREE.ExtrudeGeometry(new THREE.Shape(pts.map(p => new THREE.Vector2(...p))), {depth, bevelEnabled: false}) }

// ---------- renderer, light and sky ----------
/** The studio look: soft shadows, gentle tone mapping and room light reflected in every surface. */
export function makeRenderer(W, H) {
  const R = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap;
  R.toneMapping = THREE.NeutralToneMapping; R.toneMappingExposure = 1.02; return R;
}
const SKIES = {
  day: ['#2f9df0', '#c9f1ff', '#6cc04a'], morning: ['#ff9a5c', '#ffe7b8', '#8fbf45'], evening: ['#8a5cf0', '#ffc4e4', '#5dbb72'],
  night: ['#141a4a', '#4a3d8f', '#2f6a4a'], sunny: ['#1fa8e8', '#fff0b0', '#6cc04a'], indoor: ['#ffd9a8', '#fff3e0', '#c98f5a']};
/** A lit stage: environment light, sky, sun with soft shadows, rim light, ground and fog.
 *  st.setTime('day'|'morning'|'evening'|'night'|'sunny'|'indoor', k) changes the light; k blends from the last time. */
export function stage(R, {time = 'day', ground = true, env = .38} = {}) {
  const S = new THREE.Scene();
  S.environment = new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), .04).texture; S.environmentIntensity = env;
  const sky = {a: {value: new THREE.Color()}, b: {value: new THREE.Color()}};
  const dome = new THREE.Mesh(new THREE.SphereGeometry(90, 32, 24), new THREE.ShaderMaterial({side: THREE.BackSide, depthWrite: false, uniforms: sky,
    vertexShader: 'varying vec3 p;void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'uniform vec3 a,b;varying vec3 p;void main(){float k=smoothstep(-.02,.36,normalize(p).y);gl_FragColor=vec4(mix(b,a,k),1.);\n#include <colorspace_fragment>\n}'}));
  S.add(dome);
  const hemi = new THREE.HemisphereLight(0xdff1ff, 0x9fc070, 1.15); S.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff0d0, 2.6); sun.position.set(-5, 9, 8); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, {left: -7, right: 7, top: 8, bottom: -4, near: 1, far: 34});
  sun.shadow.radius = 6; sun.shadow.bias = -.0004; sun.shadow.normalBias = .03; S.add(sun);
  const rim = new THREE.DirectionalLight(0xffd9f0, 1.6); rim.position.set(5, 6, -8); S.add(rim);
  const grass = M('#6cc04a', .95);
  let floor = null; if (ground) { floor = add(S, new THREE.SphereGeometry(60, 96, 64), grass, 0, -60, 0); floor.castShadow = false }
  const LIGHT = {day: [0xdff1ff, 0x9fc070, 1.15, 0xfff0d0, 2.6, 0xffd9f0, 1.6], morning: [0xffe8d0, 0xa08a60, 1.1, 0xffc890, 2.4, 0xffb0a0, 1.8],
    evening: [0xffe0f0, 0x9a7a8a, 1.1, 0xffc0a0, 2.2, 0xb0a0ff, 2.0], night: [0xb9c4ff, 0x5a4a9a, 1.25, 0xfff0d8, 2.0, 0x9fb4ff, 2.4],
    sunny: [0xdff1ff, 0x9fc070, 1.2, 0xfff4d8, 2.8, 0xffd9f0, 1.5], indoor: [0xfff4e6, 0xc9a27a, 1.3, 0xffe8c8, 2.2, 0xffd0b0, 1.4]};
  const ca = new THREE.Color(), cb = new THREE.Color();
  function setTime(to, k = 1, from = to) {
    const A = SKIES[from] || SKIES.day, B = SKIES[to] || SKIES.day, la = LIGHT[from] || LIGHT.day, lb = LIGHT[to] || LIGHT.day;
    sky.a.value.lerpColors(ca.set(A[0]), cb.set(B[0]), k); sky.b.value.lerpColors(ca.set(A[1]), cb.set(B[1]), k); grass.color.lerpColors(ca.set(A[2]), cb.set(B[2]), k);
    const c = i => ca.set(la[i]).lerp(cb.set(lb[i]), k).getHex(), n = i => mix(la[i], lb[i], k);
    hemi.color.set(c(0)); hemi.groundColor.set(c(1)); hemi.intensity = n(2); sun.color.set(c(3)); sun.intensity = n(4); rim.color.set(c(5)); rim.intensity = n(6);
    S.fog = to === 'indoor' ? null : new THREE.Fog(sky.b.value.getHex(), 22, 80);
  }
  setTime(time);
  return {scene: S, sky, hemi, sun, rim, grass, floor, dome, setTime};
}
/** A camera for 9:16 reels. Point it with cam.position.set(...) and cam.lookAt(...) every frame. */
export const camera = (W, H, fov = 35) => new THREE.PerspectiveCamera(fov, W / H, .1, 200);

// ---------- scenery ----------
/** A painted floor pattern on a canvas texture. draw(ctx, size) paints it; the default is a Karnataka rangoli. */
export function floorArt(radius = 3.5, draw = null) {
  const c = document.createElement('canvas'); c.width = c.height = 1024; const x = c.getContext('2d'); x.translate(512, 512);
  (draw || ((x) => {
    x.fillStyle = '#b5562f'; x.beginPath(); x.arc(0, 0, 508, 0, 7); x.fill();
    const ring = (n, r, rx, ry, col) => { x.fillStyle = col; for (let i = 0; i < n; i++) { x.save(); x.rotate(i / n * Math.PI * 2); x.beginPath(); x.ellipse(0, -r, rx, ry, 0, 0, 7); x.fill(); x.restore() } };
    x.lineWidth = 12; x.strokeStyle = '#fff'; x.beginPath(); x.arc(0, 0, 485, 0, 7); x.stroke();
    ring(24, 430, 34, 44, '#ffd21f'); ring(24, 430, 16, 24, '#e5232e'); ring(16, 320, 52, 72, '#fff'); ring(16, 320, 34, 52, '#ff4f8b');
    ring(12, 205, 44, 66, '#ffd21f'); ring(12, 205, 24, 42, '#e5232e'); ring(8, 95, 34, 60, '#fff'); ring(8, 95, 18, 40, '#19a7a0');
    x.fillStyle = '#ffd21f'; x.beginPath(); x.arc(0, 0, 36, 0, 7); x.fill();
  }))(x, 1024);
  const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 8;
  const m = new THREE.Mesh(new THREE.CircleGeometry(radius, 72), new THREE.MeshStandardMaterial({map: tx, roughness: .9}));
  m.rotation.x = -Math.PI / 2; m.position.y = .03; m.receiveShadow = true; return m;
}
/** A board, sign or banner with text (Kannada works) painted on a canvas texture. */
export function sign(text, {w = 2.4, h = 1, bg = '#fff6e0', fg = '#4a0d1c', border = '#e5232e', size = 0} = {}) {
  const c = document.createElement('canvas'), k = 512 / Math.max(w, h); c.width = Math.round(w * k); c.height = Math.round(h * k);
  const x = c.getContext('2d'); x.fillStyle = border; x.beginPath(); x.roundRect(0, 0, c.width, c.height, 28); x.fill();
  x.fillStyle = bg; x.beginPath(); x.roundRect(14, 14, c.width - 28, c.height - 28, 20); x.fill();
  const lines = String(text).split('\n'); let s = size || Math.min(c.height * .7 / lines.length, 160); x.font = `800 ${s}px Baloo`;
  const wide = Math.max(...lines.map(l => x.measureText(l).width)); if (wide > c.width * .86) { s *= c.width * .86 / wide; x.font = `800 ${s}px Baloo` }
  x.fillStyle = fg; x.textAlign = 'center'; x.textBaseline = 'middle'; lines.forEach((l, i) => x.fillText(l, c.width / 2, c.height / 2 + (i - (lines.length - 1) / 2) * s * 1.1));
  const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 8;
  const g = G(null); const face = add(g, rbox(w, h, .08, .04), [M(border), M(border), M(border), M(border), new THREE.MeshStandardMaterial({map: tx, roughness: .7}), M(border)]); face.castShadow = true;
  return g;
}
export function hills(p, colors = ['#7cc65a', '#8fd06a', '#a6dc84']) {
  const g = G(p); [[-9, -2.5, -20, 8, 6, 5, 0], [8, -3, -22, 10, 7.4, 5, 1], [0, -3, -28, 14, 8, 5, 2], [-16, -3, -27, 10, 8, 5, 1]]
    .forEach(h => { const m = add(g, SPH, M(colors[h[6]], 1), h[0], h[1], h[2], h[3], h[4], h[5]); m.castShadow = false }); return g;
}
/** A leaning coconut palm; call palm.step(t) to sway it. */
export function palm(p, x, z, s = 1, lean = .6) {
  const g = G(p, x, -.3, z); g.scale.setScalar(s);
  add(g, tube([[0, 0, 0], [lean * .15, 1.5, 0], [lean * .55, 3.1, 0], [lean * 1.1, 4.5, 0]], .16), M('#9a6a3f', .9));
  const top = G(g, lean * 1.1, 4.5, 0);
  for (let i = 0; i < 9; i++) { const f = G(top); f.rotation.y = i / 9 * 6.28; add(f, SPH, M(i % 2 ? '#2f9e44' : '#43b84f', .7), .95, .12, 0, 1.05, .06, .27).rotation.z = -.42 }
  for (let i = 0; i < 4; i++) add(top, SPH, M('#7a4a22', .7), Math.cos(i * 1.6) * .22, -.2, Math.sin(i * 1.6) * .22, .17);
  g.step = t => { top.rotation.z = .06 * Math.sin(t * 1.8 + x) }; return g;
}
/** A village house with a tiled roof, door and two windows. */
export function house(p, x, z, s = 1, wall = '#ffe9b8', ry = 0) {
  const g = G(p, x, -.4, z); g.scale.setScalar(s); g.rotation.y = ry;
  add(g, rbox(2.4, 1.5, 1.8), M(wall, .9), 0, .75, 0);
  const r = add(g, new THREE.ExtrudeGeometry(new THREE.Shape([[-1.2, 0], [1.2, 0], [0, 1]].map(q => new THREE.Vector2(...q))), {depth: 2.8, bevelEnabled: true, bevelSize: .06, bevelThickness: .05}), M('#c8492c', .8), -1.4, 1.5, 0); r.rotation.y = Math.PI / 2;
  add(g, rbox(.5, .95, .1, .04), M('#7a4526'), 0, .48, .92); [-.75, .75].forEach(a => add(g, rbox(.42, .42, .1, .04), M('#58b7e8', .3), a, .85, .92)); return g;
}
/** Puffy clouds that drift slowly; clouds.step(t). */
export function clouds(p, n = 6, y = 8, z = -30) {
  const r = rng('clouds' + n), g = G(p), list = [];
  for (let i = 0; i < n; i++) { const c = G(g, -9 + i * 3.8, y + r() * 4, z); [[0, 0, 1.3], [1.2, -.2, 1], [-1.2, -.25, .9], [.4, .6, .9]].forEach(q => { add(c, SPH, M('#ffffff', 1, {emissive: '#ffffff', emissiveIntensity: .35}), q[0], q[1], 0, q[2], q[2] * .75, q[2] * .7).castShadow = false }); list.push(c) }
  g.step = t => list.forEach((c, i) => c.position.x = -9 + i * 3.8 + t * .05); return g;
}
/** Festive triangle flags on a string between two points; bunting.step(t) flutters them. */
export function bunting(p, {x0 = -3.6, x1 = 3.6, y = 3.7, z = -4.6, sag = .75, n = 15, colors = ['#e5232e', '#ffd21f']} = {}) {
  const g = G(p), flags = [];
  for (let i = 0; i < n; i++) { const k = i / (n - 1), f = add(g, extrude([[-.2, 0], [.2, 0], [0, -.42]], .02), M(colors[i % colors.length], .7, {side: 2}), mix(x0, x1, k), y - Math.sin(k * Math.PI) * sag, z); f.castShadow = false; flags.push(f) }
  add(g, tube([0, .25, .5, .75, 1].map(k => [mix(x0 - .2, x1 + .2, k), y - Math.sin(k * Math.PI) * sag, z]), .018), M('#fff'));
  g.step = t => flags.forEach((f, i) => f.rotation.x = .25 * Math.sin(t * 3 + i * .7)); return g;
}
/** Little flowers scattered round the stage. */
export function flowers(p, n = 46, seed = 7) {
  const r = rng('flowers' + seed), g = G(p);
  for (let i = 0; i < n; i++) { const a = r() * 6.28, d = 3.9 + r() * 3.5, x = Math.cos(a) * d, z = Math.sin(a) * d * .8 - 1; if (z > 3.5) continue; const y = -(x * x + z * z) / 120;
    add(g, cyl(.02, .02, .24), M('#3c9a3a'), x, y + .12, z); add(g, SPH, M(['#ffd21f', '#ff4f8b', '#fff', '#ff7a2f'][i % 4]), x, y + .27, z, .11, .08, .11) }
  return g;
}
/** Falling confetti, petals or snow between t0 and t1. kind: confetti | petals | snow. */
export function shower(p, {kind = 'confetti', n = 70, t0 = 0, t1 = 1e9, w = 5.5, colors} = {}) {
  const r = rng('shower' + kind + n), g = G(p), cols = colors || {confetti: ['#e5232e', '#ffd21f', '#fff', '#19a7a0', '#ff4f8b'], petals: ['#ff8fb8', '#ffd23f', '#ff9f43'], snow: ['#ffffff']}[kind];
  const geo = kind === 'snow' ? SPH : kind === 'petals' ? new THREE.SphereGeometry(1, 12, 8) : new THREE.BoxGeometry(1, 1, 1);
  const bits = Array.from({length: n}, (_, i) => { const m = add(g, geo, M(cols[i % cols.length], .6), 0, 0, 0); m.castShadow = false; m.userData = {x: (r() - .5) * w, z: -2 + r() * 5, s: .8 + r() * .7, o: r() * 9}; return m });
  g.step = t => bits.forEach(m => { const q = m.userData, on = t >= t0 && t < t1, y = 6.6 - ((t - t0) * 2.1 * q.s - (q.o % 1) * 1.6) % 7.2; m.visible = on && y > .05;
    if (!m.visible) return; m.position.set(q.x + Math.sin(t * 2 + q.o) * .3, y, q.z); m.rotation.set(t * 5 * q.s + q.o, t * 3 + q.o, t * 4);
    if (kind === 'snow') m.scale.setScalar(.05 * q.s); else if (kind === 'petals') m.scale.set(.09, .02, .06); else m.scale.set(.11, .07, .012) });
  return g;
}
/** A round stage block to stand a prop on. */
export function pedestal(p, c1 = '#ffd21f', c2 = '#e5232e') { const g = G(p); add(g, cyl(.82, .9, .3), M(c1, .5), 0, .15, 0); add(g, cyl(.72, .78, .18), M(c2, .5), 0, .38, 0); add(g, new THREE.TorusGeometry(.78, .035, 10, 60), M('#fff', .4), 0, .3, 0).rotation.x = Math.PI / 2; return g }
/** Two cartoon eyes, blush and a smile: put a face on any prop (a tumbler, a dosa, a cloud). */
export function face(p, x, y, z, s = 1, smile = true) {
  const f = G(p, x, y, z); f.scale.setScalar(s);
  [-1, 1].forEach(a => { add(f, SPH, M('#1c1210', .15), a * .24, .06, 0, .085, .11, .05); add(f, SPH, M('#fff', .1), a * .24 + .03, .1, .045, .028); add(f, SPH, M('#ff8f9f', .8), a * .42, -.1, -.02, .09, .055, .03) });
  if (smile) add(f, tube([[-.13, -.08, 0], [-.06, -.15, .02], [.06, -.15, .02], [.13, -.08, 0]], .026), M('#6e1420')); return f;
}

// ---------- characters ----------
const DOWN = v(0, -1, 0);
function limb(p, r1, r2, l1, l2, m1, m2) { return {l1, l2, a: add(p, cap(r1, l1), m1), b: add(p, cap(r2, l2), m2)} }
/** Two-bone reach: puts an arm or leg from s towards target, bending away from pole. */
export function reach(L, s, target, pole) {
  const d = target.clone().sub(s); const D = clamp(d.length(), .12, (L.l1 + L.l2) * .995); d.normalize(); const e = s.clone().addScaledVector(d, D);
  const an = Math.acos(clamp((L.l1 * L.l1 + D * D - L.l2 * L.l2) / (2 * L.l1 * D), -1, 1)); let ax = new V().crossVectors(d, pole); if (ax.lengthSq() < 1e-5) ax.set(1, 0, 0); ax.normalize();
  const u = d.clone().applyAxisAngle(ax, an), el = s.clone().addScaledVector(u, L.l1), w = e.clone().sub(el).normalize();
  L.a.position.copy(s).addScaledVector(u, L.l1 / 2); L.a.quaternion.setFromUnitVectors(DOWN, u);
  L.b.position.copy(el).addScaledVector(w, L.l2 / 2); L.b.quaternion.setFromUnitVectors(DOWN, w); return {e, w};
}
const GOLD = () => M('#ffc928', .3, {metalness: .5});
/** A smooth 3D cartoon person from a cast entry (job.channel.cast.<id>):
 *  skin, age:'child', outfit shirt|kurta|tshirt|saree|panche, top, bottom, blouse, accent, hat peta|cap, hat_color,
 *  hair short|bun|long|plaits|bald, hair_color, mustache, beard, glasses, bindi, scale.
 *  Returns c with c.g (move and turn it), c.T torso, c.H head, and parts for pose()/act(). Add c.g to the scene. */
export function character(spec = {}) {
  const o = {skin: '#c98458', top: '#f28c28', bottom: spec.outfit === 'panche' ? '#fffaf0' : '#2f6fd0', accent: '#c62839', outfit: 'shirt', hair: 'short', hair_color: '#2a1a18', scale: 1, ...spec};
  const kid = o.age === 'child', saree = o.outfit === 'saree', panche = o.outfit === 'panche', skirt = saree && kid, fem = saree || o.bindi || ['bun', 'long', 'plaits'].includes(o.hair);
  const g = G(null), c = {g, o, br: []}, sk = M(o.skin, .6), hair = M(o.hair_color, .45);
  const T = c.T = G(g, 0, .95, 0);
  // torso: a kurta is longer, a saree has a blouse
  const shirtC = saree ? (o.blouse || o.accent) : o.top, long = o.outfit === 'kurta';
  add(T, lathe([[0, long ? -.32 : -.12], [.27, long ? -.3 : -.1], [.33, .05], [.33, .25], [.36, .45], [.33, .62], [.2, .75], [.12, .8], [0, .8]]), M(shirtC, .7), 0, 0, 0, 1, 1, .8);
  add(T, cyl(.13, .14, .2), sk, 0, .82, 0);
  if (o.outfit === 'shirt' || long) [.5, .33, .16].forEach(y => add(T, SPH, M('#fff', .3), 0, y, .285, .028));
  if (o.outfit === 'tshirt') add(T, SPH, M(o.accent, .6), 0, .4, .27, .12, .12, .03);
  if (!saree) add(T, new THREE.TorusGeometry(.13, .04, 10, 30), M(shirtC, .7), 0, .77, .02).rotation.x = Math.PI / 2;
  if (panche) { add(T, SPH, M(o.bottom || '#ffffff', .8), 0, -.03, 0, .35, .22, .29); for (const s of [-1, 1]) add(T, tube([[s * .13, .8, -.12], [s * .24, .8, .05], [s * .25, .62, .27], [s * .24, .3, .31], [s * .25, -.02, .32]], .075), M(s < 0 ? o.accent : '#ffd21f', .7)) }
  else if (!saree) add(T, SPH, M(o.bottom, .8), 0, -.03, 0, .34, .2, .28);
  if (saree) {
    c.sk = G(T); add(c.sk, lathe([[.3, .08], [.36, -.05], [.44, -.35], [.54, -.68], [.56, -.8], [.5, -.8]]), M(o.top, .7, {side: 2}));
    add(c.sk, lathe([[.535, -.64], [.565, -.7], [.575, -.8], [.55, -.8]]), M(o.accent === o.top ? '#ffc928' : o.accent, .35, {side: 2, metalness: .3}));
    add(T, new THREE.TorusGeometry(.32, .045, 10, 40), GOLD(), 0, .04, 0, 1, .85, 1).rotation.x = Math.PI / 2;
    if (!kid) { add(T, tube([[.36, -.02, .12], [.2, .2, .3], [-.02, .42, .33], [-.22, .66, .2], [-.27, .74, 0], [-.27, .55, -.27], [-.25, .05, -.36], [-.25, -.45, -.42]], .12), M(o.top, .7));
      add(T, tube([[.4, .03, .18], [.24, .27, .36], [.03, .5, .38], [-.17, .73, .23], [-.22, .83, 0], [-.2, .6, -.32]], .025), GOLD()) }
  }
  if (fem && !kid) add(T, new THREE.TorusGeometry(.17, .022, 8, 30), M('#ffc928', .25, {metalness: .6}), 0, .75, .05).rotation.x = 1.25;
  // head
  const Hd = c.H = G(T, 0, .92, 0), h = G(Hd, 0, .5, 0); c.head = h;
  add(h, SPH, sk, 0, 0, 0, .6, .57, .55); add(h, SPH, sk, 0, -.2, .06, .5, .36, .45);
  [-1, 1].forEach(s => { add(h, SPH, sk, s * .6, -.04, 0, .1, .14, .08); if (fem) add(h, SPH, M('#ffc928', .2, {metalness: .6}), s * .64, -.2, .03, .055) });
  add(h, SPH, sk, 0, -.1, .57, .085, .075, .08);
  [-1, 1].forEach(s => { const b = add(h, SPH, M(o.blush || '#ef8f77', .8), s * .36, -.2, .4, .1, .065, .05); b.rotation.y = s * .6; b.castShadow = false });
  c.eyes = [-1, 1].map(s => {
    const e = G(h, s * .215, .06, .475); e.rotation.y = s * .28; const w = add(e, SPH, M('#fff', .2), 0, 0, 0, .145, .175, .07);
    const p = G(e, 0, 0, .045); add(p, SPH, M(o.eye_color || '#5a2f16', .2), 0, 0, 0, .088, .105, .045); add(p, SPH, M('#120a08', .1), 0, 0, .02, .055, .07, .035);
    add(p, SPH, M('#fff', .1, {emissive: '#fff', emissiveIntensity: .8}), .032, .042, .05, .022);
    if (fem) add(e, tube([[-.14, .06, .05], [-.06, .165, .06], [.06, .165, .06], [.15, .07, .05]], .017), M('#1a0f0e'));
    const shut = add(e, tube([[-.13, .03, .06], [-.05, -.035, .085], [.05, -.035, .085], [.13, .03, .06]], .02), M('#2a1210')); shut.visible = false;
    return {e, p, w, shut};
  });
  const browC = o.hair === 'bald' ? (o.hair_color || '#777') : o.hair_color;
  c.brow = [-1, 1].map(s => { const b = add(h, cap(.03, .17), M(browC), s * .22, .3, .47); b.rotation.set(0, s * .3, Math.PI / 2 - s * .2); return b });
  c.mouth = G(h, 0, -.285, .475); add(c.mouth, SPH, M('#6e1420', .5), 0, 0, 0, .14, .1, .05);
  add(c.mouth, SPH, M('#ff6f7d', .5), 0, -.04, .025, .085, .04, .035); add(c.mouth, SPH, M('#fff', .3), 0, .045, .025, .1, .025, .03);
  c.smile = add(h, tube([[-.15, -.25, .475], [-.07, -.305, .5], [.07, -.305, .5], [.15, -.25, .475]], .02), M('#6e1420'));
  if (o.mustache) [-1, 1].forEach(s => { add(h, tube([[0, -.185, .56], [s * .1, -.175, .565], [s * .21, -.2, .525], [s * .3, -.13, .47]], .042), hair); add(h, SPH, hair, s * .3, -.13, .47, .036) });
  if (o.beard) { add(h, SPH, hair, 0, -.36, .3, .42, .3, .32); add(h, SPH, hair, 0, -.48, .26, .28, .2, .24) }
  if (o.glasses) { for (const s of [-1, 1]) add(h, new THREE.TorusGeometry(.13, .018, 8, 30), M('#2a2a33', .3), s * .215, .06, .56); add(h, cyl(.012, .012, .12), M('#2a2a33', .3), 0, .07, .57).rotation.z = Math.PI / 2 }
  // hair and hats
  if (o.hair !== 'bald') { const hs = add(h, new THREE.SphereGeometry(1, 40, 24, 0, 6.29, 0, 1.45), hair, 0, .03, -.05, .64, .63, .6); hs.rotation.x = -.42 }
  else for (const s of [-1, 1]) add(h, SPH, hair, s * .5, .02, -.12, .16, .2, .3);
  if (o.hat === 'peta') {
    const p = G(h, 0, .35, -.03); p.rotation.x = -.12; const hc = o.hat_color || '#e5232e';
    for (let i = 0; i < 4; i++) { const r = add(p, new THREE.TorusGeometry(.5 - i * .045, .11, 14, 44), M(i % 2 ? '#ffcf33' : hc, .55), 0, .02 + i * .1, 0); r.rotation.x = Math.PI / 2; r.rotation.y = (i % 2 ? 1 : -1) * .1 }
    add(p, SPH, M(hc, .6), 0, .3, 0, .4, .2, .4); add(p, SPH, GOLD(), 0, .17, .56, .09, .11, .05); add(p, SPH, M('#19a7a0', .15), 0, .17, .6, .045, .06, .03);
    add(p, SPH, M('#fff', .8), 0, .48, .42, .05, .22, .03).rotation.x = -.12;
  } else if (o.hat === 'cap') { add(h, new THREE.SphereGeometry(1, 32, 16, 0, 6.29, 0, 1.5), M(o.hat_color || '#2b6cb0', .6), 0, .1, -.02, .62, .55, .6); add(h, cyl(.34, .34, .03), M(o.hat_color || '#2b6cb0', .6), 0, .18, .45, 1, 1, .9) }
  else if (o.hair === 'short') for (let i = 0; i < 5; i++) add(h, SPH, hair, -.24 + i * .12, .45 + (i % 2) * .04, .28, .13, .13, .16);
  if (o.hair === 'plaits') [-1, 1].forEach(s => { const b = G(h, s * .52, -.1, -.18); for (let i = 0; i < 5; i++) add(b, SPH, hair, s * .05 * i * .6, -.16 * i, 0, .115 - .008 * i); add(b, SPH, M(o.accent, .6), s * .13, -.72, 0, .1, .07, .07); add(b, SPH, M('#fff'), 0, .08, .05, .09); add(b, SPH, M('#ff7a2f'), s * .05, 0, .09, .06); c.br.push([b, s]) });
  if (o.hair === 'bun') { add(h, SPH, hair, 0, .12, -.62, .27); for (let i = 0; i < 9; i++) { const a = -.3 + i / 8 * 3.74; add(h, SPH, M(i % 2 ? '#fff' : '#ff8a2f'), Math.cos(a) * .33, .12 + Math.sin(a) * .33, -.55, .075) } }
  if (o.hair === 'long') add(h, cap(.42, .5), hair, 0, -.35, -.32, 1, 1, .6);
  if (o.bindi) add(h, SPH, M('#d8152a', .4), 0, .2, .545, .04, .04, .02);
  // arms with hands, legs with sandals
  c.sl = [-1, 1].map(s => v(s * .36, .6, 0));
  c.arm = [-1, 1].map(() => { const L = limb(T, .1, .082, .4, .38, M(shirtC, .7), sk); L.h = G(T); add(L.h, SPH, sk, 0, -.04, 0, .115, .13, .085);
    [-1, 0, 1].forEach(i => add(L.h, cap(.034, .09), sk, i * .058, -.17, 0)); add(L.h, cap(.034, .07), sk, .11, -.06, .02).rotation.z = .8;
    if (saree) [0, 1, 2].forEach(i => add(L.h, new THREE.TorusGeometry(.088, .018, 8, 24), M(['#e5232e', '#ffc928', '#19a7a0'][i]), 0, .1 + i * .045, 0).rotation.x = Math.PI / 2); return L });
  const legC = saree ? sk : panche ? M(o.bottom || '#ffffff', .8) : M(o.bottom, .8);
  c.leg = [-1, 1].map(() => { const L = limb(g, panche ? .165 : .1, .095, .44, .42, legC, (panche || saree) ? sk : legC); L.h = G(g);
    add(L.h, SPH, sk, 0, .02, .09, .125, .09, .21); add(L.h, rbox(.25, .05, .44, .02), M('#7a4526'), 0, -.055, .09); add(L.h, tube([[-.12, 0, .12], [0, .11, .15], [.12, 0, .12]], .022), M('#5a2f16'));
    if (panche) add(L.a, new THREE.TorusGeometry(.165, .03, 8, 30), M('#ffc928', .4), 0, -.2, 0).rotation.x = Math.PI / 2; return L });
  const s = (kid ? .8 : 1) * (o.scale || 1); g.scale.setScalar(s); if (kid) h.scale.setScalar(1.08);
  return c;
}

/** Hand targets for pose(): (b = beat count, s = -1 left / 1 right) → where that hand goes, in the torso's space. */
export const POSES = {
  swing: (b, s) => v(s * (.62 + .1 * Math.sin(b * 3.14)), .45 + s * .42 * Math.sin(b * 3.14), .35),
  up: (b, s) => v(s * .78 + .1 * Math.sin(b * 3.14), 1.12 + .12 * Math.abs(Math.sin(b * 3.14)), .25),
  clap: (b, s) => { const k = Math.pow(Math.abs(Math.cos(b * 3.14)), .7); return v(s * mix(.42, .05, k), .55 + .1 * k, .5) },
  hip: (b, s) => v(s * .42, .1, .14),
  pump: (b, s) => v(s * .5, .62 + .48 * Math.max(0, s * Math.sin(b * 3.14)), .4),
  showR: (b, s) => s > 0 ? v(.72, .62 + .08 * Math.sin(b * 6.28), .42) : v(-.42, .1, .14),
  showL: (b, s) => s < 0 ? v(-.72, .62 + .08 * Math.sin(b * 6.28), .42) : v(.42, .1, .14),
  stop: (b, s) => v(s * .3, .75, .7),
  wave: (b, s) => s > 0 ? v(.6 + .14 * Math.sin(b * 6.28), 1.15, .3) : v(-.42, .1, .14),
  point: (b, s) => s > 0 ? v(.85, .7, .55) : v(-.42, .1, .14),
  namaste: (b, s) => v(s * .04, .62, .45),
  think: (b, s) => s > 0 ? v(.12, 1.0, .5) : v(-.1, .35, .4),
  talk: (b, s) => v(s * (.5 + .08 * Math.sin(b * 3.14 + s)), .42 + .12 * Math.abs(Math.sin(b * 1.57 + s)), .45),
  shrug: (b, s) => v(s * .62, .72, .3),
  eye: (b, s) => s > 0 ? v(.44, 1.2, .62) : v(-.42, .1, .14),
};
const EMO = {happy: [0, 0, 1], surprised: [.06, 0, 1.22], sad: [.02, -.3, .92], angry: [-.04, .38, .92], excited: [.05, 0, 1.12], thinking: [.03, .15, .96]};
function face_(c, t, {mouth = 0, eye = 1, look = [0, 0], emotion = 'happy', off = 0}) {
  const blink = ((t * .41 + off * .37 + .3) % 1) < .045, E = EMO[emotion] || EMO.happy;
  c.eyes.forEach(q => { q.w.visible = q.p.visible = !blink; q.shut.visible = blink; q.p.position.x = clamp(look[0] * .06, -.045, .045); q.p.position.y = clamp(look[1] * .05, -.03, .03); q.e.scale.setScalar(eye * E[2]) });
  const peta = c.o.hat === 'peta';
  c.brow.forEach((q, i) => { const s = i ? 1 : -1; q.position.y = (peta ? .275 : .3) + (peta ? .015 : .05) * mouth + (eye * E[2] - 1) * (peta ? .1 : .2) + E[0]; q.rotation.z = Math.PI / 2 - s * (.2 + E[1]) });
  const m = clamp(mouth); c.mouth.visible = m > .12; c.smile.visible = !c.mouth.visible; c.mouth.scale.set(1.05 - .15 * m, .45 + 1.0 * m, 1);
  const frown = emotion === 'sad' || emotion === 'angry'; c.smile.scale.y = frown ? -1 : 1; c.smile.position.y = frown ? -.56 : 0;
}
/** Dance and talk to the beat. Options: p (pose name), p2 + pk (blend to a second pose), k (energy 0-1), hop, x, z, ry, air (jump),
 *  mouth (0-1, usually loud(t, id)), eye, look [x, y], emotion, kick (0-1 kicks the right foot), off (beat offset so people differ), sway. */
export function pose(c, t, {p = 'swing', k = 1, hop = .12, x = 0, z = 0, ry = 0, mouth = 0, kick = 0, eye = 1, look = [0, 0], off = 0, p2 = null, pk = 0, sway = 1, air = 0, emotion = 'happy'} = {}) {
  const b = beat(t) + off, ph = b * Math.PI, bob = Math.abs(Math.sin(ph)) * k, sw = Math.sin(ph) * k * sway;
  c.g.visible = true; c.g.position.set(x, air, z); c.g.rotation.set(0, ry, 0);
  const hy = .88 - (1 - bob) * .09 * k + hop * bob * .6;
  c.T.position.set(sw * .09, hy, 0); c.T.rotation.set(.03 * k, sw * .14, -sw * .07);
  c.H.rotation.set(-.03 + .06 * Math.cos(ph * 2) * k + look[1] * .5, look[0] * .6 - sw * .05, sw * .12);
  if (c.sk) { c.sk.rotation.set(0, sw * .35, sw * .1); const f = 1 + .05 * bob; c.sk.scale.set(f, 1, f) }
  c.br.forEach(([q, s]) => q.rotation.z = s * (.18 + .25 * bob) + sw * .2);
  [-1, 1].forEach((s, i) => {
    const q = (POSES[p] || POSES.swing)(b, s); if (p2) q.lerp((POSES[p2] || POSES.swing)(b, s), pk);
    const r = reach(c.arm[i], c.sl[i], q, v(s * .7, -.9, -.35)); c.arm[i].h.position.copy(r.e); c.arm[i].h.quaternion.setFromUnitVectors(DOWN, r.w);
    const lift = Math.max(0, s * Math.sin(ph)) * k * hop * 1.3; const f = v(s * .2, .09 + lift, .02);
    if (s > 0 && kick) f.lerp(v(.93, .52, .22), kick);
    const lr = reach(c.leg[i], v(s * .17 + sw * .09, hy - .02, 0), f, v(0, .1, 1)); c.leg[i].h.position.copy(lr.e); c.leg[i].h.rotation.set(0, s * .25, s > 0 ? kick * .75 : 0);
  });
  face_(c, t, {mouth, eye, look, emotion, off});
}
/** Exact acting: hands [left, right] and feet [left, right] as points in the character's own space
 *  (shoulders near y 1.55, hips near y .9 before scale), plus mouth, look, emotion, lean, roll, tw (twist), hy (hip height). */
export function act(c, t, {x = 0, y = 0, z = 0, ry = 0, hy = .88, hands, feet = [v(-.2, .09, .02), v(.2, .09, .02)], mouth = 0, look = [0, 0], roll = 0, eye = 1, tw = 0, lean = 0, emotion = 'happy', off = 0} = {}) {
  c.g.visible = true; c.g.position.set(x, y, z); c.g.rotation.set(0, ry, 0);
  c.T.position.set(0, hy + .018 * Math.sin(t * 6 + off), 0); c.T.rotation.set(lean, tw, roll * .4);
  c.H.rotation.set(look[1] * .5 + .02 * Math.sin(t * 5 + off) - .04 * mouth, look[0] * .6, roll);
  hands = hands || [v(-.42, .1, .14), v(.42, .1, .14)];
  [-1, 1].forEach((s, i) => { const r = reach(c.arm[i], c.sl[i], hands[i], v(s * .7, -.9, -.35)); c.arm[i].h.position.copy(r.e); c.arm[i].h.quaternion.setFromUnitVectors(DOWN, r.w);
    const l = reach(c.leg[i], v(s * .17, hy - .02, 0), feet[i], v(0, .3, 1)); c.leg[i].h.position.copy(l.e); c.leg[i].h.rotation.set(0, s * .2, 0) });
  if (c.sk) c.sk.rotation.set(0, 0, 0);
  face_(c, t, {mouth, eye, look, emotion, off});
}
/** Walk from x0 to x1 between t0 and t1 (legs and arms swing, then they stand). Returns the current x. */
export function walk(c, t, {x0, x1, t0, t1, z = 0, mouth = 0, emotion = 'happy', look = [0, 0]}) {
  const k = smooth(t0, t1, t), x = mix(x0, x1, k), moving = t > t0 && t < t1, ph = t * 7.5, s = moving ? 1 : 0;
  act(c, t, {x, z, ry: moving ? (x1 > x0 ? 1 : -1) * 1.1 : 0, hy: .88 + .03 * Math.abs(Math.sin(ph)) * s, mouth, emotion, look,
    hands: [v(-.42, .2, .14 + .25 * Math.sin(ph) * s), v(.42, .2, .14 - .25 * Math.sin(ph) * s)],
    feet: [v(-.2, .09 + .12 * Math.max(0, Math.sin(ph)) * s, .02 + .25 * Math.sin(ph) * s), v(.2, .09 + .12 * Math.max(0, -Math.sin(ph)) * s, .02 - .25 * Math.sin(ph) * s)]});
  return x;
}

// ---------- 2D on top of the picture ----------
const FONT = s => `800 ${s}px Baloo`;
/** Big bold text with a dark outline and a little depth (Kannada works). k scales it (use pop), rot tilts it. */
export function bigText(g, s, x, y, size, fill = '#fff', {k = 1, rot = 0, stroke = '#4a0d1c', sw = size * .16, depth = size * .07, maxW = 960} = {}) {
  if (k <= .01) return; g.save(); g.translate(x, y); g.rotate(rot); g.scale(k, k); g.font = FONT(size); const w = g.measureText(s).width; if (w > maxW) g.scale(maxW / w, maxW / w);
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.strokeStyle = stroke; g.lineWidth = sw;
  for (let d = depth; d >= 0; d -= 2) g.strokeText(s, 0, d); g.fillStyle = fill; g.fillText(s, 0, 0); g.restore();
}
/** A rounded label with a soft shadow: counters, hook lines, translations, your page handle. */
export function pill(g, s, x, y, size, bg = '#fff', fg = '#e5232e', k = 1) {
  if (k <= .01) return; g.save(); g.translate(x, y); g.scale(k, k); g.font = FONT(size); const w = g.measureText(s).width + size * 1.1, h = size * 1.5;
  g.fillStyle = 'rgba(60,10,20,.28)'; g.beginPath(); g.roundRect(-w / 2, -h / 2 + 8, w, h, h / 2); g.fill();
  g.fillStyle = bg; g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, h / 2); g.fill();
  g.fillStyle = fg; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, 0, size * .07); g.restore();
}
/** The last seconds: a big line, up to 12 recap cards that pop in one by one, and the page's handle. u = seconds since the end card began. */
export function endCard(g, {u, W = 1080, title, cards = [], handle, accent = '#ffdf2b', red = '#e5232e'}) {
  const S = W / 1080; if (title) bigText(g, title, W / 2, 265 * S, 96 * S, accent, {k: pop(u / .4)});
  const cols = cards.length > 6 ? 3 : 2, cw = (cols === 3 ? 316 : 440) * S;
  cards.forEach((cd, i) => { const c = i % cols, r = i / cols | 0, x = W / 2 + (c - (cols - 1) / 2) * (cw + 19 * S), y = (400 + r * 120) * S, k = pop((u - .15 - i * .05) / .3); if (k <= .01) return;
    g.save(); g.translate(x, y); g.scale(k, k); g.fillStyle = 'rgba(60,10,20,.25)'; g.beginPath(); g.roundRect(-cw / 2, -48 * S, cw, 112 * S, 24 * S); g.fill();
    g.fillStyle = '#fff'; g.beginPath(); g.roundRect(-cw / 2, -55 * S, cw, 112 * S, 24 * S); g.fill(); g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillStyle = red; g.font = FONT(46 * S); g.fillText(cd[0], 0, -20 * S); if (cd[1]) { g.fillStyle = '#5a3a3a'; g.font = FONT(26 * S); g.fillText(cd[1], 0, 38 * S) } g.restore() });
  if (handle) pill(g, handle, W / 2, 1560 * S, 44 * S, red, '#fff', pop((u - 1.2) / .4) * (1 + .03 * pulse(u)));
}
