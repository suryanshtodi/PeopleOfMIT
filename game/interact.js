// Finds what the player can use right now and runs the parts every client shares: seats, cycles and buggies.
import {isSeat, spots, shops} from '../shared/seats.mjs';
import {BOARD_REACH, BUGGY_COUNT, BUGGY_SEATS, sampleBuggy} from '../shared/buggy.mjs';

const REACH = {seat: 1.9, bed: 1.9, desk: 1.9, cycle: 2.8, shop: 2.9, door: 2.4, info: 2.4, board: 2.4, view: 3, cricket: 3.5};
const VERBS = {seat: 'Sit down', bed: 'Lie down', desk: 'Sit at the desk', cycle: 'Take a cycle', shop: 'Order', door: 'Look at the entrance', info: 'Ask at the desk', board: 'Read the notice board', view: 'Look around', cricket: 'Play cricket'};
const buggyNames = Array.from({length: BUGGY_COUNT}, (_, i) => ({id: 'buggy-' + i, kind: 'buggy', buggy: i, x: 0, y: 0, z: 0, label: 'Campus buggy ' + (i + 1)}));
const stand = {id: 'stand', kind: 'stand', label: 'Stand up'}, dismount = {id: 'dismount', kind: 'dismount', label: 'Leave the cycle'}, alight = {id: 'alight', kind: 'alight', label: 'Get off'};

export function createInteract({bus, net, input, player, clock}) {
  let current = null, prompt = '', wait = 0;
  const extra = new Map(), taken = new Set();

  const api = {
    get spot() { return current; }, get prompt() { return prompt; },
    /** While a mission runs only the spots it accepts can be used: (spot) => boolean, or null for all. */
    only: null,
    /** Text of a prompt for a spot; a spot's own `verb` wins. */
    promptFor: spot => spot.verb ?? (spot.kind === 'buggy' ? 'Board the buggy' : spot.kind === 'stand' || spot.kind === 'dismount' || spot.kind === 'alight' ? spot.label : VERBS[spot.kind] ?? 'Use'),
    /** Temporary spots of missions and games: {id, kind, x, y, z, reach?, verb?, label?, around?}. The object may move; `around`: usable in any direction. */
    add(spot) { extra.set(spot.id, spot); return spot; },
    remove(id) { extra.delete(id); wait = 0; },
    get: id => extra.get(id) ?? spots.get(id),
    /** Use a spot as if the player had pressed the key; defaults to the current one. */
    use(spot = current) {
      if (!spot) return;
      // A listener that takes over sets event.handled = true, and the default below does not run.
      const event = bus.emit('spot:use', {spot, handled: false});
      if (!event.handled) fallback(spot);
    },
    update
  };

  function fallback(spot) {
    if (spot.kind === 'stand') player.stand();
    else if (spot.kind === 'dismount') player.dismount();
    else if (spot.kind === 'alight') player.alight();
    else if (spot.kind === 'cycle') player.mount(spot.id);
    else if (spot.kind === 'buggy') board(spot.buggy);
    else if (isSeat(spot)) player.sit(spot.id);
  }
  async function board(buggy) {
    if (!await player.board(buggy) || player.mode !== 'ride') bus.emit('toast', {text: 'That buggy has just left or is full.', kind: 'info'});
  }

  function best() {
    if (player.mode === 'sit') return stand;
    if (player.mode === 'ride') return sampleBuggy(player.buggyId, clock.now() / 1000).stopped ? alight : null;
    if (player.air) return null;
    const {x, y, z} = player.pos, fx = Math.sin(player.heading), fz = Math.cos(player.heading);
    let found = null, score = Infinity;
    const consider = (s, d, reach, bonus = 0) => {
      if (d > reach || Math.abs(s.y - y) > 1.9) return;
      // Near and in view wins. Directly underfoot the direction says nothing.
      const facing = d < .5 || s.around ? 1 : ((s.x - x) * fx + (s.z - z) * fz) / d;
      const value = d / reach + (1 - facing) * .55 - bonus - (s === current ? .12 : 0);
      if (value < score && (facing > -.35 || d < 1)) { score = value; found = s; }
    };
    for (const s of extra.values()) consider(s, Math.hypot(s.x - x, s.z - z), s.reach ?? 2.4, .5);
    if (player.mode === 'walk') {
      taken.clear();
      for (const p of net.players.values()) if (p.spot) taken.add(p.spot);
      spots.near(x, y, z, 3.6, (s, d) => { if (!taken.has(s.id) && s.kind in REACH) consider(s, d, s.reach ?? REACH[s.kind], isSeat(s) ? 0 : .2); });
      for (const s of shops) if (!spots.get(s.id)) consider(s, Math.hypot(s.x - x, s.z - z), REACH.shop, .2);
      for (const s of buggyNames) {
        const b = sampleBuggy(s.buggy, clock.now() / 1000), d = Math.hypot(b.x - x, b.z - z);
        if (d > BOARD_REACH || !b.stopped) continue;
        let riders = 0;
        for (const p of net.players.values()) if (p.mode === 'ride' && p.buggyId === s.buggy) riders++;
        if (riders < BUGGY_SEATS) { Object.assign(s, {x: b.x, y: b.y, z: b.z}); consider(s, Math.max(0, d - 2), 4.5, .3); }
      }
    }
    return found ?? (player.mode === 'cycle' && player.speed < 1.5 ? dismount : null);
  }

  function update(dt) {
    if ((wait -= dt) <= 0) {
      wait = .1;
      const found = net.ready() && !player.holds.size ? best() : null, next = found && (!api.only || api.only(found)) ? found : null, text = next ? api.promptFor(next) : '';
      if (next !== current || text !== prompt) {
        current = next; prompt = text;
        bus.emit('spot:near', {spot: current, prompt, key: input.label('use')});
      }
    }
    if (input.pressed('use')) {
      if (current) api.use();
      else if (player.mode === 'cycle') player.dismount();
    }
  }
  return api;
}
