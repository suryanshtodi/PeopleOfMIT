// Keyboard, mouse, touch and gamepad behind one set of named actions.
export const ACTIONS = {
  forward: ['KeyW', 'ArrowUp'], back: ['KeyS', 'ArrowDown'], left: ['KeyA', 'ArrowLeft'], right: ['KeyD', 'ArrowRight'],
  sprint: ['ShiftLeft', 'ShiftRight'], jump: ['Space'], down: ['KeyC'], use: ['KeyE'],
  view: ['KeyV'], shoulder: ['KeyX'], photo: ['KeyP'],
  map: ['KeyM'], phone: ['Tab'], bag: ['KeyI'], emote: ['KeyG'], people: ['KeyO'], chat: ['Enter'], horn: ['KeyH'],
  menu: ['Escape'], help: ['F1'], fly: ['F2']
};
const PAD = {0: 'jump', 1: 'back', 2: 'use', 3: 'view', 4: 'emote', 5: 'horn', 7: 'sprint', 8: 'map', 9: 'menu', 11: 'photo', 12: 'phone', 14: 'people', 15: 'bag'};
const LABELS = {Space: 'Space', ShiftLeft: 'Shift', ShiftRight: 'Shift', Escape: 'Esc', ArrowUp: 'Up', ArrowDown: 'Down', ArrowLeft: 'Left', ArrowRight: 'Right', Enter: 'Enter', Tab: 'Tab'};
const PAD_LABELS = {jump: 'A', use: 'X', view: 'Y', sprint: 'RT', menu: 'Menu', map: 'View', emote: 'LB', horn: 'RB', photo: 'RS', phone: 'D-pad up', people: 'D-pad left', bag: 'D-pad right'};
const typing = e => e.target?.closest?.('input, textarea, select, [contenteditable]');

