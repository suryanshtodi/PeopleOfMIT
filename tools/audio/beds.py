"""Seamless beds. BEDS[name] = function returning an index entry. Levels are LUFS at default settings and gain 1 (the loudest the game uses)."""
import numpy as np
import dsp
from dsp import *
from sfx import scuff, steel, block, squeak
BEDS = {}
u = lambda a, b: dsp.rng.uniform(a, b)
def bed(name, level, kbps, **more):
    def keep(fn):
        def make():
            from build import loop
            return loop(name, fn(), level, kbps, **more)
        make.fn = fn; BEDS[name] = make; return fn
    return keep
def scatter(r, rate, make, spread=.7, sigma=.7, when=None):
    """Events all around the circle, louder ones rarer, spread over the stereo field."""
    for at in dsp.rng.uniform(0, r.sec, int(rate * r.sec)):
        if when is None or u(0, 1) < when[int(at * SR) % r.n]: r.add(at, make(), min(3.2, dsp.rng.lognormal(0, sigma)), u(-spread, spread))

# ---------------------------------------------------------------- rain
@bed('rain-light', -33, 56)
def rain_light():
    r = Ring(10, 2)
    r.noise(curve([(60, -38), (300, -22), (1200, -8), (3500, 0), (8000, -5), (15000, -18)]), .055, .8, slow(r.n, 9, .8, 1.15))
    scatter(r, 150, lambda: scuff(1500, 8500, u(.0012, .004), .024, .0002) * .5, .9, .8)                     # drops on paving
    scatter(r, 36, lambda: bubble(u(1300, 4200), .04, u(.08, .2), u(.003, .009)) * .22, .9, .6)               # drops into water
    return r.x
@bed('rain', -23.5, 64)
def rain():
    r = Ring(12, 2); swell = slow(r.n, 11, .86, 1.12)
    r.noise(curve([(50, -30), (150, -17), (500, -9), (1500, -3), (4000, 0), (8000, -5), (15000, -16)]), .30, .85, swell)
    r.noise(curve([(80, -4), (200, 0), (500, -5), (1200, -20), (4000, -50)]), .045, .5, slow(r.n, 30, .5, 1.3))
    scatter(r, 420, lambda: scuff(900, 8000, u(.0012, .005), .026, .0002) * .55, .9, .7)
    scatter(r, 70, lambda: bubble(u(900, 3600), .05, u(.08, .2), u(.004, .012)) * .26, .9, .6)
    return r.x
@bed('rain-leaves', -26, 64)
def rain_leaves():
    """Under a crown: the hiss is filtered, big collected drops tick on broad leaves and thud on the forest floor."""
    r = Ring(11, 2); r.noise(curve([(60, -26), (300, -8), (900, 0), (2500, -4), (6000, -13), (14000, -30)]), .12, .8, slow(r.n, 9, .75, 1.2))
    leaf = lambda: modes(.05, [u(420, 1300), u(1500, 2600)], [u(.004, .009), .003], [1, .5], .02, .0004) * .42 + .18 * scuff(1200, 6000, .003, .05, .0002)
    scatter(r, 210, leaf, .9, .75)
    scatter(r, 26, lambda: modes(.09, [u(150, 260)], [u(.012, .02)], [1], 0, .001) * .3 + .1 * scuff(500, 3000, .008, .09), .8, .5)
    return r.x
@bed('rain-roof', -27, 56)
def rain_roof():
    """Standing under tiles or a slab: a dull roar above, a gutter trickling to one side, the open rain further off."""
    r = Ring(11, 2); r.noise(curve([(50, -14), (120, -3), (300, 0), (700, -6), (1600, -16), (4000, -26), (12000, -44)]), .26, .6, slow(r.n, 8, .85, 1.1))
    scatter(r, 160, lambda: modes(.07, [u(170, 420), u(520, 900)], [u(.008, .016), .006], [1, .4], .02, .0008) * .12, .7, .7)
    run = slow(r.n, 7, .45, 1)
    for at in dsp.rng.uniform(0, r.sec, 900): r.add(at, bubble(u(480, 2300), .06, u(.05, .2), u(.005, .018)), .14 * run[int(at * SR)] * dsp.rng.lognormal(0, .5), .55 + u(-.12, .12))
    return r.x
