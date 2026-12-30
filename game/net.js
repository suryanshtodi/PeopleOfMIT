// Session, room socket and the list of players. The server decides; this module only asks, listens and smooths.
import * as T from 'three';
import {passenger, sampleBuggy} from '../shared/buggy.mjs';
import {campus} from '../shared/physics.mjs';
import {LINES} from '../shared/lines.mjs';
import {itemById} from '../shared/menus.mjs';
import {PROTOCOL} from '../shared/room.mjs';

const SIGN_IN = 'mitgame.signin', FIELDS = ['t', 'x', 'y', 'z', 'yaw', 'vx', 'vy', 'vz', 'air', 'mode', 'spot', 'buggyId', 'buggySeat', 'emote', 'emoteEnd', 'transfer', 'seq', 'actionAck', 'grace', 'rush', 'steer', 'run', 'say', 'sayEnd', 'trail'];
const POSITION = new Set(['/intent', '/confirm', '/mission']);
const turn = (a, b, k) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * k;
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

export function createNet({bus, clock}) {
  const players = new Map(), query = new URLSearchParams(location.search), hosted = 'hosted' in document.body.dataset;
  let token = '', url = '', ticket = '', socket = null, retry = 0, retries = 0, seq = 0, actionId = 0, credit = 3, creditAt = 0, lastSent = 0;
  let proof = '', proofAt = -1e9, beat = 0, left = false, jitter = 40, lastArrival = 0;
  const outbox = [];                                 // actions wait here until a message can carry them

  // An invite link carries its pass after the #, which browsers never send to a server.
  const pass = new URLSearchParams(location.hash.slice(1)).get('pass') ?? '';
  if (pass) history.replaceState(null, '', location.pathname + location.search);

  const net = {
    hosted, players, id: 0, name: '', room: '', epoch: '', owner: false, account: null, me: null,
    /** offline, connecting, online, lost (trying again) or ended (sign in again). */
    status: 'offline', interval: 100, onSelf: null,
    /** What the servers in use know already; older ones leave a part out. */
    can: {missions: false, say: false, records: false, menus: false},

    /** What the sign-in screen has to ask for: 'demo' (local test accounts), 'invite' (private link) or 'college'. */
    access() {
      const demo = !hosted && query.get('demo');
      let saved = {};
      try { saved = JSON.parse(localStorage.getItem(SIGN_IN)) ?? {}; } catch { /* first visit */ }
      return {kind: demo ? 'demo' : hosted ? 'invite' : 'college', demo: demo === '1' || demo === '' ? 'demo' : demo, pass, saved};
    },
    /** {open, online} of the server, or null when it cannot be reached. */
    async info() { try { return await (await fetch('/status', {cache: 'no-store', signal: AbortSignal.timeout(6000)})).json(); } catch { return null; } },

    /**
     * Sign in and enter a room. payload: {demo: 'demo' | 1..16}, {pass, adult: true, fullName, shirt, look}
     * or {collegeId, fullName, course, branch, shirt, look}. Resolves when the first room state arrived; rejects with a readable message.
     */
    async join(payload) {
      left = false;
      setStatus('connecting');
      try {
        const {demo, ...body} = payload;
        const joined = await request('/join' + (demo ? '?account=' + encodeURIComponent(demo) : ''), body, 12000);
        token = joined.token; url = joined.realtimeUrl || ''; ticket = joined.realtimeToken || '';
        Object.assign(net, {id: joined.id, name: joined.name, room: joined.room, owner: joined.owner === true});
        for (const part of ['records', 'menus']) net.can[part] = !!joined.can?.includes(part);
        if (!demo) try { const {pass: secret, ...keep} = body; localStorage.setItem(SIGN_IN, JSON.stringify(keep)); } catch { /* optional */ }
      } catch (error) { setStatus('offline'); throw error; }
      const first = new Promise((resolve, reject) => {
        const timer = setTimeout(() => { off(); reject(Error('The room did not answer. Try again.')); }, 15000);
        const off = bus.on('room', () => { clearTimeout(timer); off(); resolve(); });
      });
      connect();
      clearInterval(beat);
      beat = setInterval(heartbeat, 60000);
      net.post('/account').catch(() => {});
      await first;
      return net.me;
    },
    async leave() {
      left = true;
      clearInterval(beat); clearTimeout(retry);
      const old = token;
      token = '';
      socket?.close();
      if (old) await fetch('/leave', {method: 'POST', headers: {'x-plaza': '1', authorization: old}, keepalive: true}).catch(() => {});
      players.clear();
      net.me = null;
      setStatus('offline');
    },
    /** Any account operation: post('/account', {type: 'friend', target}). Rejects with the server's message. */
    async post(path, body = {}) {
      if (!token) throw Error('Sign in first');
      // The end of a run, or the counter just reached, has to be in the proof: an earlier one will not do.
      if (path === '/mission' && body.type === 'finish' || /^\/(intent|confirm)$/.test(path) && performance.now() - proofAt > 1000) proofAt = -1e9;
      if (url && POSITION.has(path) && !(path === '/mission' && body.type !== 'finish')) await freshProof();
      const result = await request(path, body, 8000, {authorization: token, ...proof && performance.now() - proofAt < 9000 ? {'x-plaza-position': proof} : {}});
      if (result.realtimeToken) adopt(result.realtimeToken, result.realtimeRoom);
      // Things that left the menus stay in the stored account but are not shown.
      for (const id in result.inventory) if (!itemById(id)) delete result.inventory[id];
      if (path === '/account' || path === '/confirm') if (result.id === net.id) { net.account = result; bus.emit('account', {account: result}); }
      return result;
    },

    /**
     * Ask the server for an action: sit:<spot id>, stand, mount:<spot id>, dismount, board:<buggy>, alight, stop:<stop id>.
     * Resolves true when the server has answered; read net.me to see what changed.
     */
    act(action) {
      const id = ++actionId;
      return new Promise(resolve => {
        outbox.push({id, action, resolve});
        setTimeout(() => finish(id, false), 2500);
        bus.emit('net:flush');
      });
    },
    /** 0 to 15 play once, 16 to 31 loop until the player moves. */
    emote(index) { outbox.push({emote: index}); bus.emit('net:flush'); },
    /** Quick message by its index in shared/lines.mjs, at most one every three seconds. */
    say(index) { if (net.can.say && LINES[index]) { outbox.push({say: index}); bus.emit('net:flush'); } },
    get acting() { return outbox.some(o => o.action); },
    get urgent() { return outbox.some(o => !o.sent); },

    /** Test tools of the owner pass (hosted) and of demo accounts on a server that only this computer can reach. */
    tools: {
      /** destination: a place id or {x, z}. */
      visit: destination => net.post('/owner', {type: 'visit', destination}),
      kit: () => net.post('/owner', {type: 'kit'}),
      recover: () => net.post('/owner', {type: 'recover'}),
      solo: () => net.post('/party', {type: 'solo'})
    },
    move: room => net.post('/party', {type: 'move', room}),

    ready: () => socket?.readyState === WebSocket.OPEN && net.me !== null,
    /** May a message go out now? urgent: the player started, stopped or did something. */
    due(urgent) {
      const now = performance.now(), wait = now - lastSent;
      credit = Math.min(3, credit + (now - creditAt) / (url ? 290 : 60));
      creditAt = now;
      return net.ready() && credit >= 1 && (wait >= net.interval || urgent && wait >= (url ? 70 : 25));
    },
    /** Sends runs of ticks plus whatever waits in the outbox. Returns the sequence number. */
    send(runs) {
      const now = performance.now(), frame = {type: 'input', seq: ++seq, stamp: Math.round(now), runs};
      const next = outbox.find(o => o.action && !o.sent), emote = outbox.findIndex(o => 'emote' in o), line = outbox.findIndex(o => 'say' in o);
      if (next) { frame.action = next.action; frame.actionId = next.id; next.sent = true; }
      if (emote >= 0) frame.emote = outbox.splice(emote, 1)[0].emote;
      if (line >= 0 && emote < 0) frame.say = outbox.splice(line, 1)[0].say;
      socket.send(JSON.stringify(frame));
      credit--; lastSent = now;
      return seq;
    },

    /** Moves every remote player to its place for this frame. */
    update(dt) {
      if (net.ready() && performance.now() - lastSent > 25000) net.send([]);        // keeps idle connections open
      const now = clock.now(), at = now - delay();
      for (const p of players.values()) if (!p.self) smooth(p, now, at, dt);
    }
  };

  function setStatus(status, reason = '') {
    if (net.status === status) return;
    net.status = status;
    bus.emit('net', {status, reason});
  }
  async function request(path, body, timeout, headers = {}) {
    let response;
    try {
      response = await fetch(path, {method: 'POST', headers: {'content-type': 'application/json', 'x-plaza': '1', ...headers}, body: JSON.stringify(body), signal: AbortSignal.timeout(timeout)});
    } catch { throw Error('The game server cannot be reached. Check your connection.'); }
    const data = await response.json().catch(() => ({}));
    if (response.ok) return data;
    if (response.status === 401 && token) end('Your session ended. Sign in again.');
    throw Object.assign(Error(data.error || 'That did not work. Try again.'), {status: response.status});
  }
  function adopt(next, room) {
    ticket = next;
    if (room && room !== net.room) { net.room = room; reopen(); } else if (socket?.readyState === WebSocket.OPEN && url) socket.send(JSON.stringify({type: 'refresh', token: ticket}));
  }
  async function heartbeat() {
    try {
      const data = await request('/session-heartbeat', {}, 8000, {authorization: token});
      if (data.token) adopt(data.token, data.room);
    } catch { /* the socket notices a lost connection by itself */ }
  }
  function end(reason) {
    token = '';
    clearInterval(beat); clearTimeout(retry);
    socket?.close();
    setStatus('ended', reason);
  }
  async function freshProof() {
    if (performance.now() - proofAt < 6000 || !net.ready()) return;
    const before = proofAt;
    socket.send(JSON.stringify({type: 'proof'}));
    for (let i = 0; i < 20 && proofAt === before; i++) await wait(75);
  }
  function finish(id, done) {
    const i = outbox.findIndex(o => o.id === id);
    if (i >= 0) outbox.splice(i, 1)[0].resolve(done);
  }

  function reopen() { const old = socket; socket = null; old?.close(); connect(); }
  function connect() {
    clearTimeout(retry);
    const to = new URL(url || '/realtime', location.href);
    to.protocol = to.protocol === 'http:' || to.protocol === 'ws:' ? 'ws:' : 'wss:';
    if (url) to.searchParams.set('room', net.room);
    const ws = socket = new WebSocket(to);
    ws.onopen = () => ws.send(JSON.stringify({type: 'join', token: ticket || token, v: PROTOCOL}));
    ws.onmessage = event => {
      if (ws !== socket) return;
      let message;
      try { message = JSON.parse(event.data); } catch { return; }
      if (message.type === 'state') receive(message);
      else if (message.type === 'proof') { proof = message.positionProof; proofAt = performance.now(); }
      else if (message.type === 'room-move') { ticket = message.token || ticket; net.room = message.room || net.room; reopen(); }
    };
    ws.onclose = event => {
      if (ws !== socket) return;
      socket = null;
      for (const o of [...outbox]) if (o.id) finish(o.id, false);
      if (left || !token) return;
      if (event.code === 4001) return end('This account was opened somewhere else.');
      if (event.code === 4003) return end(event.reason === 'Room full' ? 'That room is full.' : 'Your session ended. Sign in again.');
      setStatus('lost');
      retry = setTimeout(async () => {
        try {
          if (url) { const data = await request('/realtime-token', {}, 8000, {authorization: token}); ticket = data.token; net.room = data.room; }
          if (token) connect();
        } catch { if (token) { retries++; retry = setTimeout(reopen, 3000); } }
      }, Math.min(8000, 400 * 2 ** retries++));
    };
  }

  function receive(state) {
    clock.sync(state.time);
    if (state.interval) net.interval = state.interval;
    if (!state.partial) {
      net.room = state.room; net.epoch = state.epoch;
      for (const part of ['missions', 'say']) net.can[part] = !!state.can?.includes(part);
      const present = new Set(state.players.map(p => p.id));
      for (const [id, p] of players) if (!present.has(id)) { players.delete(id); bus.emit('player:leave', {player: p}); }
    }
    for (const row of state.players) merge(row, !state.partial);
    if (state.partial) return;
    const first = net.status !== 'online';
    if (first) { retries = 0; setStatus('online'); }
    bus.emit('room', {room: net.room, players: players.size, first});
  }
  function merge(row, full) {
    let p = players.get(row.id);
    const fresh = !p;
    if (fresh) {
      if (!full) return;
      const self = row.id === net.id;
      p = {id: row.id, self, info: {}, pos: new T.Vector3(row.x, row.y, row.z), yaw: row.yaw, speed: 0, vy: 0, air: false, mode: row.mode, spot: '',
        buggyId: -1, buggySeat: -1, emote: 0, emoteEnd: 0, say: -1, sayEnd: 0, steer: 0, transfer: row.transfer, samples: []};
      players.set(p.id, p);
      if (self) net.me = p;
    }
    if (full) for (const [key, value] of Object.entries(row)) if (!FIELDS.includes(key)) p.info[key] = value;
    p.emote = row.emote; p.emoteEnd = row.emoteEnd;
    if (row.sayEnd > p.sayEnd) { p.say = row.say; p.sayEnd = row.sayEnd; if (p.sayEnd > clock.now() && LINES[p.say]) bus.emit('say', {player: p, index: p.say, text: LINES[p.say].text}); }
    if (p.self) {
      for (const o of outbox.filter(o => o.sent && o.id <= row.actionAck)) finish(o.id, true);
      net.onSelf?.(row, full);
    } else store(p, row);
    if (fresh) bus.emit('player:join', {player: p});
    else if (full) bus.emit('player:info', {player: p});
  }

  // Remote players are shown slightly in the past, between two known positions.
  const delay = () => net.interval * 1.1 + Math.min(260, 45 + jitter * 1.5);
  function store(p, row) {
    const list = p.samples, end = list.at(-1);
    if (end && row.transfer !== p.transfer) list.length = 0;
    p.transfer = row.transfer;
    const now = performance.now();
    if (row.trail?.length) { jitter += (Math.abs(now - lastArrival - net.interval) * (now - lastArrival < 1500) - jitter) * .06; lastArrival = now; }
    const world = campus();
    for (const [ago, x, y, z] of row.trail ?? []) add({t: row.t - ago, x, y, z, air: y > world.support(x, z, y) + .04});
    add({t: row.t, x: row.x, y: row.y, z: row.z, yaw: row.yaw, air: row.air});
    list.last = row;
    if (list.length > 60) list.splice(0, list.length - 60);
    function add(s) {
      const prev = list.at(-1);
      if (prev && s.t <= prev.t) {
        if (s.yaw === undefined) return;
        s.t = prev.t + 1;                            // same moment, newer facts
      }
      if (s.yaw === undefined) s.yaw = prev && Math.hypot(s.x - prev.x, s.z - prev.z) > .04 ? Math.atan2(s.x - prev.x, s.z - prev.z) : prev?.yaw ?? row.yaw;
      list.push(s);
    }
  }
  function smooth(p, now, at, dt) {
    const list = p.samples, row = list.last;
    if (!row) return;
    p.spot = row.spot; p.buggyId = row.buggyId; p.buggySeat = row.buggySeat;
    if (row.mode === 'ride') {
      const b = sampleBuggy(row.buggyId, now / 1000), seat = passenger(b, row.buggySeat);
      p.pos.set(seat.x, seat.y, seat.z);
      Object.assign(p, {mode: 'ride', yaw: seat.yaw, speed: b.speedMps, vy: 0, air: false});
      return;
    }
    let i = list.length - 1;
    while (i > 0 && list[i].t > at) i--;
    const a = list[i], b = list[i + 1];
    let x = a.x, y = a.y, z = a.z, speed = 0, vy = 0, yaw = a.yaw;
    if (b && at > a.t) {
      const k = (at - a.t) / (b.t - a.t), s = 1000 / (b.t - a.t);
      x += (b.x - a.x) * k; y += (b.y - a.y) * k; z += (b.z - a.z) * k;
      yaw = turn(a.yaw, b.yaw, k);
      speed = Math.hypot(b.x - a.x, b.z - a.z) * s; vy = (b.y - a.y) * s;
    } else if (!b && at > a.t) {
      // Nothing newer yet: roll on a little in the last direction and wait there. Going back would be seen.
      const fade = Math.exp((a.t - at) / 110), late = .11 * (1 - fade);
      x += row.vx * late; z += row.vz * late;
      speed = Math.hypot(row.vx, row.vz) * fade;
    }
    // Hides the small step when a guess is corrected.
    const k = p.pos.distanceToSquared(target.set(x, y, z)) > 9 ? 1 : 1 - Math.exp(-dt * 22);
    p.pos.lerp(target, k);
    const was = p.yaw;
    p.yaw = turn(p.yaw, yaw, 1 - Math.exp(-dt * 12));
    if (row.mode === 'drive') p.steer += (Math.max(-.72, Math.min(.72, Math.atan(-Math.atan2(Math.sin(p.yaw - was), Math.cos(p.yaw - was)) / Math.max(dt, .004) * 2.4 / Math.max(p.speed, 1.5)))) - p.steer) * (1 - Math.exp(-dt * 6));
    p.speed += (speed - p.speed) * (1 - Math.exp(-dt * 14));
    p.vy = vy;
    p.air = a.air || !!b?.air;
    // A changed mode (sitting down, getting on) starts when the shown moment reaches it.
    p.mode = at >= row.t - 40 || p.mode === 'ride' || p.mode === 'sit' ? row.mode : p.mode;
  }
  const target = new T.Vector3();

  addEventListener('pagehide', event => { if (token && !event.persisted) net.leave(); });
  addEventListener('online', () => { if (net.status === 'lost') { retries = 0; reopen(); } });
  return net;
}
