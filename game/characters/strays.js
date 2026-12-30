// The dogs and cats of the campus: each has a home, walks a little, sits, scratches and sleeps. Same for every player, from the clock.
import {hash} from './looks.js';

const HOMES = [['dog', 'sp'], ['dog', 'sp'], ['dog', 'fc2'], ['dog', 'gate2'], ['dog', 'sports-park'], ['dog', 'ab1'], ['dog', 'b9'], ['cat', 'fc1'], ['cat', 'annapoorna'], ['cat', 'b13'], ['cat', 'ab5'], ['cat', 'sp']], TURN = 70000;
const chance = (...a) => hash(a.join(':')) % 9973 / 9973;

export function createStrays(ctx, actor, groups) {
  const all = HOMES.map(([kind, home], i) => ({kind, i, spots: groups.filter(g => g.id === home), a: null})).filter(s => s.spots.length > 1);
  const clear = (a, b) => ctx.world.raySolid(a.x, a.y + .3, a.z, b.x, b.y + .3, b.z) >= 1;
  /** Where it rests in a turn: beside one of the standing places, so that it is not in the way. */
  function rest(s, k) {
    for (let t = 0; t < 4; t++) { const g = s.spots[Math.floor(chance(s.i, k, t) * s.spots.length)], a = chance(s.i, k, 'a' + t) * 6.283, p = {x: g.x + Math.sin(a) * 1.5, y: g.y, z: g.z + Math.cos(a) * 1.5, a}, y = ctx.world.height(p.x, p.z, g.y + .4); if (y !== null && Math.abs(y - g.y) < .3 && ctx.world.clear(p.x, p.z, y)) { p.y = y; return p; } }
    const g = s.spots[0]; return {x: g.x, y: g.y, z: g.z, a: 0};
  }
  let tick = 0;
  return function update() {
    tick++;
    const now = ctx.clock.now(), c = ctx.camera.position, hour = ctx.clock.hour;
    for (const s of all) {
      const near = Math.hypot(s.spots[0].x - c.x, s.spots[0].z - c.z);
      if (near > 130) { s.a?.remove(); s.a = null; s.k = undefined; continue; }
      if (near > 110 && !s.a || s.a && near > 45 && (tick + s.i) % 4) continue;
      const time = now + s.i * 9100, k = Math.floor(time / TURN), at = time % TURN / 1000;
      if (s.k !== k) { s.from = s.k === k - 1 ? s.to : rest(s, k - 1); s.to = rest(s, k); if (chance(s.i, k, 'stay') < .45 || !clear(s.from, s.to)) s.to = s.from; s.k = k; s.length = Math.hypot(s.to.x - s.from.x, s.to.z - s.from.z); const r = chance(s.i, k, 'do'), tired = hour > 11 && hour < 16 || hour > 22 || hour < 6 ? .62 : .25; s.does = r < tired ? 'sleep' : r < tired + .22 ? 'sit' : r < tired + .30 ? 'scratch' : r < tired + .34 && s.kind === 'dog' ? 'bark' : r < .9 ? 'sit' : 'idle'; }
      s.a ??= actor({kind: s.kind, look: 'stray' + s.i, x: s.from.x, y: s.from.y, z: s.from.z, yaw: s.from.a});
      const speed = s.kind === 'dog' ? 1.05 : .7, m = Math.min(s.length, at * speed), t = s.length ? m / s.length : 1, x = s.from.x + (s.to.x - s.from.x) * t, z = s.from.z + (s.to.z - s.from.z) * t, walks = m < s.length, yaw = walks ? Math.atan2(s.to.x - s.from.x, s.to.z - s.from.z) : s.to.a;
      s.a.pos.set(x, ctx.world.height(x, z, s.from.y + (s.to.y - s.from.y) * t + .5) ?? s.to.y, z); s.a.speed = walks ? speed : 0;
      s.a.yaw += Math.atan2(Math.sin(yaw - s.a.yaw), Math.cos(yaw - s.a.yaw)) * .06;
      s.a.play(walks ? 'walk' : s.does === 'scratch' || s.does === 'bark' ? (at % 17 < 4 ? s.does : 'sit') : s.does);
    }
  };
}
