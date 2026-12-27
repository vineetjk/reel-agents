// An example of a hand-directed 3D cartoon film (style cartoon3d), to learn the kit from. Don't copy its story:
// direct each job's own. Four scenes: a hook on a rangoli stage, Putti asks, Ajja answers, everyone dances at the end.
import {THREE, makeRenderer, stage, camera, character, pose, act, beat, pulse, pop, smooth, mix, clamp,
  M, add, G, SPH, cyl, lathe, tube, floorArt, palm, house, hills, clouds, bunting, flowers, shower, pedestal, face,
  bigText, pill, endCard, v} from '/kit/toon3d.js';

// A Channapatna-style spinning top and stacking toy: turned wood with bright lacquer stripes.
function top(p, cols) {
  const g = G(p), h = .9;
  for (let i = 0; i < 5; i++) { const a = i / 5, b = (i + 1) / 5, r = y => .1 + .42 * Math.sin(Math.PI * (1 - y) * .95);
    add(g, lathe([[r(a) * .98, a * h], [r(a), a * h + .005], [r(b), b * h], [r(b) * .98, b * h]]), M(cols[i % cols.length], .25, {metalness: .05}), 0, .05, 0) }
  add(g, cyl(.04, .07, .22), M('#7a4a22', .4), 0, h + .14, 0); add(g, cyl(.01, .05, .12), M('#3a2416', .4), 0, .02, 0); return g;
}
function stacker(p, cols) {
  const g = G(p); add(g, cyl(.42, .46, .14), M('#ffd21f', .25), 0, .07, 0); add(g, cyl(.05, .05, 1.1), M('#c98a4a', .4), 0, .6, 0);
  for (let i = 0; i < 5; i++) add(g, new THREE.TorusGeometry(.36 - i * .05, .11 - i * .01, 16, 40), M(cols[i % cols.length], .22), 0, .22 + i * .19, 0).rotation.x = Math.PI / 2;
  add(g, SPH, M('#e5232e', .22), 0, 1.24, 0, .14); face(g, 0, 1.26, .13, .28); return g;
}

