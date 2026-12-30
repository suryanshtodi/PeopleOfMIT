// What all missions share: things that glow in the world, people to dodge, ghosts, guides on the ground and small helpers.
import * as T from 'three';
import {campus} from '../../shared/physics.mjs';

export const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
export const lerp = (a, b, k) => a + (b - a) * k;
export const ease = (rate, dt) => 1 - Math.exp(-rate * dt);
export const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
/** Repeatable random numbers: the same seed gives the same people and puddles. */
export function dice(seed) {
  let a = seed >>> 0 || 1;
  const next = () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  return Object.assign(next, {between: (lo, hi) => lo + (hi - lo) * next(), pick: list => list[Math.floor(next() * list.length)], chance: p => next() < p});
}
export const clock = s => { s = Math.max(0, s); const m = Math.floor(s / 60); return m + ':' + String(Math.floor(s % 60)).padStart(2, '0'); };
export const exact = s => { const c = Math.round(s * 10), m = Math.floor(c / 600); return m + ':' + ((c % 600) / 10).toFixed(1).padStart(4, '0'); };

export const GOLD = 0xffb52e, MINT = 0x4fe3b0, CORAL = 0xff6a4d, SKY = 0x62b8ff;

export function createKit(ctx) {
  const {scene, bus, player} = ctx, world = campus(), group = new T.Group();
  group.name = 'missions';
  scene.add(group);
  const glowing = new Set(), geo = {};
  /** Unlit colours have to follow the exposure of the picture: full sun and a dark lane differ a thousandfold. */
  const light = () => { const e = ctx.gfx?.post?.expo; return e ? 1 / Math.max(1e-3, e.lo * 2) : 1; };
  /** A material that looks equally bright by day and night. */
  function glow(colour, {opacity = 1, strength = 1, additive = false, ...rest} = {}) {
    const m = new T.MeshBasicMaterial({transparent: opacity < 1 || additive || !!rest.vertexColors, opacity, blending: additive ? T.AdditiveBlending : T.NormalBlending, depthWrite: !(opacity < 1 || additive), fog: false, ...rest});
    m.userData.base = new T.Color(colour).multiplyScalar(strength);
    m.addEventListener('dispose', () => glowing.delete(m));
    glowing.add(m);
    m.color.copy(m.userData.base).multiplyScalar(light());
    return m;
  }
  const solid = (colour, rough = .7, more = {}) => new T.MeshStandardMaterial({color: colour, roughness: rough, ...more});

  geo.beam = (() => {
    const g = new T.CylinderGeometry(1, 1, 1, 28, 6, true).translate(0, .5, 0), y = g.attributes.position, c = new Float32Array(y.count * 4);
    for (let i = 0; i < y.count; i++) c.set([1, 1, 1, (1 - y.getY(i)) ** 2.2], i * 4);
    return g.setAttribute('color', new T.BufferAttribute(c, 4));
  })();
  geo.dot = (() => { const s = new T.Shape(); s.moveTo(0, .42); s.lineTo(.34, .02); s.lineTo(.34, -.26); s.lineTo(0, .13); s.lineTo(-.34, -.26); s.lineTo(-.34, .02); return new T.ShapeGeometry(s).rotateX(-Math.PI / 2).rotateY(Math.PI); })();

  const kit = {
    ctx, world, group, glow, solid, geo,
    ground: (x, z, y = player.pos.y) => world.height(x, z, y) ?? world.terrain(x, z) ?? y,
    /** Ground at a place whose level is unknown. */
    floor(x, z) { const t = world.terrain(x, z) ?? 0; return world.height(x, z, t + .3) ?? t; },
    sound: (name, at, volume = 1) => bus.emit('sound', at ? {name, x: at.x, y: at.y + 1, z: at.z, volume} : {name, volume}),
    flash: (text, kind = 'good') => bus.emit('mission:flash', {text, kind}),
    distance: (a, b = player.pos) => Math.hypot(a.x - b.x, a.z - b.z),

    /** A column of light over a goal, with a ring on the ground. */
    beacon(colour = GOLD, radius = 2, height = 26) {
      const g = new T.Group(), beam = new T.Mesh(geo.beam, glow(colour, {additive: true, strength: .3, vertexColors: true, side: T.DoubleSide})), ring = new T.Mesh(new T.RingGeometry(1 - .13 / radius, 1, 48).rotateX(-Math.PI / 2), glow(colour, {opacity: .85}));
      beam.scale.set(radius * .8, height, radius * .8);
      ring.scale.setScalar(radius);
      g.add(beam, ring);
      group.add(g);
      let pulse = 0;
      return {group: g, beam, ring, radius,
        at(x, y, z) { g.position.set(x, y + .06, z); return this; },
        colour(c) { for (const m of [beam, ring]) m.material.userData.base.set(c).multiplyScalar(m === beam ? .3 : 1); },
        update(dt) {
          pulse += dt;
          const d = kit.distance(g.position, ctx.camera.position);
          ring.scale.setScalar(radius * (1 + .07 * Math.sin(pulse * 4)));
          // From far away the column has to stay wider than a hair, close by it must not blind.
          beam.scale.x = beam.scale.z = Math.max(radius * .8, d * .006);
          beam.material.opacity = clamp((d - radius - 2) / 14) * .8;
          beam.visible = beam.material.opacity > .01;
        },
        remove() { g.removeFromParent(); beam.material.dispose(); ring.material.dispose(); ring.geometry.dispose(); }};
    },

    /** Arrows on the ground along a Line, ahead of the player. */
    guide(line, colour = MINT, count = 14) {
      const mesh = new T.InstancedMesh(geo.dot, glow(colour, {opacity: .9, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}), count), m = new T.Matrix4(), q = new T.Quaternion(), up = new T.Vector3(0, 1, 0), n = new T.Vector3(), tilt = new T.Quaternion(), v = new T.Vector3(), one = new T.Vector3(), p = {};
      mesh.frustumCulled = false;
      mesh.renderOrder = 3;
      group.add(mesh);
      let along = 0, wait = 0, y = player.pos.y;
      return {mesh, get along() { return along; }, get current() { return line; }, line: next => { line = next; along = 0; wait = 0; },
        update(dt) {
          if ((wait -= dt) > 0) return;
          wait = .05;
          const here = line.project(player.pos.x, player.pos.z, along);
          along = here.s;
          // Arrows stay put on the ground; only which ones are shown moves with the player.
          const gap = 3.4, first = Math.ceil((along + 2.5) / gap);
          y = player.pos.y;
          for (let i = 0; i < count; i++) {
            const s = (first + i) * gap;
            line.at(Math.min(s, line.length), 0, p);
            const h = world.height(p.x, p.z, y + .2) ?? world.terrain(p.x, p.z) ?? y, h2 = world.height(p.x + Math.sin(p.yaw) * .5, p.z + Math.cos(p.yaw) * .5, h + .2) ?? h;
            y = h;
            const size = s > line.length - 1 ? 0 : clamp((count - i) / 5) * clamp((s - along - 1.5) / 3) * 1.5;
            q.setFromAxisAngle(up, p.yaw);
            n.set(0, 0, 1).applyQuaternion(q);
            tilt.setFromAxisAngle(v.set(n.z, 0, -n.x).normalize(), -Math.atan2(h2 - h, .5));
            m.compose(v.set(p.x, h + .07, p.z), q.premultiply(tilt), one.setScalar(size));
            mesh.setMatrixAt(i, m);
          }
          mesh.instanceMatrix.needsUpdate = true;
        },
        remove() { mesh.removeFromParent(); mesh.material.dispose(); mesh.dispose(); }};
    },

    /** Wet patches of irregular shape: list of {x, z, r}. */
    puddles(list) {
      const pos = [], alpha = [], index = [], rnd = dice(list.length * 77 + 5), n = 22;
      for (const p of list) {
        const base = pos.length / 3, a0 = rnd() * 7, k = [rnd.between(.12, .24), rnd.between(.06, .14)];
        const put = (x, z, a) => { pos.push(x, kit.floor(x, z) + .025, z); alpha.push(1, 1, 1, a); };
        put(p.x, p.z, 1);
        for (let ring = 0; ring < 2; ring++) for (let i = 0; i < n; i++) {
          const a = i / n * Math.PI * 2, r = p.r * (ring ? 1.08 : .86) * (1 + k[0] * Math.sin(a * 2 + a0) + k[1] * Math.sin(a * 5 + a0 * 3)), u = base + 1 + i, v = base + 1 + (i + 1) % n;
          put(p.x + Math.sin(a) * r, p.z + Math.cos(a) * r, ring ? 0 : 1);
          if (ring) index.push(u, u + n, v + n, u, v + n, v); else index.push(base, u, v);
        }
      }
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
      g.setAttribute('normal', new T.Float32BufferAttribute(pos.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
      g.setAttribute('color', new T.Float32BufferAttribute(alpha, 4));
      g.setIndex(index);
      // Shallow water: dark from above, a mirror only at a low angle.
      const mesh = new T.Mesh(g, solid(0x2a2c29, .07, {metalness: 0, envMapIntensity: .8, transparent: true, opacity: .74, vertexColors: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1}));
      mesh.receiveShadow = true;
      mesh.renderOrder = 2;
      group.add(mesh);
      return {mesh, remove() { mesh.removeFromParent(); g.dispose(); mesh.material.dispose(); }};
    },

    /** A local person, dog or cat. Moves on its own legs when `speed` is set; missing characters are replaced by nothing. */
    actor(options) {
      const y = options.y ?? kit.floor(options.x, options.z), a = ctx.chars?.actor?.({kind: 'person', yaw: 0, ...options, y}) ?? {pos: new T.Vector3(options.x, y, options.z), yaw: options.yaw ?? 0, speed: 0, play() {}, carry() {}, remove() {}};
      a.pos.set(options.x, y, options.z);
      return a;
    },
    /** Puts an actor on the ground at (x, z) and lets the walk cycle follow. */
    walk(a, x, z, dt, yaw) {
      const dx = x - a.pos.x, dz = z - a.pos.z, d = Math.hypot(dx, dz);
      a.speed = dt > 0 ? lerp(a.speed || 0, Math.min(12, d / dt), ease(10, dt)) : 0;
      if (yaw !== undefined) a.yaw += wrap(yaw - a.yaw) * ease(9, dt); else if (d > .002) a.yaw += wrap(Math.atan2(dx, dz) - a.yaw) * ease(9, dt);
      a.pos.set(x, world.height(x, z, a.pos.y + .1) ?? world.terrain(x, z) ?? a.pos.y, z);
    },
    /** Towards a point at a speed, sliding around walls. Returns the distance left. */
    goTo(a, x, z, speed, dt) {
      const dx = x - a.pos.x, dz = z - a.pos.z, d = Math.hypot(dx, dz), step = Math.min(d, speed * dt);
      if (d < .02) { kit.walk(a, a.pos.x, a.pos.z, dt); return 0; }
      for (const turn of [0, .5, -.5, 1.1, -1.1]) {
        const yaw = Math.atan2(dx, dz) + turn, u = a.pos.x + Math.sin(yaw) * step, v = a.pos.z + Math.cos(yaw) * step, h = world.height(u, v, a.pos.y);
        if (h !== null && a.pos.y - h < 1) { kit.walk(a, u, v, dt); return d; }
      }
      kit.walk(a, a.pos.x, a.pos.z, dt);
      return d;
    },

    /** A pale figure that repeats an earlier run: frames [t, x, y, z] ten times a second. */
    ghost(frames) {
      const g = new T.Group(), skin = glow(0x9fd8ff, {opacity: .34, strength: .9});
      g.add(new T.Mesh(geo.body ??= new T.CapsuleGeometry(.24, .78, 5, 14).translate(0, .78, 0), skin), new T.Mesh(geo.head ??= new T.SphereGeometry(.15, 16, 12).translate(0, 1.62, 0), skin));
      group.add(g);
      let i = 0;
      return {group: g, update(t) {
        while (i < frames.length - 2 && frames[i + 1][0] <= t) i++;
        const a = frames[i], b = frames[Math.min(i + 1, frames.length - 1)], k = clamp((t - a[0]) / Math.max(.01, b[0] - a[0]));
        g.position.set(lerp(a[1], b[1], k), lerp(a[2], b[2], k) + Math.abs(Math.sin(t * 9)) * .05, lerp(a[3], b[3], k));
        if (Math.hypot(b[1] - a[1], b[3] - a[3]) > .02) g.rotation.y += wrap(Math.atan2(b[1] - a[1], b[3] - a[3]) - g.rotation.y) * .3;
        g.rotation.x = 0;
        const d = kit.distance(g.position);
        skin.opacity = .34 * clamp((d - 1.2) / 3);
        g.visible = t < frames.at(-1)[0] + 1;
      }, remove() { g.removeFromParent(); skin.dispose(); }};
    },
    update() { const k = light(); for (const m of glowing) m.color.copy(m.userData.base).multiplyScalar(k); }
  };
  return kit;
}
