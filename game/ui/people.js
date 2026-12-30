// Who is a friend, who is muted, what people are called, and slips for requests and party invitations.
import {h, memory} from './kit.js';

export function createPeople(ui) {
  const {ctx} = ui, {bus, net} = ctx, told = new Set();
  const names = new Map(memory.get('names', [])), muted = new Set(memory.get('muted', []));
  let party = null, timer = 0, busy = false;

  bus.on('player:join', remember); bus.on('player:info', remember);
  function remember({player: p}) {
    if (p.self || !p.info.name || names.get(p.id) === p.info.name) return;
    names.delete(p.id);
    names.set(p.id, p.info.name);
    while (names.size > 200) names.delete(names.keys().next().value);
    memory.set('names', [...names]);
  }
  const api = {
    get party() { return party; },
    get account() { return net.account; },
    name: id => net.players.get(id)?.info.name ?? names.get(id) ?? 'Student ' + id,
    here: id => net.players.has(id),
    isFriend: id => !!net.account?.friends?.includes(id),
    isMuted: id => muted.has(id),
    mute(id, on) { if (on) muted.add(id); else muted.delete(id); memory.set('muted', [...muted].slice(-200)); bus.emit('people', {}); },
    /** Account operations about another player. */
    async act(type, target, more = {}) { const a = await net.post('/account', {type, target, ...more}); bus.emit('people', {}); return a; },
    async partyAct(body) { party = await net.post('/party', body); bus.emit('people', {}); return party; },
    async refresh() {
      if (busy || !net.me) return;
      busy = true;
      try {
        await net.post('/account');
        party = await net.post('/party');
        tell();
        bus.emit('people', {});
      } catch { /* the HUD already shows a lost connection */ } finally { busy = false; }
    }
  };
  function tell() {
    for (const id of net.account?.requests ?? []) if (!told.has('r' + id)) {
      told.add('r' + id);
      const bye = ui.hud.slip(api.name(id) + ' wants to be friends.', 'ask', {ms: 14000, glyph: 'add', node: h('div.row', {}, button('Accept', () => api.act('friend', id), () => bye()), button('Later', null, () => bye()))});
    }
    for (const i of party?.invitations ?? []) if (!told.has(i.id)) {
      told.add(i.id);
      const bye = ui.hud.slip(api.name(i.from) + ' invites you to a party.', 'ask', {ms: Math.max(5000, i.expires - ctx.clock.now()), node: h('div.row', {}, button('Join', () => api.partyAct({type: 'accept', invite: i.id}), () => bye()), button('No thanks', null, () => bye()))});
    }
  }
  const button = (text, run, after) => h('button.btn.small', {class: run ? 'go' : '', async onclick() { try { await run?.(); } catch (error) { ui.toast(error.message, 'error'); } after(); }}, text);

  // Requests and invitations come from the account server, so they have to be fetched: rarely when alone.
  bus.on('entered', () => { api.refresh(); clearTimeout(timer); (function again() { timer = setTimeout(() => { if (!document.hidden && net.me && (net.players.size > 1 || net.account?.friends?.length)) api.refresh(); again(); }, 25000); })(); });
  return api;
}
