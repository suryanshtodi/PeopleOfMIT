"""One-shot sounds. SOUNDS[name] = (function returning one variant, count, loudness of the loudest 50 ms in LUFS at default settings)."""
import numpy as np
import dsp
from dsp import *
SOUNDS = {}
def sound(name, level, n=1, late=False):
    def keep(fn): SOUNDS[name] = dict(fn=fn, n=n, level=level, late=late); return fn
    return keep
u = lambda a, b: dsp.rng.uniform(a, b)
def shaped(sec, lo, hi, points, order=2): return bp(noise(sec), lo, hi, order) * env(sec, points)

# ---------------------------------------------------------------- footsteps: heel, then ball of the foot
class S(np.ndarray):
    """Signals of different length can be added: the shorter one simply ends."""
    def __array_ufunc__(self, f, how, *a, **k):
        a = [np.asarray(v) for v in a]
        if f in (np.add, np.subtract) and all(v.ndim == 1 for v in a) and len(a[0]) != len(a[1]):
            n = max(map(len, a)); a = [np.pad(v, (0, n - len(v))) for v in a]
        k.pop('out', None); r = getattr(f, how)(*a, **k); return r.view(S) if isinstance(r, np.ndarray) else r
def foot(heel, ball, gap=(.075, .1), sec=.34):
    g = u(*gap); return fade(mix(sec, (.002, heel()), (.002 + g, ball(), u(.5, .75))), .001, .05)
def thud(f, tau, knock, sec=.16):
    """Soft sole on something hard or soft: low body, short knock."""
    t = T(sec); body = bp(noise(sec), f * 1.6, f * 9) * (1 - np.exp(-t / .001)) * np.exp(-t / (tau * .5))
    return (.75 * modes(sec, [f, f * 1.9, f * 3.1], [tau * .7, tau * .5, tau * .3], [1, .5 * knock, .35 * knock], .08, .0015) + 1.5 * knock * body).view(S)
def scuff(lo, hi, tau, sec=.2, a=.004):
    t = T(sec); return (bp(noise(sec), lo * u(.9, 1.1), hi * u(.9, 1.1)) * (1 - np.exp(-t / a)) * np.exp(-t / (tau * u(.8, 1.25)))).view(S)
def crackle(rate, lo, hi, sec=.2, tau=.05):
    """Leaves, sand and gravel: many tiny breaks."""
    return grains(sec, rate, lambda: scuff(lo, hi, u(.0015, .005), .02, .0003), shape=lambda t: np.exp(-t / tau)).view(S)
def steps(name, heel, ball, level=-31, **k): SOUNDS['step-' + name] = dict(fn=lambda: foot(heel, ball, **k), n=5, level=level, late=name in ('tile', 'track', 'wood', 'court'))
steps('paver', lambda: thud(u(115, 135), .022, .9) + 0.63 * scuff(900, 5200, .014) + .10 * crackle(260, 2500, 9000, tau=.03),
      lambda: .6 * thud(u(140, 170), .016, .8) + 0.88 * scuff(1200, 6500, .024))
steps('asphalt', lambda: thud(u(95, 112), .024, .6) + 0.55 * scuff(600, 4200, .018) + .26 * crackle(420, 1800, 8000, tau=.04),
      lambda: .5 * thud(u(120, 140), .018, .6) + 0.71 * scuff(800, 5000, .03) + .24 * crackle(500, 2000, 8500, tau=.05))
steps('grass', lambda: .55 * thud(u(70, 85), .03, .25) + .34 * scuff(1100, 6500, .045, a=.012) + .22 * crackle(500, 2500, 9500, tau=.07),
      lambda: .3 * thud(u(80, 95), .025, .2) + .42 * scuff(1500, 7500, .055, a=.018) + .2 * crackle(420, 3000, 10000, tau=.07), level=-33, sec=.4)
