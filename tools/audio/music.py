"""Our own music. One motif, A B D E F#, runs through every piece: calm on the title screen, clipped in the missions, bright when you win, falling when you lose.
   Times are in beats; every note is moved and weighted a little, like hands do."""
import numpy as np
import dsp
from dsp import *
from sfx import scuff, block, marimba
PIECES = {}
u = lambda a, b: dsp.rng.uniform(a, b)
NOTE = {n: i for i, n in enumerate(('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'))}; NOTE['Bb'] = 10
hz = lambda name: 440 * 2 ** ((NOTE[name[:-1]] + 12 * int(name[-1]) - 57) / 12)

# ---------------------------------------------------------------- instruments: (frequency, seconds, velocity 0-1) -> signal
def nylon(f, sec, v):
    """Finger on a nylon string, with the wooden body around it."""
    x = pluck(f, sec, .30 + .42 * v, 2.1 * (196 / f) ** .45, u(.16, .24), v)
    x = peak(peak(peak(x, 108, 2.2, 4), 215, 2.5, 3.5), 460, 2, 1.5)
    return hp(x, 70, 1) + .02 * v * scuff(900, 4500, .005, sec, .0006)
def muted(f, sec, v):
    """Palm on the bridge: short and woody."""
    return pluck(f, min(sec, .5), .30 + .3 * v, .16, .12, v) + .05 * v * scuff(1200, 5000, .004, min(sec, .5), .0005)
def keys(f, sec, v):
    """Soft electric piano: a felt hammer, few overtones, a tine that dies quickly."""
    tau = 1.9 * (262 / f) ** .5; t = T(sec); amps = (1, .34 + .3 * v, .10 + .16 * v, .08 * v, .05 * v)
    y = sum(a * np.exp(-t * k ** .8 / tau) * np.sin(2 * np.pi * f * k * (1 + 1.5e-4 * k * k) * t) for k, a in enumerate(amps, 1)) + .10 * v * np.exp(-t / .07) * np.sin(2 * np.pi * f * 7.03 * t)
    return fade(y * (1 - np.exp(-t / .004)) * v * .6, .001, min(.14, sec * .3))
def bass(f, sec, v):
    t = T(sec); s = lp(pluck(f, sec, .16 + .2 * v, 1.5, .3, 1), 1400)
    return fade((.75 * s + .55 * np.sin(2 * np.pi * f * t) * np.exp(-t / .7) + .20 * np.sin(4 * np.pi * f * t) * np.exp(-t / .35)) * (1 - np.exp(-t / .004)) * v, .001, min(.08, sec * .3))
def pad(f, sec, v):
    """Two slightly parted voices, slow bow."""
    t = T(sec); y = sum(np.sin(2 * np.pi * f * d * k * t + k + d * 90 + .25 * np.sin(2 * np.pi * (.17 + .05 * k) * t)) / k ** 1.7 for d in (.9975, 1.0026) for k in range(1, 7))
    return y * np.minimum(1, t / 1.3) * np.minimum(1, (sec - t) / min(1.6, sec / 2)) * v * .3
def drum(kind):
    """Pair of hand drums tuned to D. na: ringing edge, tin: open, te: flat fingers, ge: low side with a sliding heel."""
    def hit(f, sec, v):
        if kind == 'ge':
            t = T(.55); tone = 82 + 46 * np.exp(-t / .045) + 9 * v * np.sin(np.pi * np.minimum(1, t / .25)); p = 2 * np.pi * np.cumsum(tone) / SR
            return fade((np.sin(p) * np.exp(-t / .16) + .35 * np.sin(2 * p) * np.exp(-t / .06) + .3 * scuff(250, 1800, .008, .55, .0008)) * v, .0008, .08)
        if kind == 'te': return fade((modes(.14, [205, 330, 610, 940], [.018, .014, .009, .006], [1, .7, .5, .3], .02, .0007) * .8 + .35 * scuff(900, 5200, .006, .14, .0004)) * v, .0005, .03)
        r = 293.66; taus = [.05, .20, .12, .06, .03] if kind == 'na' else [.22, .13, .06, .03, .02]
        return fade((modes(.6, [r, r * 2.003, r * 3.01, r * 4.03, r * 5.1], taus, [.5, 1, .55, .28, .15] if kind == 'na' else [1, .4, .18, .08, .04], .001, .0006) + .22 * scuff(1200, 6000, .004, .6, .0004)) * v * .8, .0005, .1)
    return hit
