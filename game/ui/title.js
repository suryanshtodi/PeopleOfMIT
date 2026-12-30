// The way in: title, entry slip and errors, over the live campus.
import {h, icon, fill, say, show, plural} from './kit.js';
import {homeSelect} from './missions.js';
import {freeSide} from './stage.js';

const passIn = text => /(?:pass=)?([\w-]{32})(?:$|[&\s])/.exec(text.trim())?.[1] ?? '';

export function createTitle(ui) {
  const {ctx, stage, looks, sound} = ui, {net, input} = ctx;
  let card = null, reason = '';
  ctx.bus.on('net', data => { if (data.status === 'ended') reason = data.reason; });

  function signIn() {
    return new Promise(resolve => {
      const {kind, pass, saved} = net.access(), invite = kind === 'invite';
      let code = pass, open = true;
      input.block('signin');
      ui.panels.closeAll();
      ui.root.toggleAttribute('data-title', true);
      stage.open({...freeSide(ui), fly: !reason});
      stage.wear(looks.code);

      const error = h('p.error', {role: 'alert'}), status = h('p.status', {'aria-live': 'polite'}, 'Asking the gate if it is open');
      const field = (label, name, props = {}, hint = '') => h('label.field', {}, label, h('input', {type: 'text', name, value: saved[name] ?? '', autocomplete: 'off', spellcheck: 'false', ...props}), hint && h('small', {}, hint));
      const passField = invite && field('Invite link or code', 'pass', {value: '', placeholder: 'Paste the link you were sent'}, 'Every player has an own invite. Ask the friend who hosts the game.');
      if (passField) show(passField, !code);
      const more = !invite && h('details.more', {}, h('summary', {}, 'Course and branch'), h('div.pair', {}, field('Course', 'course', {maxlength: 40, placeholder: 'BTech'}), field('Branch', 'branch', {maxlength: 60, placeholder: 'CSE'})));
      const play = h('button.btn.main.big', {type: 'submit'}, 'Play');
      const adult = invite ? h('label.tick', {}, h('input', {type: 'checkbox', name: 'adult'}), h('span', {}, 'I am 18 or older and will be kind to others.')) : h('p.form', {}, 'You confirm that you are 18 or older and will be kind to others.');
      const form = h('form.entry', {novalidate: true, onsubmit: enter}, h('header', {}, h('h2.sign', {}, 'Entry slip'), status), h('div.fields.scroll', {},
        passField, field('Your name', 'fullName', {maxlength: 32, autocomplete: 'name', placeholder: 'Diya Rao'}, invite ? 'Friends see it above your head.' : 'As on your college ID. Friends see it above your head.'),
        !invite && field('College ID or learner email', 'collegeId', {autocomplete: 'username', placeholder: '230905123'}),
        h('label.field', {}, 'Your hostel block', homeSelect(ui)), more, adult),
        h('footer', {}, error, h('div.go', {}, play, h('button.btn', {onclick: wardrobe}, icon('shirt'), 'Change look'))));
      const slip = h('section.paper.torn.entrycard', {'aria-label': 'Sign in'}, form);
      const mark = h('h1.wordmark.sign', {}, h('span', {}, 'The'), ' MIT Game');
      card = h('div.titlecard.live', {}, h('div.namewall', {}, mark, h('div.kerb')), slip);
      ui.root.append(card);
      stage.grab(card);
      const wall = card.firstElementChild, room = () => stage.beside(slip, () => card.classList.contains('fits') ? 0 : wall.offsetTop + wall.offsetHeight);
      room();
      if (reason) { say(error, reason); reason = ''; }
      setTimeout(() => { if (input.device !== 'touch') form.querySelector('label:not([hidden])>input')?.focus({preventScroll: true}); }, 400);
      ask();

      async function ask() {
        open = true;
        const info = await net.info();
        if (!card) return;
        open = !!info && info.open !== false;
        if (!info) fill(status, 'The game server is not answering. ', h('button.btn.bare', {onclick: ask}, 'Ask again'));
        else if (!open) fill(status, 'The campus is closed at the moment. ', h('button.btn.bare', {onclick: ask}, 'Ask again'));
        else say(status, info.online ? plural(info.online, 'student') + ' on campus right now' : 'The campus is quiet. Be the first one in.');
      }
      function wardrobe() {
        const box = h('div'), draw = () => fill(box, looks.editor());
        draw();
        const done = h('button.btn.main', {onclick: back}, 'Done'), page = h('div.fitting', {}, h('header', {}, h('h2.sign', {}, 'Your look'), h('button.btn.small', {onclick: () => { looks.shuffle(); draw(); sound('ui-tap'); }}, icon('dice'), 'Shuffle')), box, h('div.go', {}, done));
        function back() { page.remove(); card.classList.remove('fits'); show(form, true); room(); stage.shot('body'); looks.keep(); sound('ui-tap'); form.querySelector('.go .btn:last-child').focus(); }
        page.addEventListener('keydown', e => { if (e.code === 'Escape') { e.stopPropagation(); back(); } });
        show(form, false);
        card.classList.add('fits');
        slip.append(page);
        room();
        sound('ui-tap');
        done.focus({preventScroll: true});
      }
      function wrong(text, name) {
        say(error, text);
        sound('ui-error');
        const n = name && form.elements[name];
        if (n) { show(n.closest('.field') ?? n, true); n.focus(); n.setAttribute('aria-invalid', 'true'); n.addEventListener('input', () => n.removeAttribute('aria-invalid'), {once: true}); }
      }
      async function enter(event) {
        event.preventDefault();
        if (play.getAttribute('aria-busy')) return;
        const data = Object.fromEntries(new FormData(form)), fullName = data.fullName.replace(/\s+/g, ' ').trim();
        if (invite) {
          code = passIn(data.pass ?? '') || code;
          if (!code) return wrong(data.pass ? 'That does not look like an invite. It is a link, or 32 letters and digits.' : 'Paste your invite link first.', 'pass');
        }
        if (fullName.length < 2) return wrong('Write your name first, at least two letters.', 'fullName');
        if (invite && !data.adult) return wrong('Tick the box if you are 18 or older. The game is for adults only.', 'adult');
        say(error, '');
        play.setAttribute('aria-busy', 'true');
        try {
          const wear = {shirt: looks.shirt, ...looks.code ? {look: looks.code} : {}};
          await net.join(invite ? {pass: code, adult: true, fullName, ...wear} : {collegeId: data.collegeId.trim(), fullName, course: data.course ?? '', branch: data.branch ?? '', ...wear});
          looks.keep();
          sound('ui-confirm');
          card.remove(); card = null;
          stage.close();
          ui.root.toggleAttribute('data-title', false);
          input.unblock('signin');
          resolve();
        } catch (e) {
          wrong(e.message, /college id|learner|email/i.test(e.message) ? 'collegeId' : /name/i.test(e.message) ? 'fullName' : /invite/i.test(e.message) ? 'pass' : '');
          if (!e.status) ask();
        } finally { play.removeAttribute('aria-busy'); }
      }
    });
  }
  return {signIn, get open() { return !!card; }};
}