steps('soil', lambda: .75 * thud(u(75, 92), .032, .3) + .16 * scuff(500, 3500, .03, a=.006) + .62 * crackle(330, 1600, 8500, tau=.06),
      lambda: .35 * thud(u(90, 105), .025, .3) + .7 * crackle(420, 1900, 9500, tau=.08), level=-32, sec=.4)
steps('stone', lambda: thud(u(150, 175), .016, 1.2) + 0.67 * scuff(1500, 6500, .009) + .16 * modes(.1, [u(1050, 1250), 2150, 3300], [.012, .008, .005], [1, .6, .4]),
      lambda: .5 * thud(u(180, 210), .012, 1.1) + 0.76 * scuff(1800, 7500, .018))
steps('tile', lambda: thud(u(165, 190), .014, 1.1) + .3 * modes(.16, [u(1400, 1650), 2700, 4300], [.014, .010, .006], [1, .7, .5]) + 0.42 * scuff(2000, 7500, .008, .16),
      lambda: .45 * thud(u(200, 230), .011, 1) + 0.71 * scuff(2200, 8000, .016, .16))
steps('track', lambda: thud(u(105, 120), .02, .35) + 0.27 * scuff(500, 3000, .02), lambda: .5 * thud(u(125, 140), .017, .3) + 0.42 * scuff(700, 4000, .03), level=-33)
steps('wood', lambda: modes(.2, [u(98, 108), 172, 268, 430, 690], [.055, .045, .035, .02, .012], [1, .8, .55, .35, .2], .06, .0015) + 0.25 * scuff(1000, 5000, .01),
      lambda: .6 * modes(.2, [u(112, 122), 196, 300, 470], [.045, .04, .03, .018], [1, .8, .5, .3], .06, .0015) + 0.34 * scuff(1200, 5500, .02))
def splash(big=1.):
    sec = .3 + .35 * big; t = T(sec)
    body = bp(noise(sec), 500, 5200) * (1 - np.exp(-t / .004)) * np.exp(-t / (.045 + .06 * big))
    spray = grains(sec, 160 + 160 * big, lambda: bubble(u(1100, 4200), .03, .12, u(.003, .009)), shape=lambda a: np.exp(-a / (.09 + .12 * big)))
    deep = grains(sec, 60 * big, lambda: bubble(u(380, 900), .07, .2, u(.012, .025)), shape=lambda a: np.exp(-a / .1))
    return fade(body * .5 + spray * .4 + deep * .5, .002, .08)
SOUNDS['step-puddle'] = dict(fn=lambda: mix(.6, (0, splash(.35)), (.0, .8 * thud(95, .025, .3))), n=5, level=-29, late=False)
SOUNDS['step-wet'] = dict(fn=lambda: fade(.5 * scuff(1800, 7000, .03, .22, .01) + .5 * crackle(160, 1500, 5000, .22, .06) + .25 * grains(.22, 40, lambda: bubble(u(900, 2600), .03, .1, .006)), .002, .05), n=4, level=-38, late=False)
sound('splash', -23)(lambda: splash(1.2))
sound('land', -27, 2)(lambda: fade(mix(.4, (0, thud(78, .04, .7, .3)), (.012, .5 * scuff(400, 4500, .035, .3))), .001, .08))
sound('jump', -37, 2)(lambda: fade(shaped(.26, 500, 3200, [(0, 0), (.06, 1), (.26, 0)]) + .4 * scuff(900, 5000, .02, .26), .003, .05))
sound('bump', -25, 2)(lambda: fade(mix(.4, (0, thud(88, .05, .9, .35)), (.004, .35 * scuff(300, 2500, .03, .3)), (.05, .2 * crackle(90, 1200, 5000, .3, .08))), .001, .08))

# ---------------------------------------------------------------- wood and paper: the interface
def block(f, tau=.03, hard=.5, sec=.2):
    """Small wooden bar struck by a soft mallet."""
    return modes(sec, [f, f * 2.76, f * 5.4], [tau, tau * .4, tau * .18], [1, .32 * hard, .16 * hard], .004, .0009).view(S) + .10 * hard * scuff(1500, 6000, .003, sec, .0004)