shaker = lambda f, sec, v: scuff(5200, 12500, .014 + .02 * v, .09, .009) * v
clap = lambda f, sec, v: fade(sum(np.roll(scuff(900, 3800, .012, .16, .0006), N(d)) * (np.arange(N(.16)) >= N(d)) for d in (0, .011, .019)) * v, .0005, .04)
INST = {  # function, gain, pan, room
    'lead': (nylon, .34, .12, .30), 'pick': (nylon, .17, -.38, .22), 'low': (nylon, .24, -.12, .2), 'mute': (muted, .32, -.30, .10), 'mute2': (muted, .17, .42, .14), 'keys': (keys, .20, .30, .25), 'bell': (lambda f, s, v: marimba(f, .3, .9) * v, .15, .22, .35),
    'bass': (bass, .25, 0, .04), 'pad': (pad, .075, 0, .5), 'na': (drum('na'), .17, .18, .16), 'tin': (drum('tin'), .16, .18, .18), 'te': (drum('te'), .15, .10, .10), 'ge': (drum('ge'), .25, -.08, .08), 'shaker': (shaker, .11, -.42, .08), 'clap': (clap, .10, .25, .22)}

class Song:
    def __init__(self, bpm, beats, loop=True, tail=0, swing=0, human=.007, **balance):
        self.balance = balance                                                 # instrument = factor, so that the tune leads
        self.beat = 60 / bpm; self.loop = loop; self.sec = beats * self.beat + tail; self.swing = swing; self.human = human
        self.takes = {}; self.dry = Ring(self.sec, 2); self.send = Ring(self.sec, 1)
    def note(self, inst, at, pitch, beats=1., v=.7, pan=None, late=0.):
        fn, gain, side, room_ = INST[inst]; f = hz(pitch) if pitch else 0; v = float(np.clip(v * dsp.rng.normal(1, .07), .05, 1))
        frac = at % .5
        if self.swing and abs(frac - .25) < .01: at += self.swing * .25
        t = at * self.beat + dsp.rng.normal(0, self.human) + late
        if not self.loop: t = max(0, t)
        # Three takes of each note at each strength: as varied as it needs to be, and quick to render.
        key = (inst, pitch, round(beats, 2), round(v * 14), int(dsp.rng.integers(3)))
        if key not in self.takes: self.takes[key] = fn(f, max(.12, beats * self.beat), round(v * 14) / 14) * gain * self.balance.get(inst, 1)
        s = self.takes[key]
        if not self.loop: s = s[:max(0, self.dry.n - N(t))]
        if len(s): self.dry.add(t, s, 1, side if pan is None else pan); self.send.add(t, s, room_)
    def line(self, inst, start, notes, v=.7, shift=0):
        """'A4:.5 B4:.5 r:1 D5:2!' ... in beats, r = rest, ! = accent."""
        at = start
        for word in notes.split():
            name, d = word.split(':'); acc = d.endswith('!'); d = float(d.rstrip('!'))
            if name != 'r': self.note(inst, at, name, d * (1.35 if inst in ('lead', 'bell') else 1.05), min(1, v * (1.2 if acc else 1)))
            at += d
        return at
    def chord(self, inst, at, notes, beats, v=.5, roll=.018, down=False):
        ns = notes.split(); ns = ns[::-1] if down else ns
        for i, n in enumerate(ns): self.note(inst, at, n, beats, v * (1 - .05 * i), late=i * roll)
    def render(self, seconds=2.6, tau=.95, bright=4200, fade_out=0):
        ir = room(seconds, tau, bright, 1100, [(.019, .18), (.031, .15), (.047, .12), (.071, .08)]); n = self.dry.n; s = self.send.x[0]
        out = np.stack([signal.fftconvolve(np.tile(s, 2), ir[c])[n:2 * n] if self.loop else signal.fftconvolve(s, ir[c])[:n] for c in range(2)]) * 1.25 + self.dry.x
        x = np.concatenate([out, out], 1) if self.loop else out
        x = np.stack([hp(c, 36) for c in x]); x = x[:, n:] if self.loop else x
        return fade(x, .002, fade_out) if fade_out else x