@bed('rain-umbrella', -29.5, 56)
def rain_umbrella():
    """Tight nylon just over the head: every drop is a small drum."""
    r = Ring(9, 2)
    drop = lambda: modes(.05, [u(190, 520), u(520, 1050), u(1100, 1900)], [u(.003, .007), .004, .003], [.8, .8, .5], .02, .0004) * .34 + .55 * scuff(600, 5000, u(.002, .005), .05, .0002)
    scatter(r, 130, drop, .55, .65, slow(r.n, 24, .45, 1))
    r.noise(curve([(80, -20), (300, -4), (900, 0), (2500, -9), (8000, -24)]), .05, .4, slow(r.n, 20, .6, 1.2))
    return r.x

# ---------------------------------------------------------------- wind and trees
@bed('wind', -33, 40)
def wind():
    r = Ring(16, 2); gust = slow(r.n, 6, .3, 1, 1.2)
    r.noise(curve([(40, -14), (110, 0), (260, -3), (600, -13), (1500, -27), (5000, -48)]), .3, .6, gust)
    r.noise(curve([(200, -26), (420, -5), (600, 0), (850, -6), (1600, -26), (5000, -60)]), .10, .8, slow(r.n, 9, .1, 1, 1.6) * gust)
    return r.x
@bed('leaves', -31, 48)
def leaves():
    """Broad leaves in a breeze: thousands of small touches that swell together."""
    r = Ring(14, 2); gust = slow(r.n, 8, .12, 1, 1.5)
    r.noise(curve([(200, -36), (900, -14), (2200, -2), (4200, 0), (8000, -7), (15000, -22)]), .10, .9, gust)
    scatter(r, 520, lambda: scuff(1600, 8500, u(.004, .014), .06, .002) * .26, .95, .6, gust)
    return r.x
@bed('palms', -32, 48)
def palms():
    """Coconut fronds: dry, separate, clattering strips."""
    r = Ring(13, 2); gust = slow(r.n, 9, .08, 1, 1.8)
    strip = lambda: modes(.06, [u(900, 2100), u(2300, 3900)], [u(.003, .008), .003], [1, .7], .02, .0004) * .3 + .4 * scuff(1200, 6000, u(.004, .01), .06, .0008)
    for _ in range(300):
        at = u(0, r.sec); g = gust[int(at * SR)] * dsp.rng.lognormal(0, .5); pan = u(-.9, .9)
        for k in range(int(u(2, 7))): r.add(at + k * u(.02, .05), strip(), g * u(.4, 1), pan)
    r.noise(curve([(200, -30), (800, -8), (2000, 0), (4500, -5), (12000, -26)]), .07, .8, gust)
    return r.x

# ---------------------------------------------------------------- insects and frogs
@bed('crickets', -36, 56)
def crickets():
    """Field crickets: 3 to 4 pulses a chirp near 4.5 kHz, each animal with its own pitch, rate and place; a few steady trills behind."""
    r = Ring(12, 2)
    for i in range(11):
        f = u(4100, 5300); chirps = int(u(1.7, 2.9) * r.sec); per = r.sec / chirps; pulses = int(u(3, 4.9)); gap = u(.028, .036); far = u(.12, 1) ** 1.4; pan = u(-1, 1); off = u(0, per)
        quiet = slow(r.n, 4, -.5, 1.4); d = N(gap * .72); t = np.arange(d) / SR; w = np.sin(np.pi * np.arange(d) / d) ** .7
        for k in range(chirps):
            at = off + k * per + dsp.rng.normal(0, .008); g = np.clip(quiet[int(at * SR) % r.n], 0, 1)
            if g > .05:
                for j in range(pulses): r.add(at + j * gap, np.sin(2 * np.pi * (f * t - 700 * t * t)) * w, far * g * (.6 + .4 * j / pulses), pan)
    t = np.arange(r.n) / SR
    for i in range(4):
        f = round(u(2900, 3500) * r.sec) / r.sec if i < 2 else round(u(6200, 7400) * r.sec) / r.sec; m = round(u(38, 62) * r.sec) / r.sec; g = .026 * slow(r.n, 5, .3, 1); a = u(-1, 1)
        s = np.sin(2 * np.pi * f * t) * (.5 - .5 * np.cos(2 * np.pi * m * t)) ** 1.5 * g; r.x[0] += s * (1 - a) / 2; r.x[1] += s * (1 + a) / 2
    return r.x