def paper(sec, up=True, lo=1800, hi=6500):
    """A slip of paper sliding: rustle whose colour moves up or down."""
    n = N(sec); t = np.arange(n) / n; x = noise(sec)
    a, b = bp(x, lo, lo * 2.1), bp(x, hi * .55, hi * 1.35); k = t if up else 1 - t
    flutter = .55 + .45 * np.interp(np.arange(n), np.arange(0, n + 400, 400), dsp.rng.uniform(0, 1, len(np.arange(0, n + 400, 400))))
    return fade((a * (1 - k) + b * k) * np.sin(np.pi * t ** .8) ** 1.3 * flutter, .004, .02)
def marimba(f, tau=.32, sec=.9, level=1):
    return fade(level * modes(sec, [f, f * 3.98, f * 9.1], [tau, tau * .22, tau * .08], [1, .22, .07], 0, .0014).view(S) + .03 * level * scuff(700, 3000, .006, sec, .001), .0005, .1)
D4, A4, B4, D5, E5, Fs5, A5, B5, D6 = [293.66 * 2 ** (k / 12) for k in (0, 7, 9, 12, 14, 16, 19, 21, 24)]
sound('ui-tap', -34, 3)(lambda: fade(block(u(980, 1040), .016, .5, .09) + .10 * scuff(2500, 7000, .006, .09, .001), .0005, .02))
sound('ui-open', -34)(lambda: mix(.3, (0, paper(.17, True), .5), (.13, block(760, .022, .5, .15), .9)))
sound('ui-close', -35)(lambda: mix(.3, (0, block(620, .022, .4, .15), .9), (.02, paper(.16, False), .45)))
sound('ui-confirm', -30)(lambda: mix(.7, (0, marimba(D5, .13, .5), .8), (.075, marimba(A5, .16, .6), 1), (0, paper(.09), .12)))
sound('ui-error', -31)(lambda: mix(.4, (0, block(233, .035, .5), 1), (.11, block(208, .045, .5), 1), (0, scuff(500, 2500, .012, .1), .08)))
sound('ui-reward', -26)(lambda: mix(1.7, *[(i * .085, marimba(f, .34, 1.1), .75 + .08 * i) for i, f in enumerate((A4, B4, D5, Fs5))], (.42, marimba(A5, .42, 1.25), 1), (.42, marimba(D6, .3, 1.1), .45), (.36, paper(.4, True, 2500, 7500), .08)))
sound('count', -27)(lambda: fade(block(D5, .07, .8, .35) + .5 * block(D4, .06, .3, .35), .0005, .06))
sound('go', -24)(lambda: mix(1.0, (0, marimba(D6 / 2, .3, .95), .8), (0, marimba(A5, .32, .95), 1), (.004, marimba(D6, .3, .9), .6), (0, block(740, .05, 1), .5)))
sound('good', -29)(lambda: mix(.7, (0, marimba(B4, .14, .5), .8), (.07, marimba(Fs5, .18, .6), 1)))
sound('bad', -28)(lambda: mix(.7, (0, marimba(277.18, .16, .5), 1), (.12, marimba(233.08, .2, .55), 1), (0, block(180, .04, .4), .6)))
sound('near', -31, 2)(lambda: fade(shaped(.34, 500, 3800, [(0, 0), (.12, 1), (.2, .5), (.34, 0)]) * .8 + .5 * shaped(.34, 250, 900, [(0, 0), (.15, 1), (.34, 0)]), .01, .05))
sound('pickup', -29, 2)(lambda: mix(.5, (0, paper(.13, True, 1200, 4500), .5), (.05, block(520, .03, .5), .8), (.09, marimba(D5 * u(.995, 1.005), .12, .38), .5)))
# Floodlight Lap: how well a stride met the beat. Heard several times a second, so all three stay small.
sound('step-hit', -31, 2)(lambda: mix(.4, (0, block(A5, .022, .7), .7), (0, marimba(A5, .09, .35), .55)))
sound('step-ok', -34, 2)(lambda: mix(.2, (0, block(D5, .02, .5), 1)))
sound('step-miss', -31, 2)(lambda: mix(.3, (0, block(u(180, 196), .04, .3), 1), (.004, scuff(500, 2600, .03, .2), .25)))
sound('drop', -27, 2)(lambda: fade(mix(.6, (0, thud(118, .035, .9, .3)), (0, .5 * scuff(600, 3500, .02, .2, .001)), (.11, thud(150, .02, .8, .2), .4), (.1, paper(.2, False, 1200, 4500), .3)), .001, .1))
sound('notify', -29)(lambda: mix(1., (0, marimba(Fs5, .22, .8), .9), (.13, marimba(D5, .28, .85), .8), (0, block(1100, .012, .5), .2)))
sound('stamp', -24)(lambda: fade(mix(.45, (0, thud(105, .045, .9, .3)), (.001, .5 * scuff(700, 5200, .012, .2, .0006)), (.0, .35 * block(410, .03, .6)), (.16, .10 * paper(.2, False, 1500, 5000)), (.17, .10 * block(700, .02, .4))), .0005, .08))
def coin():
    f = u(2350, 2500); ring = lambda g: modes(.6, [f, f * 1.52, f * 2.27, f * 3.02], [.16, .11, .07, .04], [1, .8, .55, .3], .01, .0004)
    return fade(mix(.7, (0, ring(1), .8), (.062, ring(1), 1), (0, block(900, .01, .5), .3)), .0004, .1)
