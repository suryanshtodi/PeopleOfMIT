// Stand-in interface: sign in, a line of status, the current prompt, and touch controls.
const css = `
.st{position:fixed;inset:0;pointer-events:none;font:500 15px/1.4 'Plus Jakarta Sans',system-ui,sans-serif;color:#fff;z-index:5;text-shadow:0 1px 3px #0009}
.st button,.st input,.st label{pointer-events:auto;font:inherit}
.st-top{position:absolute;left:max(16px,env(safe-area-inset-left));top:max(14px,env(safe-area-inset-top))}
.st-prompt{position:absolute;left:50%;bottom:22%;transform:translateX(-50%);background:#10181fcc;border:0;color:#fff;padding:10px 18px;border-radius:10px;min-height:44px}
.st-toast{position:absolute;left:50%;top:14%;transform:translateX(-50%);background:#10181fe6;padding:10px 18px;border-radius:10px;max-width:88vw}
.st-form{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(360px,90vw);display:grid;gap:12px;background:#10181ff2;padding:26px;border-radius:14px;text-shadow:none}
.st-form h2{margin:0;font-size:22px}.st-form input[type=text]{width:100%;padding:11px;border-radius:8px;border:1px solid #5b6a75;background:#0b1116;color:#fff;margin-top:4px}
.st-form button{padding:12px;border:0;border-radius:8px;background:#e6b352;color:#201508;font-weight:700}.st-form p{margin:0;min-height:1.4em;color:#ffc9b8}
.st-stick,.st-jump,.st-run{position:absolute;border-radius:50%;background:#ffffff26;border:1px solid #ffffff55;touch-action:none;pointer-events:auto;color:#fff}
.st-stick{left:calc(22px + env(safe-area-inset-left));bottom:calc(26px + env(safe-area-inset-bottom));width:128px;height:128px}
.st-stick i{position:absolute;left:39px;top:39px;width:50px;height:50px;border-radius:50%;background:#ffffff8c}
.st-jump{right:calc(24px + env(safe-area-inset-right));bottom:calc(40px + env(safe-area-inset-bottom));width:74px;height:74px}
.st-run{right:calc(108px + env(safe-area-inset-right));bottom:calc(28px + env(safe-area-inset-bottom));width:60px;height:60px}
.st-hud{position:absolute;right:max(16px,env(safe-area-inset-right));top:max(14px,env(safe-area-inset-top));text-align:right;background:#10181fb8;padding:10px 14px;border-radius:10px;max-width:46vw}
.st-hud b{font-size:26px;font-variant-numeric:tabular-nums}.st-hud i{display:block;height:6px;border-radius:3px;background:#ffffff33;margin-top:6px;overflow:hidden}.st-hud i:after{content:'';display:block;height:100%;width:var(--v);background:#4fe3b0}
.st-flash{position:absolute;left:50%;top:26%;transform:translateX(-50%);font-size:30px;font-weight:800;text-align:center}.st-count{position:absolute;left:50%;top:38%;transform:translateX(-50%);font-size:110px;font-weight:800}
.st-act{position:absolute;left:50%;bottom:32%;transform:translateX(-50%);background:#e6b352;border:0;color:#201508;font-weight:700;padding:12px 20px;border-radius:10px;min-height:48px;touch-action:none}
.st-card{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(380px,90vw);background:#10181ff2;padding:22px;border-radius:14px;text-shadow:none;display:grid;gap:8px}.st-card h2,.st-card p{margin:0}.st-card button{padding:11px;border:0;border-radius:8px;background:#e6b352;color:#201508;font-weight:700}
.st-card select{font:inherit;pointer-events:auto;padding:8px}.st-pads button{position:absolute;bottom:60px;width:24vw;height:34vh;border-radius:16px;background:#ffffff26;border:1px solid #ffffff55;color:#fff;touch-action:none}
.st [hidden]{display:none}`;
const make = (tag, props = {}, ...children) => { const n = Object.assign(document.createElement(tag), props); n.append(...children); return n; };