@bed('cicadas', -34, 48)
def cicadas():
    """Dusk cicadas: a metallic buzz at 4 to 8 kHz that swells and sinks, several trees answering each other."""
    r = Ring(15, 2); t = np.arange(r.n) / SR
    for i in range(6):
        f, m = u(4300, 6800), round(u(85, 190) * r.sec) / r.sec; swell = np.clip(slow(r.n, int(u(3, 6)), -.35, 1, 1), 0, 1) ** 1.3; a = u(-1, 1)
        click = (.5 + .5 * np.sin(2 * np.pi * m * t + 1.2 * np.sin(2 * np.pi * m / 2 * t))) ** 4
        one = Ring(r.sec); one.noise(lambda x, f=f: np.exp(-((x - f) / (f * .055)) ** 2) + .4 * np.exp(-((x - f * 1.32) / (f * .08)) ** 2), 1)
        s = (one.x[0] * .8 + np.sin(2 * np.pi * round(f * r.sec) / r.sec * t)) * (.25 + click) * swell * u(.35, 1); r.x[0] += s * np.sqrt((1 - a) / 2); r.x[1] += s * np.sqrt((1 + a) / 2)
    return r.x
@bed('frogs', -34, 56)
def frogs():
    """After rain in the dark: cricket frogs rattle, a few bullfrogs answer slowly."""
    r = Ring(13, 2)
    for i in range(7):
        f = u(1500, 2900); rate = u(9, 16); far = u(.15, .9); pan = u(-1, 1); bouts = int(u(2, 4.9)); tick = lambda: modes(.05, [f, f * 1.7, f * .5], [.008, .005, .01], [1, .5, .3], .02, .0006)
        for b in range(bouts):
            at = (b + u(.1, .6)) * r.sec / bouts; n = int(u(8, 24))
            for k in range(n): r.add(at + k / rate * (1 + .25 * k / n) + u(-.003, .003), tick(), far * min(1, .3 + k * .12) * u(.8, 1.1), pan)
    for i in range(3):
        f = u(210, 300); far = u(.5, .9); pan = u(-.8, .8); count = int(u(4, 8)); sec = .26; t = T(sec); p = np.cumsum(f * env(sec, [(0, .8), (.07, 1.05), (.26, .82)])) / SR * 2 * np.pi
        src = sum(np.sin(p * k) / k ** .4 for k in range(1, 12)); call = fade((bp(src, 350, 800) + .5 * bp(src, 1200, 1900)) * env(sec, [(0, 0), (.04, 1), (.16, .8), (.26, 0)]), .01, .05)
        off = u(0, 4)
        for k in range(count): r.add(off + k * r.sec / count + u(-.1, .1), call, far * .55, pan)
    r.filter(lambda x: hp(x, 180)); return r.x

# ---------------------------------------------------------------- people
VOWELS = [(730, 1090, 2440), (570, 840, 2410), (440, 1020, 2240), (300, 870, 2240), (490, 1350, 1690), (660, 1720, 2410), (530, 1840, 2480), (390, 1990, 2550), (270, 2290, 3010)]
def syllable(f0, sec, effort=1., scale=1.):
    """One voiced syllable: harmonics weighted by three gliding formants, sometimes with a consonant in front."""
    t = T(sec); a, b = (np.array(VOWELS[dsp.rng.integers(9)]) * scale for _ in range(2)); k = t / sec; tone = f0 * (1 + u(-.10, .10) * k + .02 * np.sin(2 * np.pi * 5.5 * t)); p = 2 * np.pi * np.cumsum(tone) / SR; y = 0; grid = np.linspace(0, 1, 16); low = np.interp(grid, k, tone)
    for h in range(1, int(3600 / f0) + 1):
        f = low * h; amp = 0
        for i, (g, w) in enumerate(((1, 85), (.55 * effort, 110), (.24 * effort, 170))): amp = amp + g / (1 + ((f - (a[i] + (b[i] - a[i]) * grid)) / w) ** 2)
        y = y + np.interp(k, grid, amp) * np.sin(p * h + h * h * .7) / h ** .25
    y = y * np.sin(np.pi * np.minimum(1, k * 1.02)) ** .6
    if u(0, 1) < .45: y[:N(.05)] += .5 * scuff(1800, 6500, .012, .05, .003)[:len(y)] * u(.3, 1)
    return fade(y, .01, .03)
def babble(r, voices, loud=1.):
    for i in range(voices):
        woman = u(0, 1) < .5; f0 = u(180, 250) if woman else u(98, 145); far = u(.18, 1); pan = u(-.95, .95); at = u(0, r.sec); end = at + r.sec
        while at < end - .4:
            for _ in range(int(u(4, 14))):
                sec = u(.09, .24)
                r.add(at, syllable(f0 * dsp.rng.normal(1, .09), sec, loud, 1.13 if woman else 1), far * u(.5, 1), pan); at += sec * u(.82, 1.05)
                if at > end - .3: break
            at += u(.4, 3.2)
