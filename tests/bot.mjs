// A player without a screen: speaks protocol 2 and predicts with the shared simulation like the real client.
import {copyState, newState, replay} from '../shared/movement-core.mjs';
import {PROTOCOL} from '../shared/room.mjs';

export const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
export async function until(test, what = 'condition', ms = 6000) {
  for (const end = Date.now() + ms; Date.now() < end; await wait(15)) { const value = await test(); if (value) return value; }
  throw Error('Timed out waiting for ' + what);
}

export class Bot {
  players = new Map(); state = newState(); seq = 0; actions = 0; start = performance.now(); closed = null; messages = 0; pending = [];
  /** origin: base address. world: collision world for prediction. every: milliseconds between messages. */
  constructor(origin, world, every = 100) { Object.assign(this, {origin, world, every}); }
  async post(path, body = {}, headers = {}) {
    const response = await fetch(this.origin + path, {method: 'POST', headers: {origin: this.origin, 'x-plaza': '1', authorization: this.token ?? '', ...headers}, body: JSON.stringify(body)});
    return {status: response.status, body: await response.json().catch(() => ({}))};
  }
  /** version 1 speaks as the old game does. */
  async join(path, body = {}, version = PROTOCOL) {
    const {status, body: joined} = await this.post(path, body);
    if (status !== 200) throw Error(`join ${status} ${joined.error ?? ''}`);
    Object.assign(this, {token: joined.token, id: joined.id, room: joined.room, ticket: joined.realtimeToken || joined.token, hosted: !!joined.realtimeUrl, version});
    await this.connect();
    return this;
  }
  async connect() {
    this.closed = null;
    this.full = null;
    const url = this.origin.replace('http', 'ws') + '/realtime' + (this.hosted ? '?room=' + this.room : ''), ws = this.ws = new WebSocket(url, {headers: {origin: this.origin}});
    ws.onmessage = event => { const m = JSON.parse(event.data); if (ws === this.ws) this.receive(m); };
    ws.onclose = event => { if (ws === this.ws) this.closed = event.code; };
    await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = () => reject(Error('socket')); });
    ws.send(JSON.stringify({type: 'join', token: this.ticket, v: this.version}));
    await until(() => this.full || this.closed, 'first state');
  }
  receive(m) {
    this.messages++;
    if (m.type === 'proof') this.proof = m.positionProof;
    if (m.type === 'room-move') { this.room = m.room; this.ticket = m.token; this.moved = true; this.connect(); return; }
    if (m.type !== 'state') return;
    if (!m.partial) { this.full = m; this.room = m.room; this.players.clear(); }
    for (const p of m.players) this.players.set(p.id, {...this.players.get(p.id), ...p});
    const me = m.players.find(p => p.id === this.id);
    if (me && this.version === PROTOCOL) {
      while (this.pending[0]?.seq <= me.seq) this.pending.shift();
      copyState(me, this.state);
      for (const p of this.pending) replay(this.state, p.runs, Infinity, this.world);
    }
  }
  get me() { return this.players.get(this.id); }
  sees(other) { return this.players.get(other.id); }
  send(extra) { this.seq++; this.ws.send(JSON.stringify({type: 'input', seq: this.seq, stamp: Math.round(performance.now() - this.start), ...extra})); return this.seq; }
  answered(seq = this.seq) { return until(() => this.me?.seq >= seq, 'answer to message ' + seq); }
  /** Moves for some ticks in real time and returns the locally predicted end state. */
  async run(dir, flags, ticks) {
    const local = copyState(this.state, {}), chunk = Math.round(this.every / 20);
    for (let left = ticks; left > 0; left -= chunk) {
      const runs = [[Math.min(left, chunk), dir, flags]];
      replay(local, runs, Infinity, this.world);
      this.pending.push({seq: this.send({runs}), runs});
      await wait(this.every);
    }
    await this.answered();
    return local;
  }
  /** Towards a point, about a tenth of a second at a time. */
  async walkTo(x, z, near = .4, flags = 1, ms = 20000) {
    for (const end = Date.now() + ms; Date.now() < end;) {
      const dx = x - this.state.x, dz = z - this.state.z, d = Math.hypot(dx, dz);
      if (d < near) return true;
      const speed = flags & 1 ? 7.2 : 3.8, ticks = Math.max(1, Math.min(Math.round(this.every / 20), Math.ceil((d - near / 2) / speed * 50)));
      const runs = [[ticks, Math.round(Math.atan2(dx, dz) / (2 * Math.PI) * 1024) & 1023, flags]];
      this.pending.push({seq: this.send({runs}), runs});
      await wait(this.every);
      await this.answered();
    }
    return false;
  }
  async stop() { this.send({runs: [[15, -1, 0]]}); await this.answered(); await wait(this.every); }
  async act(action) { const actionId = ++this.actions; this.send({runs: [], action, actionId}); await until(() => this.me.actionAck >= actionId, action); return this.me; }
  close() { this.ws.close(); return until(() => this.closed, 'close'); }
}