export function createInput({bus, settings, canvas}) {
  const down = new Set(), sources = new Map(), pressed = new Set(), blocks = new Set();
  const stick = {x: 0, y: 0}, padMove = {x: 0, y: 0}, look = {x: 0, y: 0, zoom: 0};
  let codes = new Map(), device = matchMedia('(pointer: coarse)').matches ? 'touch' : 'keyboard', locked = false, drag = null, padDown = new Set(), padSprint = false;

  function rebuild() {
    codes = new Map();
    for (const action of Object.keys(ACTIONS)) for (const code of api.keys(action)) codes.set(code, action);
  }
  function use(name) {
    if (device === name) return;
    device = name;
    bus.emit('device', {device});
  }
  // One action can be held by a key, a touch button and a gamepad at once.
  function press(action, source = 'api') {
    if (!(action in ACTIONS)) return;
    const held = sources.get(action) ?? new Set();
    held.add(source);
    sources.set(action, held);
    if (down.has(action)) return;
    down.add(action);
    if (!blocks.size) pressed.add(action);
    bus.emit('press', {action, blocked: blocks.size > 0});
  }
  function release(action, source = 'api') {
    const held = sources.get(action);
    if (!held?.delete(source) || held.size) return;
    down.delete(action);
    bus.emit('release', {action});
  }
  function clear() {
    for (const [action, held] of sources) for (const source of [...held]) release(action, source);
    stick.x = stick.y = 0;
    drag = null;
  }

  addEventListener('keydown', e => {
    use('keyboard');
    if (typing(e) && e.code !== 'Escape' || e.ctrlKey || e.metaKey || e.altKey) return;
    const action = codes.get(e.code);
    if (!action) return;
    // Menus keep Tab, Enter, Space and the arrows for moving the focus.
    if (!blocks.size || e.code === 'F1' || e.code === 'F2') e.preventDefault();
    if (!e.repeat) press(action, e.code);
  });
  addEventListener('keyup', e => { const action = codes.get(e.code); if (action) release(action, e.code); });
  addEventListener('blur', clear);
  document.addEventListener('visibilitychange', () => document.hidden && clear());

  // Mouse: locked pointer when the browser allows it, dragging otherwise.
  function lock() {
    if (locked || blocks.size || !canvas.requestPointerLock) return;
    let wait;
    try { wait = canvas.requestPointerLock({unadjustedMovement: true}); } catch { /* old browser */ }
    wait?.catch?.(error => { if (error.name === 'NotSupportedError') canvas.requestPointerLock()?.catch?.(() => {}); });
  }
  document.addEventListener('pointerlockchange', () => {
    locked = document.pointerLockElement === canvas;
    bus.emit('lock', {locked});
  });
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  canvas.addEventListener('pointerdown', e => {
    use(e.pointerType === 'mouse' ? 'keyboard' : 'touch');
    if (blocks.size) return;
    if (locked) { bus.emit('click', {button: e.button}); return; }
    if (drag) return;
    drag = {id: e.pointerId, x: e.clientX, y: e.clientY, touch: e.pointerType !== 'mouse', far: 0, at: e.timeStamp};
    try { canvas.setPointerCapture(e.pointerId); } catch { /* pointer already gone */ }
    if (!drag.touch && e.button === 0) lock();
  });
  addEventListener('pointermove', e => {
    if (locked) {
      // Some browsers report one huge step after a window change.
      if (!blocks.size && Math.abs(e.movementX) < 400 && Math.abs(e.movementY) < 400) api.addLook(e.movementX, e.movementY);
    } else if (drag?.id === e.pointerId) {
      const x = e.clientX - drag.x, y = e.clientY - drag.y, k = drag.touch ? 2.1 : 1.6;
      drag.x = e.clientX; drag.y = e.clientY; drag.far += Math.abs(x) + Math.abs(y);
      api.addLook(x * k, y * k);
    }
  });
  const drop = e => {
    if (drag?.id !== e.pointerId) return;
    if (drag.far < 9 && e.timeStamp - drag.at < 300 && e.type === 'pointerup') bus.emit('click', {button: e.button, x: e.clientX, y: e.clientY});
    drag = null;
  };
  addEventListener('pointerup', drop);
  addEventListener('pointercancel', drop);
  canvas.addEventListener('wheel', e => { e.preventDefault(); if (!blocks.size) look.zoom += Math.sign(e.deltaY); }, {passive: false});

  const curve = v => { const a = Math.max(0, (Math.abs(v) - .14) / .86); return Math.sign(v) * a * a; };
  function gamepad(dt) {
    const pad = navigator.getGamepads?.().find(p => p?.connected && p.mapping === 'standard');
    padMove.x = padMove.y = 0;
    if (!pad) return;
    const [lx, ly, rx, ry] = pad.axes, m = Math.hypot(lx, ly), now = new Set();
    if (m > .16) { const k = Math.min(1, (m - .16) / .8) / m; padMove.x = lx * k; padMove.y = -ly * k; }
    pad.buttons.forEach((b, i) => { if (b.pressed || b.value > .4) now.add(i); });
    if (m > .3 || now.size || Math.abs(rx) > .3 || Math.abs(ry) > .3) use('gamepad');
    if (!blocks.size) { look.x += curve(rx) * 1150 * dt; look.y += curve(ry) * 800 * dt; }
    if (now.has(10) && !padDown.has(10)) padSprint = !padSprint;
    if (m < .3) padSprint = false;
    for (const [i, action] of Object.entries(PAD)) {
      if (now.has(+i) && !padDown.has(+i)) { if (action === 'back') bus.emit('back'); else press(action, 'pad'); }
      if (!now.has(+i) && padDown.has(+i) && action !== 'back') release(action, 'pad');
    }
    padDown = now;
  }

  const axis = (plus, minus) => (down.has(plus) ? 1 : 0) - (down.has(minus) ? 1 : 0);
  const api = {
    /** Wanted movement, x right and y forward, length at most 1. */
    move: {x: 0, y: 0}, sprint: false,
    get device() { return device; }, get locked() { return locked; }, get blocked() { return blocks.size > 0; }, get dragging() { return !!drag; },
    held: action => !blocks.size && down.has(action),
    /** True once per key press; asking uses it up. */
    pressed: action => pressed.delete(action),
    press, release,
    tap(action) { press(action, 'tap'); release(action, 'tap'); },
    /** Virtual stick of the touch controls, x right and y forward, -1 to 1. */
    setStick(x, y) { stick.x = x; stick.y = y; if (x || y) use('touch'); },
    /** Turn the view by a distance in screen pixels. */
    addLook(x, y) { look.x += x; look.y += y; },
    addZoom(steps) { look.zoom += steps; },
    /** Look since the last call: {x, y} in radians and zoom in wheel steps. */
    takeLook(out) {
      const k = .0022 * settings.values.sensitivity;
      out.x = look.x * k; out.y = look.y * k * (settings.values.invertY ? -1 : 1); out.zoom = look.zoom;
      look.x = look.y = look.zoom = 0;
      return out;
    },
    /** While any id blocks, the game ignores movement and look, and the mouse is free for menus. */
    block(id) { blocks.add(id); pressed.clear(); if (locked) document.exitPointerLock(); bus.emit('blocked', {blocked: true}); },
    unblock(id) { if (blocks.delete(id) && !blocks.size) bus.emit('blocked', {blocked: false}); },
    lock, clear,
    keys: action => settings.values.keys[action] ?? ACTIONS[action],
    /** Give an action one new key; the key is taken from whatever used it before. */
    bind(action, code) {
      const keys = {...settings.values.keys};
      for (const other of Object.keys(ACTIONS)) if (other !== action && api.keys(other).includes(code)) keys[other] = api.keys(other).filter(c => c !== code);
      keys[action] = [code];
      settings.set('keys', keys);
    },
    /** What to print on a prompt for the device in use. */
    label(action) {
      if (device === 'gamepad') return PAD_LABELS[action] ?? '';
      const code = api.keys(action)[0] ?? '';
      return LABELS[code] ?? code.replace(/^(Key|Digit)/, '');
    },
    /** Called once per frame before anything reads input. */
    update(dt) {
      gamepad(dt);
      let x = 0, y = 0;
      if (!blocks.size) {
        x = axis('right', 'left') + stick.x + padMove.x;
        y = axis('forward', 'back') + stick.y + padMove.y;
        const m = Math.hypot(x, y);
        if (m > 1) { x /= m; y /= m; }
      }
      api.move.x = x; api.move.y = y;
      api.sprint = !blocks.size && (down.has('sprint') || padSprint || Math.hypot(stick.x, stick.y) > .97) !== settings.values.autoSprint;
    },
    /** Presses nobody asked about do not pile up. */
    endFrame() { pressed.clear(); }
  };
  rebuild();
  bus.on('settings', ({key}) => key === 'keys' && rebuild());
  return api;
}
