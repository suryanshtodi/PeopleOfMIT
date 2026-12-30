// The avatar on show in the real campus: behind the sign-in card and in the wardrobe.
import {clamp, turn} from './kit.js';

const SHOTS = {body: [4.3, .92, 1.12, 2.1], top: [2.5, 1.3, 1.36, 1.15], face: [1.5, 1.6, 1.62, .58], feet: [2.2, .42, .8, .8]};   // distance, height looked at, camera height, metres that must fit
const PLAZA = {x: 1.5, z: 3.5, yaw: 2.35};                                                                         // on the plaza floor, brick arcade behind

export function createStage(ui) {
  const {ctx} = ui, {camera, settings} = ctx, at = {...PLAZA, y: .6};
  let on = false, early = false, shot = 'body', spin = 0, spinTo = 0, dist = 4.3, aim = 1, high = 1.1, side = 0, sideTo = 0, lift = 0, liftTo = 0, intro = 0, drag = null, look = '', lens = 36, share = 1, tall = 1, watch = null;

  const stage = {
    get on() { return on; },
    /** Opened by the loading screen, not by a card: nobody else gives the camera back. */
    get early() { return early; },
    /** where: {x, z, yaw} the avatar stands and looks; without it the plaza. sideways/up: where the free part of the screen is, -1 to 1. */
    open({where, sideways = 0, up = 0, fly = false} = {}) {
      Object.assign(at, where ?? PLAZA);
      at.y = where?.y ?? ctx.world.height(at.x, at.z, 1.2) ?? .6;
      on = true; early = false; shot = 'body'; spin = spinTo = 0;
      sideTo = side = sideways; liftTo = lift = up;
      [dist, aim, high] = SHOTS.body;
      intro = fly && !settings.values.reducedMotion ? 1 : 0;
      stage.wear(look);
    },
    /** The free part of the screen beside (wide) or above (upright) a card: the avatar stands in its middle. top() is the height already taken above it. */
    beside(el, top = () => 0) {
      watch?.disconnect();
      watch = new ResizeObserver(() => {
        if (!el.isConnected || !el.offsetHeight) return;
        const wide = innerWidth > innerHeight, from = top() / innerHeight, to = 1 - el.offsetHeight / innerHeight, free = clamp(to - from, .16, 1);
        sideTo = wide ? clamp((el.offsetLeft + el.offsetWidth) / innerWidth, 0, .7) : 0; liftTo = wide ? 0 : 1 - from - to; share = wide ? 1 : free;
      });
      watch.observe(el); watch.observe(document.documentElement);
    },
    shot(name) { shot = SHOTS[name] ? name : 'body'; },
    wear(code, emote) {
      look = code;
      if (ctx.chars?.decode && code) { const p = ctx.chars.decode(code), size = ctx.chars.looks.find(g => g.id === 'height')?.options.find(o => o.id === p.height)?.h ?? 1; tall = size * (p.body === 'f' ? .94 : 1); }
      if (ctx.chars && on) ctx.chars.showcase = {look, x: at.x, y: at.y, z: at.z, yaw: at.yaw + spin, emote};
    },
    turn(a) { spinTo += a; },
    close() { on = false; watch?.disconnect(); watch = null; share = 1; if (ctx.chars) ctx.chars.showcase = null; },
    /** Dragging beside the card turns the avatar. */
    grab(el) {
      el.addEventListener('pointerdown', e => { if (e.target !== el) return; drag = {id: e.pointerId, x: e.clientX}; try { el.setPointerCapture(e.pointerId); } catch { /* gone */ } });
      el.addEventListener('pointermove', e => { if (drag?.id !== e.pointerId) return; spinTo += (e.clientX - drag.x) * .011; drag.x = e.clientX; });
      for (const end of ['pointerup', 'pointercancel']) el.addEventListener(end, () => { drag = null; });
    },
    update(dt, now) {
      if (!on) return;
      const k = 1 - Math.exp(-dt * 5), still = settings.values.reducedMotion, [d, a, h, fit] = SHOTS[shot];
      dist += (Math.max(d, fit / (.65 * share)) - dist) * k; aim += (a * tall - aim) * k; high += (h * tall - high) * k;
      side += (sideTo - side) * k; lift += (liftTo - lift) * k;
      spin += (spinTo - spin) * (1 - Math.exp(-dt * 10));
      const show = ctx.chars?.showcase;
      if (show) show.yaw = at.yaw + spin;
      intro = Math.max(0, intro - dt / 6.5);
      const e = intro * intro * (3 - 2 * intro), sway = still ? 0 : Math.sin(now / 5200) * .055, angle = at.yaw + sway + e * 1.15, r = dist + e * 21, y = at.y + high + e * 7.5 + (still ? 0 : Math.sin(now / 3900) * .012);
      lens = 36 + e * 16;
      const x = at.x + Math.sin(angle) * r, z = at.z + Math.cos(angle) * r, half = Math.tan(lens * Math.PI / 360);
      // Turning the camera a little moves the avatar to the free side of the picture.
      const back = Math.atan2(at.x - x, at.z - z) + Math.atan(side * half * camera.aspect), pitch = Math.atan2(at.y + aim - y, r) - Math.atan(lift * half);
      camera.position.set(x, y, z);
      camera.up.set(0, 1, 0);
      camera.lookAt(x + Math.sin(back) * Math.cos(pitch), y + Math.sin(pitch), z + Math.cos(back) * Math.cos(pitch));
      if (Math.abs(camera.fov - lens) > .01) { camera.fov = lens; camera.updateProjectionMatrix(); }
    },
    /** Open ground near the player with a clear line to the camera, for the wardrobe during the game. */
    near() {
      const p = ctx.player.pos, world = ctx.world, from = ctx.cam.yaw;
      for (const off of [0, .5, -.5, 1, -1, 1.6, -1.6, 2.2, -2.2, Math.PI]) {
        const a = turn(from + off), sx = Math.sin(a), sz = Math.cos(a), x = p.x + sx * 5.6, z = p.z + sz * 5.6, y = world.height(x, z, p.y + .3);
        if (y === null || Math.abs(y - p.y) > .7 || world.raySolid(p.x + sx * .6, p.y + 1.3, p.z + sz * .6, x + sx, y + 1.3, z + sz) < 1) continue;
        return {x, y, z, yaw: a + Math.PI};
      }
      return {x: p.x + Math.sin(from) * 5.6, z: p.z + Math.cos(from) * 5.6, yaw: from + Math.PI};
    }
  };
  // The free camera of the start screen. During the game the interface overrides the camera after it moved.
  ctx.title = {update: (dt, now) => { if (!on) { stage.open(); early = true; } stage.update(dt, now); }};
  return stage;
}
export const freeSide = ui => ui.w > ui.h ? {sideways: clamp(28 * ui.rem / ui.w, .2, .46), up: 0} : {sideways: 0, up: .42};