sound('coin', -30, 2)(coin)
sound('shutter', -29)(lambda: mix(.3, (0, scuff(1200, 7000, .006, .06, .0006), .9), (0, block(520, .012, .8), .5), (.085, scuff(1500, 8000, .008, .08, .0006), .7), (.086, block(680, .012, .8), .45), (.02, shaped(.07, 900, 2600, [(0, 0), (.01, .5), (.06, .4), (.07, 0)]), .12)))
beep = lambda f, sec: fade(sweep(sec, [(0, f), (sec, f)], (1, .0, .22, 0, .07)), .003, .006)
sound('scan', -31)(lambda: mix(.16, (0, beep(1960, .07))))
sound('scan-ok', -27)(lambda: mix(.36, (0, beep(2093, .075)), (.115, beep(2793, .15))))
sound('punch', -28)(lambda: mix(.42, (0, beep(2400, .28)), (.0, block(300, .02, .5), .15)))
sound('say', -36)(lambda: mix(.2, (0, paper(.08, True), .4), (.03, block(1250, .012, .4, .1), .6)))

# ---------------------------------------------------------------- signals
def whistle():
    sec = .62; t = T(sec); pea = 1 + .06 * np.sin(2 * np.pi * 38 * t + 2 * np.sin(2 * np.pi * 7 * t))
    f = 2750 * pea * env(sec, [(0, .93), (.03, 1), (.5, 1.01), (.62, .95)]); p = 2 * np.pi * np.cumsum(f) / SR
    a = env(sec, [(0, 0), (.02, 1), (.52, .9), (.6, 0), (.62, 0)]) * (.75 + .25 * np.sin(2 * np.pi * 38 * t))
    return fade((np.sin(p) + .16 * np.sin(2 * p) + .06 * np.sin(3 * p) + .12 * bp(noise(sec), 1800, 6000)) * a, .004, .02)
sound('whistle', -24)(whistle)
def school_bell():
    """Electric gong: a hammer at 14 strokes a second on a steel dome."""
    dome = lambda: modes(1.6, [812, 1690, 2540, 3710, 5120], [.55, .38, .24, .14, .08], [.8, 1, .75, .5, .3], .001, .0004)
    x = mix(3.0, *[(i / 14 + u(-.002, .002), dome(), u(.8, 1)) for i in range(20)])
    return fade(x + .2 * mix(3.0, *[(i / 14, scuff(2000, 8000, .004, .05, .0004)) for i in range(20)]), .001, .5)