def piece(name, level, kbps, **more):
    def keep(fn):
        def make():
            from build import loop, once
            song, x = fn(); return (loop if song.loop else once)(name, x, level, kbps, **more)
        make.fn = fn; PIECES[name] = make; return fn
    return keep

# ---------------------------------------------------------------- title: evening on campus, D major, 76 bpm, 20 bars
CHORDS = [  # bass, picked voicing, keys voicing
    ('D3', 'D3 A3 E4 F#4', 'F#3 A3 E4'), ('C#3', 'A3 C#4 E4 F#4', 'E3 A3 C#4'), ('B2', 'B2 A3 D4 F#4', 'F#3 A3 D4'), ('G2', 'G2 B3 D4 F#4', 'B3 D4 A4'),
    ('E2', 'E3 G3 D4 F#4', 'G3 B3 F#4'), ('A2', 'A2 G3 D4 E4', 'G3 D4 E4'), ('F#2', 'F#3 A3 D4 E4', 'A3 D4 F#4'), ('G2', 'G2 B3 D4 E4', 'B3 D4 E4'),
    ('B2', 'B2 F#3 C#4 D4', 'D4 F#4 A4'), ('F#2', 'F#3 A3 C#4 E4', 'C#4 E4 A4'), ('G2', 'G2 B3 D4 F#4', 'B3 D4 F#4'), ('F#2', 'F#3 A3 D4 E4', 'A3 D4 E4'),
    ('E2', 'E3 G3 D4 F#4', 'G3 B3 D4'), ('Bb2', 'Bb2 G3 D4 E4', 'G3 Bb3 E4'), ('A2', 'A2 F#3 D4 E4', 'F#3 D4 A4'), ('A2', 'A2 G3 C#4 E4', 'G3 C#4 E4'),
    ('D3', 'D3 A3 E4 F#4', 'F#3 A3 E4'), ('D3', 'D3 B3 F#4 G4', 'G3 B3 F#4'), ('D3', 'D3 A3 E4 F#4', 'F#3 A3 E4'), ('A2', 'A2 G3 D4 E4', 'G3 D4 E4')]