export async function create({job, W, H, loud}) {
  const R = makeRenderer(W, H), st = stage(R, {time: 'sunny'}), S = st.scene, cam = camera(W, H);
  const cast = job.channel.cast, sc = job.scenes, T = i => sc[i].start, E = i => sc[i].end;
  const COLS = ['#e5232e', '#ffd21f', '#19a7a0', '#ff7a2f', '#6a4bd1'];
  // the stage, built once
  const world = G(S); world.add(floorArt(3.5)); hills(world); const palms = [palm(world, -3.6, -5, 1.05, .6), palm(world, 3.9, -6, 1.2, -.6), palm(world, -5.2, -9, 1.1, .5)];
  house(world, -2.1, -9.5, 1, '#ffe9b8', .25); house(world, 2.0, -11, 1.05, '#ffd0c4', -.3);
  const sky = clouds(world), flags = bunting(world, {colors: ['#e5232e', '#ffd21f']}), fl = flowers(world), conf = shower(S, {kind: 'confetti', t0: T(3)});
  const ped = pedestal(S), toys = G(S), t1 = top(toys, COLS), t2 = top(toys, ['#19a7a0', '#ffd21f', '#ff4f8b']), stk = stacker(toys, COLS);
  t1.position.set(-.55, 0, 0); t2.position.set(.6, 0, .1); t2.scale.setScalar(.8); stk.position.set(0, 0, -.35);
  const ajja = character(cast.ajja), putti = character(cast.putti); S.add(ajja.g, putti.g);
  const handToy = top(G(S), COLS); handToy.scale.setScalar(.5); const hand = handToy.parent;

  return {
    renderAt(t) {
      const b = beat(t), pb = pulse(t), i = Math.max(0, sc.findIndex(s => t < s.end)), u = t - T(i);
      palms.forEach(p => p.step(t)); sky.step(t); flags.step(t); conf.step(t);
      ajja.g.visible = putti.g.visible = false; ped.visible = toys.visible = hand.visible = false;
      st.setTime(i === 3 ? 'evening' : 'sunny', i === 3 ? smooth(T(3) - .2, T(3) + .5, t) : 1, 'sunny');
      let cp = v(0, 2.55, 12.4), ct = v(0, 2.45, 0);
      if (i === 0) { // hook: the toys pop up one by one on the beat, the camera pushes in
        ped.visible = toys.visible = true; toys.position.set(0, .47, .1);
        [t1, stk, t2].forEach((q, k) => { const s = pop((t - .3 - k * .45) / .45); q.scale.setScalar(s * (q === t2 ? .8 : 1) * (1 + .06 * pb)) });
        t1.rotation.y = t * 9; t2.rotation.y = -t * 7; stk.rotation.z = .08 * Math.sin(b * Math.PI);
        cp.set(.4 * Math.sin(t * .5), 2.2, mix(9.5, 7.2, smooth(0, 4, t))); ct.set(0, 1.25, 0);
      } else if (i === 1) { // Putti asks, pointing at the spinning top; Ajja listens
        ped.visible = toys.visible = true; toys.position.set(.2, .47, -.6); t1.rotation.y = t * 9; t2.rotation.y = -t * 7;
        pose(putti, t, {p: 'point', x: -1.1, z: .7, ry: .5, mouth: loud(t, 'putti'), look: [.3, 0], k: .4, off: .5, emotion: 'excited'});
        pose(ajja, t, {p: 'hip', x: 1.5, z: .3, ry: -.45, k: .3, look: [-.4, -.05], emotion: 'happy'});
        cp.set(mix(-.6, .3, smooth(T(1), E(1), t)), 2.4, 10.8); ct.set(0, 1.9, 0);
      } else if (i === 2) { // Ajja answers and shows a toy; Putti claps on the beat
        hand.visible = true; act(ajja, t, {x: .9, z: .5, ry: -.25, mouth: loud(t, 'ajja'), look: [-.2, 0], emotion: 'excited', off: 1,
          hands: [v(-.42, .1, .14), v(.55, .75 + .05 * Math.sin(b * Math.PI * 2), .55)]});
        ajja.g.updateMatrixWorld(true); ajja.arm[1].h.getWorldPosition(hand.position); hand.position.y += .08; hand.rotation.y = t * 8;
        pose(putti, t, {p: 'clap', x: -.85, z: .2, ry: .45, look: [.4, .1], hop: .2, emotion: 'happy'});
        const z = smooth(T(2) + 1.2, T(2) + 1.8, t); cp.set(.3, mix(2.5, 2.8, z), mix(10.8, 9.4, z) - .15 * pb); ct.set(.3, mix(2.2, 2.6, z), 0);
      } else { // the end: everyone dances under confetti
        ped.visible = toys.visible = true; toys.position.set(0, .47, -1.4); t1.rotation.y = t * 9; t2.rotation.y = -t * 7;
        const j = .3 * Math.pow(Math.abs(Math.sin(b * Math.PI)), 1.3);
        pose(ajja, t, {p: 'up', x: .95, z: .6, ry: -.15, hop: .2, air: j, off: 1, emotion: 'excited'});
        pose(putti, t, {p: 'clap', x: -.95, z: .6, ry: .15, hop: .2, air: j, emotion: 'excited'});
        cp.set(.3 * Math.sin(u * .8), 3, 12.6); ct.set(0, 2.95, 0);
      }
      cam.position.copy(cp); cam.lookAt(ct); R.render(S, cam); return R.domElement;
    },
    overlay(g, t) {
      const i = Math.max(0, sc.findIndex(s => t < s.end)), s = sc[i], pb = pulse(t), Y = '#ffdf2b';
      if (i === 0) { pill(g, 'Made in Karnataka', W / 2, 262, 46, '#fff', '#e5232e', pop((t - .1) / .35) * (1 + .03 * pb));
        // the hook's words pop in one by one, two lines, the word being said in yellow
        g.font = '800 104px Baloo'; const rows = [[]]; let wsum = 0;
        s.words.forEach(w => { const ww = g.measureText(w.w + ' ').width; if (wsum + ww > 900 && rows[rows.length - 1].length) { rows.push([]); wsum = 0 } rows[rows.length - 1].push([w, ww]); wsum += ww });
        rows.forEach((row, r) => { let x = W / 2 - row.reduce((a, q) => a + q[1], 0) / 2;
          row.forEach(([w, ww]) => { if (t >= w.t0) bigText(g, w.w, x + ww / 2 - 14, 430 + r * 150, 104, t < w.t1 + .1 ? Y : '#fff', {k: pop((t - w.t0 + .05) / .35), rot: r % 2 ? .02 : -.02}); x += ww }) }) }
      if (i === 1 || i === 2) { const line = s.words.filter(w => t >= w.t0 - .05).map(w => w.w).join('  '); bigText(g, line, W / 2, 360, 92, '#fff', {maxW: 960}) }
      if (i === 2) { const w = s.words.find(q => q.w.includes('ಚನ್ನಪಟ್ಟಣ')) || s.words[0]; if (t >= w.t0) { bigText(g, 'ಚನ್ನಪಟ್ಟಣ', W / 2, 560, 200, Y, {k: pop((t - w.t0) / .35) * (1 + .04 * pb), rot: .03}); pill(g, 'Channapatna', W / 2, 720, 54, '#e5232e', '#fff', pop((t - w.t0 - .1) / .3)) } }
      if (i === 3) endCard(g, {u: t - s.start, W, title: s.narration, cards: [['ಬುಗುರಿ', 'top'], ['ಗೊಂಬೆ', 'doll']], handle: '@' + job.channel.name.toLowerCase()});
    }
  };
}