@bed('murmur', -29, 56)
def murmur():
    """About two dozen people talking, words blurred by distance and walls."""
    r = Ring(14, 2); babble(r, 22); ir = room(.9, .35, 2600, 900, [(.021, .35), (.034, .28), (.057, .2)])
    r.x = np.stack([signal.fftconvolve(np.tile(r.x[c], 2), ir[c])[r.n:2 * r.n] for c in range(2)]) + .55 * r.x; r.filter(lambda x: lp(hp(x, 140), 3600, 1)); return r.x
@bed('mess', -29, 48)
def mess():
    """A mess at meal time heard from the door: steel plates, spoons, a tray, voices under a high roof."""
    r = Ring(15, 2); babble(r, 13); r.x *= .5 / np.abs(r.x).max()
    busy = slow(r.n, 10, .15, 1)
    scatter(r, 6, lambda: steel(.6, u(900, 2000), u(.15, .5)) * .10, .9, .7, busy)
    scatter(r, 9, lambda: modes(.12, [u(2400, 4200), u(5000, 7000)], [.02, .012], [1, .5], .02, .0003) * .07, .9, .6, busy)
    for _ in range(3):
        at = u(0, r.sec); p = u(-.7, .7)
        for k in range(int(u(5, 11))): r.add(at + k * u(.05, .09), steel(.5, u(700, 1100), .25), .10 * u(.4, 1), p)
    ir = room(1.1, .5, 4200, 1500, [(.017, .3), (.029, .25), (.047, .2)])
    r.x = np.stack([signal.fftconvolve(np.tile(r.x[c], 2), ir[c])[r.n:2 * r.n] for c in range(2)]) * .7 + r.x
    r.noise(curve([(50, -6), (100, 0), (300, -8), (1000, -22), (5000, -46)]), .018, .4); return r.x

# ---------------------------------------------------------------- machines and roads
@bed('road', -31, 32)
def road():
    """The highway a few hundred metres off: tyres and engines as a low wash, single lorries, two faint horns."""
    r = Ring(18); r.noise(curve([(40, -8), (90, 0), (250, -4), (700, -9), (1300, -20), (4000, -46)]), .10, 1, slow(r.n, 5, .7, 1.1))
    for i in range(9):
        sec = u(4, 8); t = np.linspace(-1, 1, N(sec)); lorry = i % 3 == 0; x = bp(noise(sec), 70, 420) * (1.5 if lorry else .8) + bp(noise(sec), 500, 1100) * .7
        if lorry: f = u(68, 84) * (1 - .05 * np.tanh(t * 4)); p = 2 * np.pi * np.cumsum(f) / SR; x += .22 * sum(np.sin(p * k + k) / k for k in range(1, 6))
        r.add(i * 2 + u(-.6, .6), fade(x * np.exp(-(t * 2.1) ** 2), .3, .3), .16 * u(.5, 1))
    for at, f in ((5.2, 392), (12.9, 466)):
        s = sum(np.sin(2 * np.pi * f * k * T(.5)) / k for k in range(1, 6)) + .7 * sum(np.sin(2 * np.pi * f * 1.26 * k * T(.5)) / k for k in range(1, 5)); r.add(at, fade(lp(s, 900), .06, .2), .012)
    return r.x
def steady(r, f, g, wob=0): t = np.arange(r.n) / SR; return g * np.sin(2 * np.pi * round(f * r.sec) / r.sec * t + wob * np.sin(2 * np.pi * 3 / r.sec * t) + f)
@bed('hum', -40, 40)
def hum():
    """Ballast of a floodlight: 100 Hz and its overtones with a little arc buzz."""
    r = Ring(5); r.x[0] = sum(steady(r, 100 * k, g) for k, g in ((1, .5), (2, 1), (3, .5), (4, .62), (6, .35), (8, .22), (10, .14), (12, .1), (16, .06)))
    t = np.arange(r.n) / SR; b = Ring(r.sec); b.noise(curve([(500, -30), (2500, 0), (6000, -6), (15000, -30)])); r.x[0] += b.x[0] * .10 * (np.abs(np.sin(2 * np.pi * 50 * t)) ** 6); return r.x