sound('bell', -25)(school_bell)
def horn():
    sec = .42; e = env(sec, [(0, 0), (.015, 1), (.34, .95), (.42, 0)]); out = 0
    for f, g in ((415, 1), (523, .85)):
        p = 2 * np.pi * np.cumsum(f * env(sec, [(0, .94), (.02, 1), (.42, .985)])) / SR
        out = out + g * np.tanh(2.2 * np.sin(p) + .7 * np.sin(2 * p + .4))
    return fade(peak(lp(hp(out * e, 260), 3800), 1500, 1.2, 6), .004, .02)
sound('horn', -22)(horn)
def tring(n=7, f=2380):
    d = lambda: modes(1.3, [f, f * 1.006, f * 2.42, f * 3.9], [.42, .40, .18, .08], [1, .6, .55, .25], 0, .0004)
    ts = np.cumsum(np.full(n, 1 / 21.) * dsp.rng.uniform(.9, 1.12, n)); ts = np.concatenate([ts, ts + ts[-1] + .1])
    return fade(mix(1.9, *[(t, d(), .4 + .6 * np.sin(np.pi * ((i % n) + .5) / n)) for i, t in enumerate(ts)]), .001, .3)
sound('cycle-bell', -28)(tring)
def squeak():
    sec = .6; t = T(sec); f = env(sec, [(0, 1750), (.25, 1980), (.6, 1620)]) * (1 + .012 * np.sin(2 * np.pi * 31 * t))
    p = 2 * np.pi * np.cumsum(f) / SR; stick = .6 + .4 * np.sin(2 * np.pi * 62 * t + np.sin(40 * t))
    return fade((np.sin(p) + .4 * np.sin(2 * p) + .2 * np.sin(3 * p)) * stick * env(sec, [(0, 0), (.08, .8), (.35, 1), (.6, 0)]) + .35 * bp(noise(sec), 700, 3500) * env(sec, [(0, 0), (.1, 1), (.6, 0)]), .01, .1)
sound('brake', -36, 2)(squeak)
def bark():
    def one(f, sec=.17):
        t = T(sec); c = env(sec, [(0, f * .75), (.03, f * 1.25), (.09, f), (sec, f * .62)]); p = 2 * np.pi * np.cumsum(c) / SR
        src = sum(np.sin(p * k + .3 * k * k) / k ** .55 for k in range(1, 18)) + 1.6 * bp(noise(sec), 500, 5000)
        y = 1.0 * bp(src, 480, 900) + 1.1 * bp(src, 1100, 1900) + .45 * bp(src, 2400, 3600)
        return fade(y * env(sec, [(0, 0), (.012, 1), (.07, .8), (sec, 0)]), .002, .03)
    a = u(330, 390); return mix(.75, (0, one(a)), (u(.27, .33), one(a * 1.05), .9))
sound('bark', -22, 2)(bark)