export async function create(ctx) {
  const {bus, input, net, player} = ctx;
  const top = make('div', {className: 'st-top'}), prompt = make('button', {className: 'st-prompt', hidden: true}), toast = make('div', {className: 'st-toast', hidden: true, role: 'status'});
  const root = make('div', {className: 'st'}, top, prompt, toast);
  document.head.append(make('style', {textContent: css}));
  document.body.append(root);
  prompt.onclick = () => ctx.interact.use();
  bus.on('spot:near', ({spot, prompt: text, key}) => { prompt.hidden = !spot; prompt.textContent = (input.device === 'touch' ? '' : '[' + key + '] ') + text; });
  let timer = 0;
  bus.on('toast', ({text}) => { toast.textContent = text; toast.hidden = false; clearTimeout(timer); timer = setTimeout(() => { toast.hidden = true; }, 3500); });

  const knob = make('i'), stick = make('div', {className: 'st-stick'}, knob), jump = make('button', {className: 'st-jump', textContent: 'Jump'}), run = make('button', {className: 'st-run', textContent: 'Run'});
  const touch = make('div', {hidden: input.device !== 'touch'}, stick, jump, run);
  root.append(touch);
  bus.on('device', ({device}) => { touch.hidden = device !== 'touch'; });
  let held = null;
  const move = e => {
    if (held !== e.pointerId) return;
    const r = stick.getBoundingClientRect(), x = (e.clientX - r.left - 64) / 48, y = (e.clientY - r.top - 64) / 48, m = Math.max(1, Math.hypot(x, y));
    knob.style.transform = `translate(${x / m * 40}px,${y / m * 40}px)`;
    input.setStick(x / m, -y / m);
  };
  stick.onpointerdown = e => { held = e.pointerId; stick.setPointerCapture(held); move(e); };
  stick.onpointermove = move;
  stick.onpointerup = stick.onpointercancel = () => { held = null; knob.style.transform = ''; input.setStick(0, 0); };
  jump.onpointerdown = () => input.tap('jump');
  run.onpointerdown = () => input.press('sprint', 'touch');
  run.onpointerup = run.onpointercancel = () => input.release('sprint', 'touch');

  // Missions in plain form: a card, a counter, the numbers, a prompt to press or hold, and the result.
  const hud = make('div', {className: 'st-hud', hidden: true}), flash = make('div', {className: 'st-flash', hidden: true}), count = make('div', {className: 'st-count', hidden: true}), act = make('button', {className: 'st-act', hidden: true}), pads = make('div', {className: 'st-pads', hidden: true});
  root.append(hud, flash, count, act, pads);
  let state = {}, since = 0, card = null, action = '', flashing = 0, controls = '';
  const show = (title, lines, buttons) => {
    card?.remove();
    input.block('card');
    const close = () => { card?.remove(); card = null; input.unblock('card'); };
    card = make('div', {className: 'st-card'}, make('h2', {textContent: title}), ...lines.map(l => typeof l === 'string' ? make('p', {textContent: l}) : l), ...buttons.map(([text, fn]) => make('button', {textContent: text, onclick: () => { close(); fn?.(); }})));
    root.append(card);
  };
  bus.on('mission:offer', ({mission}) => {
    const pick = make('select'), home = make('select');
    pick.append(...mission.variants.map(v => make('option', {value: v.id, textContent: v.label + (v.best ? '  best ' + v.best : '')})));
    home.append(...ctx.play.homes.map(h => make('option', {value: h.id, textContent: h.label, selected: h.id === ctx.play.home})));
    show(mission.name, [mission.line, mission.best ? 'Best: ' + mission.best : 'About ' + mission.minutes + ' min', ...mission.variants.length ? [pick] : [], ...mission.usesHome ? [home] : []],
      [['Start', () => { if (mission.usesHome) ctx.play.setHome(home.value); ctx.play.start(mission.id, {variant: pick.value || undefined}); }], ['Close']]);
  });
  bus.on('mission:start', ({mission}) => { card?.remove(); card = null; input.unblock('card'); state = {}; since = 0; hud.hidden = false; controls = mission.controls; pads.hidden = controls !== 'rhythm' || input.device !== 'touch'; });
  bus.on('mission:hud', data => { if ('time' in data) since = performance.now(); Object.assign(state, data); });
  bus.on('mission:count', ({n}) => { count.hidden = false; count.textContent = n || 'GO'; if (!n) setTimeout(() => { count.hidden = true; }, 700); });
  bus.on('mission:flash', ({text, kind}) => { flash.textContent = text; flash.style.color = {good: '#7dffcf', bad: '#ffab9a', info: '#ffe2a3'}[kind]; flash.hidden = false; clearTimeout(flashing); flashing = setTimeout(() => { flash.hidden = true; }, 1300); });
  bus.on('mission:prompt', ({text, key, hold, action: name}) => { act.hidden = !text; action = name; act.textContent = (input.device === 'touch' || !key ? '' : '[' + key + '] ') + text + (hold === null || hold === undefined ? '' : ' ' + Math.round(hold * 100) + '%'); });
  act.onpointerdown = () => action && input.press(action, 'touch');
  act.onpointerup = act.onpointercancel = act.onpointerleave = () => action && input.release(action, 'touch');
  for (const side of ['left', 'right']) { const b = make('button', {textContent: side, style: side + ':24px'}); b.onpointerdown = () => input.press(side, 'pad-' + side); b.onpointerup = b.onpointercancel = () => input.release(side, 'pad-' + side); pads.append(b); }
  bus.on('mission:end', ({mission, title, lines, stars, best, isBest, result}) => {
    hud.hidden = count.hidden = act.hidden = pads.hidden = true;
    show(title, [mission.name + '  ' + '★'.repeat(stars) + '☆'.repeat(3 - stars), ...lines.map(l => l.label + '  ' + l.value), best ? 'Best ' + best + (isBest ? '  NEW' : '') : result], [['Again', () => ctx.play.restart()], ['Close']]);
  });
  function drawHud() {
    if (hud.hidden) return;
    const past = state.timer ? (performance.now() - since) / 1000 : 0, time = state.time === undefined || state.time === null ? '' : Math.max(0, state.timer === 'down' ? state.time - past : state.time + past), t = time === '' ? '' : Math.floor(time / 60) + ':' + (time % 60).toFixed(1).padStart(4, '0');
    hud.replaceChildren(make('div', {textContent: state.objective ?? ''}), make('b', {textContent: [t, state.score !== undefined ? state.score + ' ' + (state.scoreLabel ?? '') : ''].filter(Boolean).join('   ')}), make('div', {textContent: state.detail ?? ''}),
      ...(state.meters ?? []).map(m => { const bar = make('i'); bar.style.setProperty('--v', m.value * 100 + '%'); return make('div', {}, m.label, bar); }));
  }

  let wait = 0;
  return {
    /** Resolves when the player has joined. */
    signIn() {
      return new Promise(resolve => {
        const {kind, pass, saved} = net.access(), error = make('p', {role: 'alert'}), field = (label, name, value = '') => make('label', {}, label, make('input', {type: 'text', name, value, required: true, autocomplete: 'off'}));
        const form = make('form', {className: 'st-form'}, make('h2', {textContent: 'Enter the campus'}), field('Your name', 'fullName', saved.fullName),
          ...kind === 'college' ? [field('College ID or learner email', 'collegeId', saved.collegeId)] : [make('label', {}, make('input', {type: 'checkbox', name: 'adult', required: true}), ' I am 18 or older')],
          error, make('button', {textContent: 'Play'}));
        if (kind === 'invite' && !pass) error.textContent = 'Open your private invite link to play.';
        root.append(form);
        input.block('signin');
        form.onsubmit = async event => {
          event.preventDefault();
          const data = Object.fromEntries(new FormData(form));
          error.textContent = 'Joining...';
          try {
            await net.join(kind === 'invite' ? {fullName: data.fullName, adult: data.adult === 'on', pass} : data);
            form.remove();
            input.unblock('signin');
            resolve();
          } catch (e) { error.textContent = e.message; }
        };
      });
    },
    update(dt) {
      drawHud();
      if ((wait -= dt) > 0) return;
      wait = .25;
      const h = Math.floor(ctx.clock.hour), m = Math.floor(ctx.clock.hour % 1 * 60);
      top.textContent = net.me ? `${player.area || 'Campus'}  ${h}:${String(m).padStart(2, '0')}  ${net.room} ${net.players.size}/16  ${ctx.stats.fps} fps  ${net.status === 'online' ? '' : net.status}` : '';
    }
  };
}