@bed('generator', -30, 40)
def generator():
    """Four cylinders at 1500 turns: 50 beats a second, none quite like the other, with the fan and the housing around it."""
    r = Ring(6); g = dsp.rng.lognormal(0, .16, 300); fire = lambda: modes(.09, [62, 118, 205, 370], [.02, .014, .01, .006], [1, .8, .5, .3], .05, .0015) + .16 * scuff(300, 2500, .006, .09)
    for i in range(300): r.add(i / 50 + dsp.rng.normal(0, .0005), fire(), g[i] * (1.15 if i % 4 == 0 else 1))
    r.noise(curve([(60, -12), (200, 0), (800, -7), (2500, -20), (9000, -44)]), .25); return r.x
@bed('drone', -37, 48)
def drone():
    """A tanpura behind the temple wall: D and A, overtones that open and close after each stroke."""
    r = Ring(12, 2); d = 146.83 / 2 * 2
    for i, (f, g) in enumerate(((d * .75, .8), (d, 1), (d * 1.0015, .95), (d / 2, 1))):
            sec = 7.5; t = T(sec); y = 0; centre = 13 * np.exp(-t / 1.3) + 2.5
            for k in range(1, 26): y = y + np.sin(2 * np.pi * f * k * t * (1 + 2e-5 * k * k) + k) * (.22 / k ** .5 + np.exp(-((k - centre) / 2.6) ** 2)) * np.exp(-t * (.42 + .035 * k))
            for bar in range(2): r.add(bar * 6 + i * 1.5 + u(-.03, .03), fade(y * (1 - np.exp(-t / .012)), .003, .5), g * .2, (-.35, .1, .3, -.1)[i])
    r.filter(lambda x: lp(x, 2600, 1)); return r.x
@bed('motor', -28.5, 48, ref=11)
def motor():
    """Buggy at 11 m/s: motor whine with its gears, a controller tone, bodywork. The game bends the pitch with the speed."""
    r = Ring(4); t = np.arange(r.n) / SR; fm = lambda f, g, d=.6: g * np.sin(2 * np.pi * round(f * r.sec) / r.sec * t + d * np.sin(2 * np.pi * 7 / r.sec * t) + .4 * np.sin(2 * np.pi * 19 / r.sec * t) + f)
    r.x[0] = fm(118, .45) + fm(236, .42) + fm(354, .36) + fm(472, .40) + fm(944, .30) + fm(1416, .13) + fm(1888, .08) + fm(612, .16) + fm(1224, .07)
    r.x[0] *= 1 + .10 * np.sin(2 * np.pi * round(29.5 * r.sec) / r.sec * t); r.noise(curve([(60, -6), (140, 0), (400, -8), (1500, -18), (6000, -40)]), .55, 1, slow(r.n, 16, .8, 1.15)); return r.x
@bed('tyres', -30, 40, ref=11)
def tyres():
    r = Ring(6); r.noise(curve([(60, -10), (180, -1), (500, 0), (1100, -4), (2600, -13), (8000, -30)]), .22, 1, slow(r.n, 24, .85, 1.12))
    scatter(r, 60, lambda: scuff(1000, 6000, .002, .02, .0003) * .10, 0, .7); return r.x
@bed('freewheel', -38, 48, ref=5)
def freewheel():
    """Pawls clicking over the ratchet: 26 even ticks a second at 5 m/s."""
    r = Ring(4); n = 104
    for i in range(n): r.add(i * r.sec / n, modes(.03, [3350, 5200, 7600, 1700], [.003, .0025, .0015, .003], [1, .8, .4, .35], .015, .0002) + .3 * scuff(2500, 9000, .001, .03, .0001), u(.75, 1) * (1.2 if i % 13 == 0 else 1))
    return r.x
@bed('chain', -35, 40, ref=5)
def chain():
    """A dry city cycle: links on the sprocket, a mudguard rattle once a turn, tyre hiss."""
    r = Ring(5); n = 150
    for i in range(n): r.add(i * r.sec / n + u(-.002, .002), .5 * scuff(1200, 5200, .005, .03, .0008) + .16 * modes(.03, [u(1900, 2300), 3900], [.004, .002], [1, .5]), u(.5, 1) * (.75 + .25 * np.sin(2 * np.pi * i / 25)))
    for i in range(6): r.add(i * r.sec / 6 + .1, modes(.12, [410, 820, 1330], [.02, .014, .009], [1, .6, .4], .03), .22 * u(.6, 1))
    r.noise(curve([(100, -14), (400, 0), (1500, -5), (5000, -14), (12000, -30)]), .10); return r.x
