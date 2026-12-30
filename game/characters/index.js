// People and animals of the campus: players, mission actors, the avatar of the wardrobe and the crowd.
import * as T from 'three';
import {passenger} from '../../shared/buggy.mjs';
import {bytes, createPeople, readGlb, picture, url} from './people.js';
import {Figure} from './figure.js';
import {B, Skeleton, loadClips} from './rig.js';
import {GESTURES} from './gestures.js';
import {createCrowd} from './crowd.js';
import {createStrays} from './strays.js';
import {looks, encode, decode, random, chosen, face, hash, SHIRTS} from './looks.js';
import {emotes, emoteClip} from './emotes.js';
import {Animal, animals} from './animals.js';

const UMBRELLAS = [[.012, .012, .014], [.30, .02, .03], [.02, .05, .16], [.02, .16, .10], [.42, .20, .02], [.16, .04, .20]];

export async function create(ctx) {
  const people = createPeople(ctx), zoo = animals(people), kit = {skeletons: {}, clips: {}}, store = new Map();
  const once = (key, make) => { if (!store.has(key)) store.set(key, make()); return store.get(key); };
  const body = sex => once('body-' + sex, async () => {
    const half = ctx.gfx?.tier === 'low', skin = part => picture(`skin-${sex}-${part}.webp`, {half});
    const [glb, map, fine, mask, limbs] = await Promise.all([readGlb(`body-${sex}.glb`), skin('head'), skin('fine'), skin('mask'), skin('limbs')]);
    kit.skeletons[sex] = new Skeleton(glb.extras);
    return {head: people.addPart(glb.parts.head, 'skin', 'skin', {face: true, map, fine, mask, tex: [1, glb.extras.eye[0][1], 0, 1], defines: {P_FACE: 1}, side: T.DoubleSide}), limbs: people.addPart(glb.parts.limbs, 'skin', 'skin', {map: limbs, defines: {P_LIMBS: 1}}), solid: people.addPart(glb.parts.proxy, 'skin', 'skin', {map: limbs})};
  });
  const small = () => ['low', 'medium'].includes(ctx.gfx?.tier);
  const garment = (name, slot, denim) => once(name, async () => {
    const [glb, map] = await Promise.all([readGlb(name + '.glb'), picture(name + (small() ? '.512' : '') + '.webp')]), p = Object.values(glb.parts)[0];
    return {...people.addPart(p, 'cloth', slot, {map, tex: [glb.extras.metres, 1.27, denim ? 1 : 0, 1], defines: {...denim && {P_DENIM: 1}, ...slot === 'bottom' && {P_TUCK: 1}}, side: T.DoubleSide}), covers: glb.extras.covers ?? [], sole: glb.extras.sole ?? 0, hem: glb.extras.hem ?? 0};
  });

  const mane = (name, wrap) => once(name, async () => {
    if (wrap) return people.addPart(Object.values((await readGlb(name + '.glb')).parts)[0], 'cloth', 'wrap', {tex: [.5, 0, 0, 0], side: T.DoubleSide});
    const [glb, map] = await Promise.all([readGlb(name + '.glb'), once('hair.webp', () => picture('hair.webp'))]); return people.addPart(Object.values(glb.parts)[0], 'hair', 'hair', {map, cutout: true, defines: {P_HAIR: 1}, tex: glb.extras.part ?? [0, 0, 0, 0], side: T.DoubleSide}); });
  /** Clothes and colours of a look; resolves when every part is loaded. */
  function outfit(code) {
    return once('look-' + code, async () => {
      const k = decode(code), sex = k.body, get = g => chosen(k, g), top = get('top'), bottom = get('bottom'), hair = get('hair'), shoes = get('shoes');
      const [b, t, l, f, h] = await Promise.all([body(sex), garment(`${sex}-${top.part[sex] ?? top.part}`, 'top'), garment(`${sex}-${bottom.part}`, 'bottom', bottom.part === 'jeans' || bottom.part === 'slim'), garment(`${sex}-${shoes.part}`, 'shoes'), hair.part ? mane(`${sex}-hair-${hair.part}`, hair.wrap) : null]);
      const specs = get('glasses').part, frames = specs && await glasses(sex);
      await Promise.all([b.head, b.limbs, b.solid, t, l, f, h, frames?.[specs]].map(p => p?.ready));
      let hide = 0;
      for (const p of [t, l, f]) for (const c of p.covers) hide |= 1 << c;
      return {sex, k, wear: [[b.head, 0, 0, 0], [b.limbs, 0, 0, 0], [t, 0, 1, 0], [l, 0, 1, 1], [f, 0, 1, 0], ...h ? [[h, 0, 0, 0]] : [], ...specs ? [[frames[specs], 0, 0, 0]] : []], hide, solid: b.solid, sole: f.sole, hem: t.hem, shoes: get('shoecolour').rgb, scale: get('height').h * (sex === 'f' ? 1 : 1), build: get('build').b, skin: get('skin').rgb, beard: sex === 'm' ? get('beard').d : 0,
        hair: get('haircolour').rgb, scalp: hair.scalp ?? .75, top: get('topcolour').rgb, pattern: get('pattern'), second: get('secondcolour').rgb, bottom: get('bottomcolour').rgb, face: face(k.face, sex)};
    });
  }

  /** Where a closed hand is in the rest pose of a body: x out of the palm (left: out of the back), y to the thumb, z along the fingers. */
  function palm(sex, L) {
    const S = L ? 'L' : 'R', at = b => new T.Vector3().fromArray(kit.skeletons[sex].rest, B[b + S] * 3), hand = at('hand'), index = at('index1'), pinky = at('pinky1'), f = at('middle1').sub(hand).normalize(), u = index.clone().sub(pinky), o = index.add(pinky).multiplyScalar(.5).lerp(hand, .18);
    u.addScaledVector(f, -u.dot(f)).normalize();
    const p = u.clone().cross(f);
    return new T.Matrix4().makeBasis(p, u, f).setPosition(o.addScaledVector(p, L ? -.048 : .012));
  }
  const chest = sex => { const r = kit.skeletons[sex].rest, i = B.spine3 * 3; return new T.Matrix4().makeTranslation(-.175, r[i + 1] - .19, r[i + 2] + .235); };
  /** Things to carry, by name, for one body. */
  const items = sex => once('items-' + sex, async () => { const [glb] = await Promise.all([once('items', () => readGlb('items.glb')), body(sex)]), place = palm(sex); return Object.fromEntries([...Object.entries(glb.parts), ['stickL', glb.parts.stick]].map(([n, p]) => [n, people.addPart(p, 'item', 'item', {defines: {P_ITEM: 1}, place: n === 'parcels' ? chest(sex) : n === 'stickL' ? palm(sex, true) : place, bone: n === 'parcels' ? B.spine3 : n === 'stickL' ? B.handL : B.handR, side: n === 'umbrella' ? T.DoubleSide : T.FrontSide})])); });
  const glasses = sex => once('glasses-' + sex, async () => { const glb = await readGlb(sex + '-glasses.glb'); return Object.fromEntries(Object.entries(glb.parts).map(([n, p]) => [n, people.addPart(p, 'item', 'item', {defines: {P_ITEM: 1}, bone: B.head})])); });
  const covered = (x, y, z) => ctx.world.raySolid(x, y + 2.1, z, x, y + 26, z) < 1;

  /** A person in the scene: slot, figure and clothes. */
  class Avatar {
    constructor(seed) { this.slot = people.add(); this.figure = new Figure(kit, (hash(seed) % 1000) / 1000); this.look = ''; this.ready = null; this.wet = 0; this.beat = hash(seed) % 4; this.skipped = 0; this.s = {x: 0, y: 0, z: 0, yaw: 0, speed: 0, vy: 0, air: false, mode: 'walk', scale: 1, sole: 0, ground: (x, z, y) => ctx.world.height(x, z, y)}; }
    async wear(code) {
      if (code === this.look) return;
      this.look = code;
      const o = await outfit(code).catch(error => { console.warn('Look ' + code + ': ' + error.message); return null; });
      if (!o || this.look !== code || !this.slot) return;
      this.ready = o; this.figure.wear(o.sex); this.s.scale = o.scale; this.s.sole = o.sole; this.s.build = o.build[0];
      const d = this.slot.d;
      this.slot.wear = o.wear; this.slot.solid = o.solid; this.item = '';
      d[6] = o.hide; d[7] = this.figure.seed;
      d.set([...o.build, 0, ...o.skin, o.beard, ...o.hair, o.scalp, ...o.top, o.pattern.p, ...o.second, o.pattern.s, ...o.bottom, 0, ...o.shoes, 0], 12);
      d.set(o.face, 40); d[54] = o.hem;
      d.set(UMBRELLAS[Math.floor(this.figure.seed * 997) % UMBRELLAS.length], 60);
    }
    /** What the right hand shows: 'cup', 'parcels:3', 'umbrella' … */
    hold(item) { if (item !== this.item && this.ready) this.take(item); }
    async take(item) {
      this.item = item;
      const o = this.ready, [name, n = 1] = item.split(':'), all = name && await items(o.sex), part = name === 'sticks' ? all.stick : all[name];
      if (this.item === item && this.ready === o && this.slot) this.slot.wear = part ? [...o.wear, [part, Number(n) - 1, 0, 0], ...name === 'sticks' ? [[all.stickL, 0, 0, 0]] : []] : o.wear;
    }
    /** Load, umbrella and phone; carry = 'cup' or 'parcels:3' from the game. */
    hands(carry, dt) {
      const s = this.s, rain = ctx.clock.weather.rain;
      if ((this.roofAt = (this.roofAt ?? this.figure.seed) - dt) < 0) { this.roofAt = 1; this.inside = rain > .1 && covered(s.x, s.y, s.z); }
      const umbrella = !carry && rain > .15 && !this.inside && s.mode !== 'ride' && s.mode !== 'drive' && s.mode !== 'cycle' && s.speed < 6.2 && !s.emote && !s.phone;
      const item = s.emote?.item ?? (carry ? String(carry) : umbrella ? 'umbrella' : s.phone ? 'phone' : '');
      s.load = item && !s.phone && !s.emote?.item ? item.split(':')[0] : null;
      this.dry = this.inside || item === 'umbrella' || s.mode === 'ride' || s.mode === 'drive';
      this.hold(item);
    }
    /** Writes this frame; far figures move at half or a third of the rate. */
    update(dt, frame) {
      const {slot, s, ready} = this;
      if (!slot || !ready) return;
      this.skipped += dt;
      const every = !slot.seen && !slot.casts ? 0 : slot.near < (slot.crowd ? 5 : 25) ? 1 : slot.near < 60 ? 2 : 4;
      const bones = slot.ownPose();
      if (!bones) return;
      if (this.figure.first || every && (frame + this.beat) % every === 0) { this.figure.update(Math.min(this.skipped, .2), s, bones, slot.near < 16 ? 0 : 1); this.skipped = 0; }
      const d = slot.d, f = this.figure, rain = ctx.clock.weather;
      d[0] = s.x; d[1] = s.y + s.sole * s.scale; d[2] = s.z; d[3] = s.scale; d[4] = Math.sin(s.yaw); d[5] = Math.cos(s.yaw);
      this.wet += ((rain.rain > .1 && !this.dry ? Math.min(1, rain.rain * 1.3) : 0) - this.wet) * Math.min(1, dt * (rain.rain > .1 ? .12 : .03));
      d[15] = this.wet;
      d[50] = f.face.blink; d[51] = f.face.smile; d[52] = f.face.open; d[53] = f.face.surprise; d[56] = f.eye.x; d[57] = f.eye.y; d[58] = this.wet;
    }
    place(x, y, z) { const s = this.s, p = this.slot; s.x = x; s.y = y; s.z = z; if (p) { p.x = x; p.y = y; p.z = z; } }
    remove() { this.slot?.remove(); this.slot = null; }
  }

  const players = new Map(), actors = new Set();
  const lookOf = info => info.look && info.look[0] === 'a' ? info.look : encode({...decode(random(hash(info.name ?? 'student'))), topcolour: SHIRTS[info.shirt] ?? '0', pattern: '0'});
  const drop = id => { players.get(id)?.remove(); players.delete(id); };
  ctx.bus.on('player:leave', ({player}) => drop(player.id));

  let showcase = null, stage = null, frame = 0;
  const everyone = [], WAVING = new Set(['wave', 'cheer', 'stumble']);
  /** The nearest other person in front, to look at. */
  function company(a, list) {
    let best = null, near = 3.6;
    for (const b of list) if (b !== a && b.slot?.on) { const d = Math.hypot(b.s.x - a.s.x, b.s.z - a.s.z); if (d < near && d > .3) { near = d; best = b; } }
    if (!best) return null;
    const aim = a.aim ??= {x: 0, y: 0, z: 0};
    if (best.figure?.body) return best.figure.world(B.head, best.s, aim, .1);
    aim.x = best.s.x; aim.y = best.s.y + .4; aim.z = best.s.z; return aim;
  }

  function actor({kind = 'person', look, x, y, z, yaw = 0, anim = 'idle'}) {
    const beast = kind === 'dog' || kind === 'cat', a = beast ? new Animal(ctx, people, zoo, kind, look ?? x + ':' + z) : new Avatar('actor' + x + z + actors.size), api = {pos: new T.Vector3(x, y, z), yaw, speed: 0, kind, play(name) { if (name !== a.anim) { a.anim = name; a.animAt = 0; } }, carry(item) { a.load = item; }, remove() { a.remove(); actors.delete(a); }};
    a.anim = anim; a.animAt = 0; a.api = api; a.kind = kind;
    if (!beast) a.wear(look ?? random(hash(x + ':' + z)));
    actors.add(a);
    return api;
  }

  await Promise.all([body('m'), body('f'), loadClips(bytes(url('clips.bin')), kit.clips), outfit(encode({body: 'm', hair: '1'})), outfit(encode({body: 'f', hair: '4'})).catch(error => console.warn('Clothes: ' + error.message))]);
  loadClips(bytes(url('emotes.bin')), kit.clips).catch(error => console.warn('Emotes: ' + error.message));
  for (const name of Object.keys(GESTURES)) kit.clips[name] = kit.clips.idle;
  let crowd = null, strays = null, full = 1;
  createCrowd({ctx, people, kit, Avatar, random, covered, stage: () => showcase}).then(c => { crowd = c; c.level = full; strays = createStrays(ctx, actor, c.groups); }).catch(error => console.warn('Crowd: ' + error.message));

  const chars = {
    looks, encode, decode, random, emotes, actor, stats: people.stats,
    /** How full the campus is, 0 to 1. */
    get crowd() { return full; }, set crowd(v) { full = v; if (crowd) crowd.level = v; },
    get showcase() { return showcase; }, set showcase(v) { showcase = v; },
    head(id, out) { const a = players.get(id); if (!a?.figure.body || !a.slot?.on) { const p = ctx.net.players.get(id); return p && out.set(p.pos.x, p.pos.y + (p.mode === 'sit' || p.mode === 'ride' ? 1.05 : 1.85), p.pos.z); } return a.figure.world(B.head, a.s, out, .27); },
    update(dt) {
      frame++;
      const server = ctx.clock.now();
      for (const id of players.keys()) if (!ctx.net.players.has(id)) drop(id);
      for (const p of ctx.net.players.values()) {
        let a = players.get(p.id);
        if (!a) players.set(p.id, a = new Avatar(p.id));
        if (!a.slot) continue;
        a.wear(lookOf(p.info));
        const s = a.s, show = !p.self || ctx.cam.showsSelf, drives = p.mode === 'drive';
        if (drives) { const q = passenger({x: p.pos.x, y: p.pos.y, z: p.pos.z, yaw: p.yaw, pitch: 0}, 0); a.place(q.x, q.y, q.z); } else a.place(p.pos.x, p.pos.y, p.pos.z);
        s.yaw = p.yaw; s.speed = p.mode === 'sit' || p.mode === 'ride' || drives ? 0 : p.speed; s.vy = p.vy; s.air = p.air; s.mode = p.mode === 'ride' && p.buggySeat === 0 ? 'drive' : p.mode; s.steer = p.steer || 0; s.pedal = p.pedal; s.tilt = p.mode === 'cycle' ? p.tilt || 0 : 0; s.pitch = p.mode === 'ride' || p.mode === 'cycle' ? p.pitch || 0 : 0;
        a.slot.on = show && !!a.ready;
        s.emote = p.emote >= 0 && p.emoteEnd > server ? emoteClip(p.emote, p.emoteEnd - server, a) : null;
        const e = p.info.effect, item = e?.carry && (!e.useEnd || e.useEnd > server) ? e.carry : null;
        a.hands(item, dt);
      }
      crowd?.plan(dt); strays?.();
      for (const a of actors) {
        const {api, s} = a;
        a.animAt += dt;
        a.place(api.pos.x, api.pos.y, api.pos.z);
        s.yaw = api.yaw; s.speed = api.speed; s.mode = a.anim === 'sit' ? 'sit' : a.anim === 'drive' || a.anim === 'ride' ? a.anim : 'walk'; s.steer = api.steer || 0; s.pitch = api.pitch || 0;
        s.phone = a.anim === 'phone' ? 'call' : null; s.talk = a.anim === 'talk';
        s.emote = WAVING.has(a.anim) ? {name: a.anim, t: a.animAt, loop: a.anim !== 'stumble'} : a.anim in GESTURES ? {name: a.anim, t: a.animAt % (GESTURES[a.anim].length + (GESTURES[a.anim].loop ? 0 : 1)), loop: false, item: GESTURES[a.anim].item} : null;
        a.hands(a.load, dt);
        a.slot && (a.slot.on = !!a.ready);
      }
      if (showcase) {
        stage ??= new Avatar('stage');
        stage.wear(showcase.look || lookOf({name: 'you', shirt: 'navy'}));
        stage.place(showcase.x, showcase.y, showcase.z);
        stage.s.yaw = showcase.yaw; stage.s.emote = showcase.emote !== undefined && showcase.emote !== null ? emoteClip(showcase.emote, 0, stage) : null;
        stage.s.target = ctx.camera.position; stage.s.smile = .5;
        stage.slot.on = !!stage.ready;
      } else if (stage) { stage.remove(); stage = null; }
      people.sort();
      everyone.length = 0; for (const a of players.values()) everyone.push(a); for (const a of actors) everyone.push(a);
      const own = everyone.length; if (crowd) for (const a of crowd.close) everyone.push(a);
      for (let i = frame % 6; i < everyone.length; i += 6) { const a = everyone[i]; a.s.target = a.slot?.near < 25 ? company(a, everyone) : null; }
      for (let i = 0; i < own; i++) everyone[i].update(dt, frame);
      stage?.update(dt, frame); crowd?.update(dt, frame);
      people.draw();
    }
  };
  chars.debug = {people, players, actors, kit, outfit, get crowd() { return crowd; }, get stage() { return stage; }};
  return chars;
}