@piece('title', -21.5, 64)
def title():
    s = Song(76, 80, lead=1.45, pick=.9, keys=.85, bass=1.1); hand = (0, 2, 3, 2, 1, 3, 2, 3)
    for bar, (b, pick, pads) in enumerate(CHORDS):
        at = bar * 4; ns = pick.split(); second = 8 <= bar < 16; thin = bar >= 16
        for i, k in enumerate(hand):
            if thin and i in (1, 5) or bar == 19 and i > 4: continue
            s.note('pick', at + i * .5, ns[k], 1.6, (.62 if i == 0 else .40 + .10 * (i == 4) + .06 * np.sin(bar)) * (.85 if thin else 1))
        s.note('bass', at, b, 2.2, .62); 
        if not thin: s.note('bass', at + 2.5, b, 1.3, .42)
        s.chord('keys', at, pads, 3.7, .46 if second else .34, .022)
        if second or bar in (6, 7): s.chord('pad', at, pads, 4.3, .55 if second else .3, 0)
        if 4 <= bar < 17:                                                          # the drum joins on tiptoe
            soft = .8 if second else .55
            for t, k, v in ((0, 'ge', .55), (1.5, 'te', .28), (2, 'na', .30), (2.75, 'te', .20), (3, 'ge', .30), (3.5, 'tin', .30)): s.note(k, at + t, 'D4', .5, v * soft)
            if bar % 4 == 3:
                for i in range(4): s.note('te', at + 3 + i * .25, 'D4', .25, (.2 + .07 * i) * soft)
    call = 'r:.5 A4:.5 B4:.5 D5:1 E5:.5 F#5:2.5!'
    s.line('lead', 0, call + ' E5:.5 D5:1 B4:1', .66)
    s.line('lead', 8, 'r:.5 A4:.5 B4:.5 D5:1 E5:.5 A5:2! F#5:.5 E5:.5 D5:2', .68)
    s.line('lead', 16, 'r:.5 B4:.5 D5:.5 E5:1 F#5:.5 G5:1.5! F#5:.5 E5:1 D5:.5 E5:1.5', .70)
    s.line('lead', 24, call + ' E5:.5 D5:.5 B4:.5 A4:1.5', .62)
    s.line('lead', 32, 'F#5:1.5! E5:.5 D5:1 C#5:1 A4:2.5 C#5:.5 E5:1 D5:1.5 B4:.5 D5:1 F#5:1 E5:1 D5:.5 A4:2.5', .60)
    s.line('lead', 48, 'G5:1.5! F#5:.5 E5:1 D5:1 Bb4:2 D5:1 E5:1 F#5:3! A5:1 E5:2.5', .64)
    s.line('bell', 48, 'G5:1.5 F#5:.5 E5:1 D5:1 Bb4:2 D5:1 E5:1 F#5:3 A5:1 E5:2', .30)
    s.line('lead', 64, call + ' E5:.5 D5:2', .50); s.line('low', 72, 'r:.5 A3:.5 B3:.5 D4:1 E4:.5 F#4:3', .50)
    return s, s.render()

# ---------------------------------------------------------------- mission groove, B minor to D, 104 bpm, 12 bars, three layers on one clock
GROOVE = [('B2', 'B3 D4 F#4 A4'), ('G2', 'B3 D4 F#4 G4'), ('E2', 'G3 B3 D4 F#4'), ('A2', 'A3 D4 E4 G4')] * 2 + [('E2', 'G3 B3 D4 F#4'), ('F#2', 'A3 C#4 E4 F#4'), ('G2', 'B3 D4 F#4 A4'), ('A2', 'A3 C#4 E4 G4')]
OCT = lambda name, k=1: name[:-1] + str(int(name[-1]) + k)
@piece('mission', -24.5, 64)
def mission():
    s = Song(104, 48, swing=.12, human=.005, lead=1.12)
    for bar, (b, ch) in enumerate(GROOVE):
        at = bar * 4; ns = ch.split()
        for t, d, k, v in ((0, .7, 0, .8), (1.5, .4, 0, .55), (2, .6, 1, .5), (3, .4, 0, .6), (3.5, .4, 0, .5)): s.note('bass', at + t, b if not k else OCT(b), d, v)
        for t, k, v in ((0, 'ge', .8), (.5, 'te', .3), (.75, 'te', .25), (1, 'na', .62), (1.5, 'ge', .4), (1.75, 'te', .28), (2, 'tin', .42), (2.5, 'ge', .62), (3, 'na', .66), (3.5, 'te', .34), (3.75, 'te', .26)): s.note(k, at + t, 'D4', .5, v * (.9 if bar % 2 else 1))
        if bar % 4 == 3:
            for i, k in enumerate(('na', 'te', 'na', 'ge')): s.note(k, at + 3 + i * .25, 'D4', .25, .4 + .1 * i)
        for t, i, v in ((0, 0, .6), (.75, 2, .42), (1.5, 3, .5), (2.25, 2, .4), (2.75, 1, .42), (3.5, 3, .46)): s.note('mute', at + t, ns[i], .5, v)
        s.chord('keys', at + .02, ch, 1.4, .26, .008)
    # The motif in short notes: twice as a question, then a longer way home.
    for start in (0, 16): s.line('lead', start, 'A4:.5 B4:.5 D5:.75 E5:.25 F#5:1! r:1 r:1.5 E5:.5 D5:.5 B4:1 r:.5 B4:.5 D5:.5 E5:.75 F#5:.25 G5:1! F#5:.5 E5:.5 D5:.5 E5:2 r:1.5', .52)
    s.line('lead', 32, 'B4:.5 D5:.5 E5:.75 F#5:.25 G5:1! F#5:1 A5:1.5! F#5:.5 E5:1 C#5:1 D5:.75 E5:.25 F#5:1 D5:1 B4:1 A4:1 C#5:1 E5:1.5 r:.5', .54)
    return s, s.render(1.3, .42)
