// Landing page: rain on the plaza, the clock of the day, how many are online, and the pass of an invite link. No 3D engine.
const $ = id => document.getElementById(id), still = matchMedia('(prefers-reduced-motion:reduce)');

// An invite carries its pass after the #. It has to reach the game.
if (/(^#|&)pass=/.test(location.hash)) for (const a of document.querySelectorAll('[data-play]')) a.href = a.getAttribute('href') + location.hash;

fetch('/status', {cache: 'no-store'}).then(r => r.ok ? r.json() : null).then(s => {
  if (!s) return;
  $('online').textContent = s.open === false ? 'The campus is closed at the moment.' : s.online > 1 ? `${s.online} students are on campus right now` : s.online === 1 ? 'One student is on campus right now' : 'The campus is quiet. Be the first one in.';
}).catch(() => {});

// ---- rain over the picture
const canvas = document.querySelector('#world canvas'), g = canvas.getContext('2d'), button = $('scenery');
let w = 0, h = 0, drops = [], rings = [], paused = still.matches, seen = true, frame = 0, last = 0;
const random = (a, b) => a + Math.random() * (b - a);
function drop(top) { const near = Math.random() ** 2; return {x: random(-.1, 1) * w, y: top ? random(-h * .3, 0) : random(0, h), near, v: 900 + near * 900, end: h * random(.66, 1.02)}; }
function size() {
  const k = Math.min(devicePixelRatio || 1, 1.5);
  w = canvas.clientWidth; h = canvas.clientHeight;
  canvas.width = w * k; canvas.height = h * k;
  g.setTransform(k, 0, 0, k, 0, 0);
  drops = Array.from({length: Math.round(Math.min(190, w * h / 7600))}, () => drop(false)); rings = [];
  if (paused) draw(0);
}
function draw(dt) {
  g.clearRect(0, 0, w, h);
  g.lineCap = 'round';
  for (const band of [0, 1]) {
    g.beginPath();
    g.strokeStyle = band ? '#e6eef5a8' : '#dce6ee5c'; g.lineWidth = band ? 1.5 : .9;
    for (const d of drops) if (d.near > .45 === !!band) { const l = 14 + d.near * 34; g.moveTo(d.x, d.y); g.lineTo(d.x - l * .13, d.y - l); }
    g.stroke();
  }
  for (const d of drops) {
    d.y += d.v * dt; d.x += d.v * dt * .13;
    if (d.y > d.end) { if (rings.length < 70) rings.push({x: d.x, y: d.end, t: 0, s: (d.end / h - .6) * 2.6}); Object.assign(d, drop(true)); }
  }
  for (const r of rings) { r.t += dt * 2.6; g.beginPath(); g.strokeStyle = `rgba(230,238,245,${.5 * (1 - r.t)})`; g.lineWidth = 1; g.ellipse(r.x, r.y, 3 + r.t * 15 * r.s, 1 + r.t * 4.4 * r.s, 0, 0, 7); g.stroke(); }
  rings = rings.filter(r => r.t < .96);
}
function run(now) { frame = 0; if (paused || !seen || document.hidden) return; draw(Math.min(.05, (now - last) / 1000)); last = now; frame = requestAnimationFrame(run); }
function start() { if (!frame && !paused && seen) { last = performance.now(); frame = requestAnimationFrame(run); } }
function label() { button.textContent = paused ? 'Animate scenery' : 'Pause scenery'; }
button.addEventListener('click', () => { paused = !paused; label(); start(); });
document.addEventListener('visibilitychange', start);
new IntersectionObserver(([e]) => { seen = e.isIntersecting; start(); }).observe(canvas);
new ResizeObserver(size).observe(canvas);
label(); size(); start();

// ---- the clock runs to the hour of the picture in view
const sign = $('clock'), text = m => { const hour = Math.floor(m / 60) % 24; return `${hour % 12 || 12}:${String(Math.floor(m % 60)).padStart(2, '0')} ${hour < 12 ? 'AM' : 'PM'}`; };
let shown = 440, goal = 440, ticking = false;
function tick() {
  shown += (goal - shown) * .14;
  if (Math.abs(goal - shown) < 1) shown = goal;
  sign.textContent = text(shown);
  if (shown === goal) ticking = false; else requestAnimationFrame(tick);
}
const watch = new IntersectionObserver(list => {
  for (const e of list) if (e.isIntersecting) goal = Number(e.target.dataset.minute);
  if (still.matches) { shown = goal; sign.textContent = text(goal); } else if (!ticking) { ticking = true; requestAnimationFrame(tick); }
}, {rootMargin: '-45% 0px -45% 0px'});
for (const a of document.querySelectorAll('.hour')) watch.observe(a);