# ---------------------------------------------------------------- water, weather
sound('drip', -38, 6)(lambda: fade(mix(.16, (.0, scuff(2500, 8000, .002, .02, .0003), .25), (.003, bubble(u(850, 2300), .15, u(.08, .25), u(.012, .028)))), .0004, .03))
def thunder(kind):
    """Sound of a long crooked channel: every piece of it is a small N-wave that arrives after its own way through the air."""
    sec, d0, length, cut = {'near': (7.5, 380, 2300, 5200), 'mid': (8.5, 1200, 3200, 1300), 'far': (8.5, 2600, 4200, 420)}[kind]
    n = N(sec); out = np.zeros(n); z = 0; x = d0; pieces = 420
    side = np.cumsum(dsp.rng.normal(0, 1, pieces)) * 26; along = np.linspace(0, 1, pieces)
    for i in range(pieces):
        r = np.hypot(d0 + side[i] + along[i] * length * .75, along[i] * length * .7); at = (r - d0 * .97) / 340
        if at < 0 or at > sec - .3: continue
        w = N(u(.004, .012) * (1 + r / 2500)); wave = np.linspace(1, -1, w) * np.hanning(w) ** .3
        k = N(at); g = (d0 / r) ** 1.1 * dsp.rng.lognormal(0, .7) * (1.6 if i % 47 == 0 else 1); wave = wave[:n - k]; out[k:k + len(wave)] += wave * g
    if kind == 'near': out += .25 * mix(sec, *[(u(0, .35), scuff(900, 7000, u(.01, .05), .3, .001), u(.3, 1.2)) for _ in range(16)])
    t = np.arange(n) / SR; dull = lp(out, cut * .22, 1); out = out * np.exp(-t / .5) + dull * 1.5
    ir = room(3.2, 1.1, cut, 160)[0]; y = signal.fftconvolve(out, ir)[:n] * 1.5 + out
    roll = np.interp(t, np.linspace(0, sec, 26), dsp.rng.uniform(.35, 1.1, 26)) * np.minimum(1, (sec - t) / 3)
    y = hp(lp(y, cut, 1), 32) * (roll if kind != 'near' else np.maximum(roll, np.exp(-t / .4)))
    y = y / np.abs(y).max(); y += 1.6 * hp(y, 200, 1) + (2.5 * bp(y, 450, 2600) * np.exp(-t / .9) if kind == 'near' else 0)       # what small speakers can still show
    y = np.tanh(y / np.abs(y).max() * 2.4)
    return fade(y, .002 if kind == 'near' else .5, 1.2)
for k, level in (('near', -13), ('mid', -21), ('far', -28)): SOUNDS['thunder-' + k] = dict(fn=lambda k=k: thunder(k), n=1, level=level, late=True)

# ---------------------------------------------------------------- birds and other neighbours
def air(fn):
    """Calls come from up in the trees: soft echoes from trunks, treble lost on the way."""
    def call(*a):
        x = np.asarray(fn(*a)); ir = room(.7, .22, 3800, 1800, [(.023, .16), (.041, .13), (.068, .09)])[0]; return fade(signal.fftconvolve(x / np.abs(x).max(), ir)[:len(x) + N(.35)] * .30 + np.pad(x / np.abs(x).max(), (0, N(.35))), .002, .15)
    return call
def note(sec, points, harmonics=(1,), a=.3):
    """One whistled bird note: swells and dies instead of switching on and off, with a slight tremble."""
    t = np.arange(N(sec)) / N(sec); return sweep(sec, points, harmonics) * np.sin(np.pi * t ** (np.log(.5) / np.log(a))) ** .8 * (1 + .10 * np.sin(2 * np.pi * u(22, 34) * T(sec) + u(0, 6)))
def koel():
    """Male koel: 'ku-oo', each call higher and more urgent than the one before."""
    parts = []; at = 0
    for i in range(6):
        k = 1 + .055 * i; f = 880 * k; sec = .52
        call = sweep(sec, [(0, f * .92), (.09, f), (.14, f * 1.02), (.2, f * 1.42), (.42, f * 1.55), (sec, f * 1.42)], (1, .16, .05))
        parts.append((at, fade(call * env(sec, [(0, 0), (.05, .42), (.12, .34), (.16, .5), (.27, 1), (.36, .8), (.45, .4), (sec, 0)]), .01, .05), .45 + .11 * i)); at += .92 - .035 * i
    return fade(mix(at + .2, *parts), .01, .05)
sound('koel', -27, late=True)(air(koel))
def caw(f=None, sec=None):
    f = f or u(480, 560); sec = sec or u(.26, .36); t = T(sec)
    p = 2 * np.pi * np.cumsum(f * env(sec, [(0, .85), (.05, 1.06), (.6 * sec, 1), (sec, .8)]) * (1 + .03 * np.sin(2 * np.pi * 70 * t))) / SR
    src = sum(np.sin(k * p + k) / k ** .3 for k in range(1, 16)) * (.7 + .3 * np.sign(np.sin(p / 2))) + 1.2 * noise(sec)
    return fade((bp(src, 1100, 1900) + .7 * bp(src, 2300, 3400) + .25 * bp(src, 500, 900)) * env(sec, [(0, 0), (.02, 1), (sec * .7, .8), (sec, 0)]), .004, .04)