@piece('mission-hurry', -27, 56)
def mission_hurry():
    s = Song(104, 48, swing=.12, human=.004)
    for bar, (b, ch) in enumerate(GROOVE):
        at = bar * 4; ns = ch.split()
        for i in range(16): s.note('shaker', at + i * .25, '', .2, (.75, .32, .5, .36)[i % 4])
        for t in (.5, 1.5, 2.5, 3.5): s.chord('keys', at + t, ch, .35, .42, .004)
        for i, k in enumerate((0, 2, 1, 3, 2, 3, 1, 2)): s.note('mute2', at + i * .5 + .25, OCT(ns[k]), .3, .5 + .12 * (i % 4 == 0))
        for t in (1, 3): s.note('clap', at + t, '', .2, .55)
    return s, s.render(1.1, .35)
@piece('mission-last', -26.5, 56)
def mission_last():
    """Last seconds: running fingers, one bright note that will not let go, a low pulse on every beat."""
    s = Song(104, 48, human=.004)
    for bar, (b, ch) in enumerate(GROOVE):
        at = bar * 4; top = OCT(ch.split()[-1])
        for i in range(16):
            s.note('te' if i % 4 else 'na', at + i * .25, 'D4', .25, (.62, .30, .42, .34)[i % 4] * (1 + .25 * (i > 11)))
            if i % 2 == 0: s.note('bell', at + i * .25, top if i % 4 else 'A5', .25, .42 + .02 * i)
        for t in range(4): s.note('ge', at + t, 'D4', .5, .75); s.note('low', at + t, b if b[-1] == '3' else OCT(b), .4, .5)
    return s, s.render(1.0, .32)

# ---------------------------------------------------------------- endings
@piece('win', -19.5, 80)
def win():
    s = Song(132, 7, loop=False, tail=1.9)
    s.line('lead', 0, 'A4:.5 B4:.5 D5:.5 E5:.5 F#5:1! A5:1 D6:3!', .85); s.line('bell', 0, 'A4:.5 B4:.5 D5:.5 E5:.5 F#5:1 A5:1 D6:3', .8)
    s.chord('keys', 2, 'G3 B3 D4 F#4', .9, .6, .01); s.chord('keys', 3, 'A3 C#4 E4 G4', .9, .6, .01); s.chord('keys', 4, 'D4 F#4 A4 E5', 3.4, .75, .02); s.chord('pick', 4, 'D3 A3 D4 F#4 A4 E5', 3.4, .9, .022)
    for t, b in ((0, 'D3'), (2, 'G2'), (3, 'A2'), (4, 'D2')): s.note('bass', t, b, 1 if t < 4 else 3, .8)
    for t, k, v in ((0, 'ge', .7), (.5, 'te', .4), (1, 'na', .6), (1.5, 'te', .5), (2, 'ge', .8), (2.5, 'na', .6), (3, 'na', .6), (3.25, 'te', .5), (3.5, 'na', .7), (3.75, 'te', .6), (4, 'ge', 1), (4, 'na', .8)): s.note(k, t, 'D4', .5, v)
    return s, s.render(2.2, .8, fade_out=.9)
@piece('lose', -22, 72)
def lose():
    s = Song(84, 6, loop=False, tail=1.8, lead=1.5, keys=.85, bass=1.2)
    s.line('lead', 0, 'F#5:.5 E5:.5 D5:.5 B4:.75 Bb4:.75 A4:3', .62); s.chord('keys', 0, 'G3 B3 D4 F#4', 1.4, .5, .02); s.chord('keys', 1.5, 'G3 Bb3 D4 E4', 1.4, .5, .02); s.chord('keys', 3, 'F#3 A3 D4 E4', 3, .5, .04); s.chord('pick', 3, 'D3 A3 E4 F#4', 3, .5, .05)
    for t, b in ((0, 'G2'), (1.5, 'Bb2'), (3, 'D2')): s.note('bass', t, b, 1.4 if t < 3 else 3, .6)
    for t, k, v in ((0, 'ge', .5), (1.5, 'ge', .4), (3, 'ge', .6), (2.5, 'te', .3)): s.note(k, t, 'D4', .5, v)
    return s, s.render(2.2, .8, fade_out=.9)

# ---------------------------------------------------------------- rare pieces while walking around
@piece('day', -29, 48)
def day():
    s = Song(82, 48, loop=False, tail=3.2, human=.011)
    for bar, (b, ch) in enumerate((('G2', 'G3 B3 D4 F#4'), ('F#2', 'F#3 A3 D4 E4'), ('E2', 'E3 B3 D4 F#4'), ('D3', 'D3 A3 E4 F#4'), ('G2', 'G3 B3 D4 A4'), ('A2', 'A3 D4 E4 G4'), ('B2', 'B3 D4 F#4 A4'), ('E2', 'G3 B3 D4 F#4'), ('G2', 'G3 B3 D4 F#4'), ('A2', 'A3 C#4 E4 F#4'), ('D3', 'D3 A3 E4 F#4'), ('D3', 'D3 A3 D4 A4'))):
        at = bar * 4; ns = ch.split()
        for t, k, v in ((0, 0, .55), (1, 1, .36), (1.5, 2, .40), (2.5, 3, .42), (3, 2, .30)):
            if bar < 11 or t < 2: s.note('pick', at + t, ns[k], 2.4, v)
        s.note('bass', at, b, 3, .42)
        if bar % 2 == 0: s.chord('keys', at, ' '.join(ns[1:]), 5, .26, .03)
    s.line('lead', 4, 'r:.5 A4:.5 B4:.5 D5:1 E5:.5 F#5:3', .52); s.line('lead', 16, 'r:.5 A4:.5 B4:.5 D5:1 E5:.5 A5:2.5 F#5:.5 E5:2', .54); s.line('bell', 27, 'D5:.5 F#5:.5 A5:2', .30)
    s.line('lead', 32, 'B4:.5 D5:.5 E5:1 F#5:2 E5:1 C#5:1 A4:2 A4:.5 B4:.5 D5:3', .48)
    return s, s.render(3, 1.1, fade_out=2.2)
@piece('night', -30, 48)
def night():
    s = Song(60, 36, loop=False, tail=4.5, human=.014, lead=1.9, bell=1.6, pad=.6, keys=.85, bass=1.2)
    for bar, (b, ch) in enumerate((('B2', 'F#3 A3 C#4 D4'), ('G2', 'F#3 B3 D4 A4'), ('D3', 'F#3 A3 E4'), ('F#2', 'E3 A3 C#4'), ('G2', 'F#3 A3 B3 D4'), ('Bb2', 'G3 D4 E4'), ('A2', 'F#3 D4 E4'), ('A2', 'G3 C#4 E4'), ('D3', 'F#3 A3 E4'))):
        s.chord('keys', bar * 4, ch, 4.6, .40, .055); s.chord('pad', bar * 4, ch, 4.7, .50, 0); s.note('bass', bar * 4, b, 3.8, .36)
        if bar % 2: s.note('pick', bar * 4 + 2.5, ch.split()[-1], 2, .28)
    s.line('lead', 4, 'r:1 A4:1 B4:1 D5:1.5 E5:.5 F#5:4', .40); s.line('lead', 17, 'E5:1 D5:1 B4:1 D5:2 E5:1 F#5:3', .38); s.line('bell', 29, 'A4:1 B4:1 D5:1 E5:1 F#5:3', .24)
    return s, s.render(3.6, 1.4, 3000, fade_out=3)