def crow():
    f, n = u(480, 560), int(u(2, 4.9)); return mix(n * .5 + .1, *[(i * u(.44, .5), caw(f * u(.97, 1.03)), u(.75, 1)) for i in range(n)])
sound('crow', -28, 2, late=True)(air(crow))
def myna():
    """Common myna: rolling chatter, squeaks, clicks and a few liquid whistles."""
    parts = []; at = 0
    while at < 1.9:
        kind = dsp.rng.integers(4); f = u(1500, 3300); sec = u(.05, .14)
        if kind == 0: s = sweep(sec, [(0, f), (sec * .5, f * u(1.1, 1.5)), (sec, f * u(.7, 1))], (1, .4, .15))
        elif kind == 1: s = sweep(sec, [(0, f * 1.3), (sec, f * .8)], (1, .2)) * (.5 + .5 * np.sin(2 * np.pi * u(60, 95) * T(sec)))
        elif kind == 2: s = np.concatenate([scuff(1500, 6000, .003, .022, .0004) * 1.6 for _ in range(int(u(2, 5)))])
        else: s = bp(noise(sec), f * .8, f * 1.4) * 2.2 * (.5 + .5 * np.sin(2 * np.pi * 110 * T(sec)))
        s = fade(s, .005, .015); parts.append((at, s, u(.5, 1))); at += len(s) / SR + u(.015, .09)
    return fade(mix(2.2, *parts), .005, .1)
sound('myna', -29, 2, late=True)(air(myna))
def barbet():
    """White-cheeked barbet, the voice of Western Ghats trees: 'kutroo kutroo kutroo'."""
    parts = [(i * .055, fade(sweep(.045, [(0, 900), (.045, 1050)], (1, .1)), .006, .012), .3 + .05 * i) for i in range(8)]
    for i in range(7):
        parts += [(.55 + i * .47, note(.10, [(0, 940), (.10, 1010)], (1, .12)), .6), (.66 + i * .47, note(.21, [(0, 1010), (.06, 1090), (.21, 980)], (1, .12, .03)), 1)]
    return mix(4.1, *parts)
sound('barbet', -30, late=True)(air(barbet))
def bulbul():
    f = u(2050, 2350); notes = [(0, .1, 1, 1.12), (.14, .09, 1.22, 1.05), (.27, .16, 1.38, .98), (.48, .2, 1.05, 1.25)]
    return mix(.85, *[(a, note(s, [(0, f * k * .93), (s * .4, f * k * b), (s, f * k * .9)], (1, .22, .06), .4), u(.7, 1)) for a, s, k, b in notes[:int(u(3, 4.99))]])
sound('bulbul', -29, 3, late=True)(air(bulbul))
def tailorbird():
    f = u(3300, 3700); n = int(u(6, 9)); return mix(n * .27 + .1, *[(i * .27, note(.12, [(0, f * 1.28), (.05, f * .9), (.12, f * 1.2)], (1, .25, .08), .45), min(1, .4 + i * .15)) for i in range(n)])
sound('tailorbird', -31, 2, late=True)(air(tailorbird))
def frog():
    n = int(u(4, 8)); f = u(1250, 1700); croak = lambda: mix(.16, *[(i / 62, modes(.03, [f, f * 1.9, 420], [.005, .004, .007], [1, .6, .5], .02, .0005), np.sin(np.pi * (i + .7) / 9.5)) for i in range(9)])
    return fade(mix(n * .24 + .1, *[(i * .24, croak(), u(.7, 1)) for i in range(n)]), .002, .03)
sound('frog', -35, 3, late=True)(frog)

# ---------------------------------------------------------------- games
def dribble():
    return fade(modes(.3, [u(150, 172), 292, 470, u(900, 960), 1850], [.05, .035, .022, .028, .012], [1, .6, .4, .28, .1], .03, .001) + .16 * scuff(500, 3500, .008, .3, .0006), .0005, .06)
sound('ball', -27, 4, late=True)(dribble)
sound('rim', -28, 2, late=True)(lambda: fade(mix(.9, (0, modes(.8, [u(400, 440), 735, 1180, 1690, 2480], [.2, .16, .11, .08, .05], [.9, 1, .7, .45, .3], .02, .0006)), (0, dribble(), .5), (.21, modes(.5, [430, 760, 1210], [.12, .1, .07], [.5, .5, .3], .03), .4)), .0005, .15))
sound('net', -33, late=True)(lambda: fade(shaped(.42, 1700, 7000, [(0, 0), (.04, 1), (.13, .45), (.18, .7), (.42, 0)]) * (.6 + .4 * np.sin(2 * np.pi * 27 * T(.42))), .004, .08))
sound('racket', -27, 4, late=True)(lambda: fade(modes(.22, [u(430, 520), 905, 1430, 2350], [.02, .016, .011, .006], [1, .7, .5, .25], .03, .0008) + .10 * modes(.22, [560, 1130], [.05, .035], [1, .5], .02), .0005, .05))
sound('tennis-bounce', -34, 2, late=True)(lambda: fade(modes(.14, [u(240, 290), 560, 1080], [.016, .012, .007], [1, .5, .3], .03, .001) + .12 * scuff(1200, 5000, .006, .14), .0005, .04))
sound('kick', -26, 3, late=True)(lambda: fade(modes(.3, [u(105, 125), 232, 370, 610], [.05, .035, .02, .01], [1, .7, .4, .25], .04, .0015) + .22 * scuff(500, 3500, .012, .3, .001), .0005, .08))
def shoe():
    sec = u(.07, .15); f = u(1300, 2100); return fade(sweep(sec, [(0, f), (sec, f * u(1.1, 1.35))], (1, .6, .35, .2)) * (.6 + .4 * np.sin(2 * np.pi * 85 * T(sec))) + .5 * scuff(1000, 5000, .03, sec), .008, .03)
sound('shoe', -38, 3, late=True)(shoe)

# ---------------------------------------------------------------- metal and crockery
def steel(sec=.8, f=None, dull=1.):
    f = f or u(780, 1500); k = np.array([1, 1.58, 2.24, 2.92, 3.87, 5.1, 6.4]); return modes(sec, f * k, .24 * dull / k ** .7, dsp.rng.uniform(.3, 1, 7) / k ** .3, .02, .0004)
sound('plate', -34, 4, late=True)(lambda: fade(mix(.7, (0, steel(.6, None, u(.3, .8))), (u(.05, .12), steel(.5, None, .4), u(.2, .6))), .0004, .12))
def temple_bell():
    f = 742; x = modes(5.2, [f * .5, f, f * 1.004, f * 2.02, f * 2.74, f * 3.81, f * 5.3], [2.6, 2.0, 1.9, 1.1, .7, .4, .2], [.35, 1, .8, .55, .5, .3, .2], 0, .0008)
    return fade(x + .1 * scuff(1500, 7000, .005, 5.2, .0005), .0005, .8)
sound('temple-bell', -28, late=True)(temple_bell)
sound('sit', -36, 2)(lambda: fade(.4 * thud(85, .04, .4, .35) + .3 * shaped(.35, 500, 3500, [(0, 0), (.05, 1), (.16, .3), (.35, 0)]), .003, .08))
sound('eat', -33, late=True)(lambda: mix(.8, (0, steel(.4, 1250, .3), .5), (.18, steel(.35, 1420, .25), .35), (.02, paper(.2, True, 1200, 4200), .2), (.4, steel(.35, 1180, .3), .4)))
