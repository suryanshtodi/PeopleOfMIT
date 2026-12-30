"""Synthesis helpers shared by sfx.py, beds.py and music.py. Everything is mono float arrays at SR; stereo is shape (2, n)."""
from functools import lru_cache
import numpy as np
from scipy import signal
SR = 44100
rng = np.random.default_rng(7)

def seed(name):
    """Every sound gets its own repeatable random numbers, so that rebuilding one never changes another."""
    global rng
    rng = np.random.default_rng(sum((i + 1) * ord(c) * 7919 for i, c in enumerate(name)))
    return rng

N = lambda sec: int(round(sec * SR))
T = lambda sec: np.arange(N(sec)) / SR
db = lambda v: 10 ** (v / 20)
def mix(n, *parts):
    """parts: (seconds, signal[, gain])"""
    out = np.zeros(n if isinstance(n, int) else N(n))
    for at, s, *g in parts:
        i = max(0, N(at))
        if i >= len(out): continue
        s = s[:len(out) - i]
        out[i:i + len(s)] += s * (g[0] if g else 1)
    return out
def fade(x, a=.002, b=.01):
    x = x.copy(); na, nb = max(1, N(a)), max(1, N(b))
    x[..., :na] *= np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    x[..., -nb:] *= np.cos(np.linspace(0, np.pi / 2, nb)) ** 2
    return x
def env(sec, points):
    t, v = zip(*points)
    return np.interp(T(sec), t, v)
def decay(sec, tau, attack=.0008):
    t = T(sec)
    return (1 - np.exp(-t / attack)) * np.exp(-t / tau)

# ---- filters
near = lambda f: min(2 ** (round(np.log2(f) * 36) / 36), SR * .49)            # corners in steps of a third of a semitone, so that designs repeat
@lru_cache(None)
def design(order, corners, kind): return signal.butter(order, corners, kind, fs=SR, output='sos')
def bp(x, lo, hi, order=2): return signal.sosfilt(design(order, (near(lo), near(hi)), 'band'), x)
def lp(x, f, order=2): return signal.sosfilt(design(order, near(f), 'low'), x)
def hp(x, f, order=2): return signal.sosfilt(design(order, near(f), 'high'), x)
def peak(x, f, q, gain):
    a = 10 ** (gain / 40); w = 2 * np.pi * f / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    return signal.lfilter([1 + al * a, -2 * c, 1 - al * a], [1 + al / a, -2 * c, 1 - al / a], x)

# ---- sources
def noise(sec): return rng.standard_normal(N(sec))
def modes(sec, freqs, taus, amps, jitter=.0, attack=.0006):
    """Struck object: a sum of decaying sines."""
    t = T(sec); out = np.zeros(len(t))
    for f, tau, a in zip(freqs, taus, amps):
        f = f * (1 + jitter * rng.uniform(-1, 1))
        if f < SR * .45: out += a * np.exp(-t / tau) * np.sin(2 * np.pi * f * t + rng.uniform(0, .6))
    return out * (1 - np.exp(-t / attack))
def sweep(sec, points, harmonics=(1,), phase=0):
    """Tone along (time, frequency) points."""
    f = env(sec, points); p = 2 * np.pi * np.cumsum(f) / SR + phase
    return sum(a * np.sin(p * (k + 1)) * (f * (k + 1) < SR * .45) for k, a in enumerate(harmonics))
def bubble(f0, sec=.05, rise=.15, tau=.012):
    """A drop falling into water: a short rising sine (Minnaert resonance)."""
    t = T(sec); p = 2 * np.pi * f0 * (t + rise * t * t / (2 * tau))
    return np.sin(p) * np.exp(-t / tau) * (1 - np.exp(-t / .0006))
def grains(sec, rate, make, level=lambda: rng.lognormal(0, .8), shape=None):
    """Random short events; shape(t) thins them out. Not circular."""
    out = np.zeros(N(sec))
    for at in rng.uniform(0, sec, rng.poisson(rate * sec)):
        if shape and rng.random() > shape(at): continue
        g = make(); i = N(at); g = g[:len(out) - i]; out[i:i + len(g)] += g * level()
    return out

# ---- loops: everything is written around a circle, so there is no seam to hide
class Ring:
    def __init__(self, sec, ch=1): self.n = N(sec); self.sec = sec; self.x = np.zeros((ch, self.n)); self.ch = ch
    def add(self, at, s, gain=1, pan=0):
        """pan -1..1, equal power. at in seconds, any value."""
        idx = (int(round(at * SR)) + np.arange(len(s))) % self.n
        g = [gain] if self.ch == 1 else [gain * np.cos((pan + 1) * np.pi / 4) * 1.414, gain * np.sin((pan + 1) * np.pi / 4) * 1.414]
        for c, k in enumerate(g):
            if len(s) <= self.n: self.x[c, idx] += s * k
            else: np.add.at(self.x[c], idx, s * k)
    def noise(self, shape, gain=1, wide=1, envelope=None):
        """Periodic noise whose spectrum follows shape(f) (amplitude). wide 0 = same in both ears."""
        f = np.fft.rfftfreq(self.n, 1 / SR); a = shape(np.maximum(f, 1))
        a[0] = 0; common = None
        for c in range(self.ch):
            s = a * np.exp(1j * rng.uniform(0, 2 * np.pi, len(f)))
            if common is None: common = s
            y = np.fft.irfft(s * np.sqrt(wide) + common * np.sqrt(1 - wide) if c else s, self.n)
            y /= np.sqrt(np.mean(y ** 2)) + 1e-12
            self.x[c] += y * gain * (1 if envelope is None else envelope)
    def filter(self, fn):
        """Any filter, run twice around so that its memory matches at the seam."""
        self.x = np.stack([fn(np.concatenate([c, c]))[self.n:] for c in self.x])
def slow(n, cycles, lo=0, hi=1, power=1):
    """Smooth periodic random curve of n samples with about `cycles` waves."""
    k = np.arange(1, cycles + 1); t = np.arange(n) / n * 2 * np.pi
    y = sum(rng.normal() * np.cos(i * t + rng.uniform(0, 6.283)) / np.sqrt(i) for i in k)
    y = (y - y.min()) / (np.ptp(y) + 1e-9)
    return lo + (hi - lo) * y ** power
def curve(points):
    """Spectrum shape from (Hz, dB) points, straight lines on a log axis."""
    f, g = zip(*points); lf = np.log(f)
    return lambda x: db(np.interp(np.log(x), lf, g))

# ---- strings and rooms
def pluck(freq, sec, bright=.5, tau=1.2, pick=.18, level=1.):
    """Extended Karplus-Strong, computed one period at a time. tau: decay of the fundamental in seconds."""
    period = SR / freq; s = .5 * (1 - bright) * .9 + .03                 # loop low-pass (1-s, s)
    d = period - s; k = int(d); fr = d - k
    a0, a1, a2 = (1 - fr) * (2 - fr) / 2, fr * (2 - fr), -fr * (1 - fr) / 2   # quadratic interpolation
    g = 10 ** (-3 / (freq * tau * 2.3))
    loop = np.convolve([a0, a1, a2], [1 - s, s]) * g
    n = N(sec); burst = np.zeros(n); m = int(period) + 1
    b = rng.uniform(-1, 1, m); b = lp(np.concatenate([b, b]), 900 + 9000 * bright * level, 1)[m:]
    burst[:m] = b - b.mean()
    c = max(1, int(period * pick)); burst[c:] -= burst[:-c] * .9 if c < n else 0
    y = np.concatenate([np.zeros(k + 3), burst])                          # y[i] = burst[i] + sum loop[j] * y[i - k - j]
    for i in range(k + 3, len(y), k):
        e = min(i + k, len(y)); y[i:e] += sum(c * y[i - k - j:e - k - j] for j, c in enumerate(loop))
    y = y[k + 3:]
    return fade(y / (np.abs(y[:N(.2)]).max() + 1e-9) * level, .0008, min(.08, sec * .3))
def room(sec, tau, bright=5000, dark=1200, early=(), width=1., predelay=.012):
    """Stereo impulse response: a few early taps and a tail that gets duller as it fades."""
    n = N(sec); t = np.arange(n) / SR; out = []
    for c in range(2):
        x = rng.standard_normal(n); hi, lo = lp(x, bright, 1), lp(x, dark, 1)
        y = (hi * np.exp(-t / (tau * .45)) + lo * 1.6 * np.exp(-t / tau)) * (1 - np.exp(-t / .012))
        y = np.concatenate([np.zeros(N(predelay)), y])[:n] / np.sqrt(np.sum(y ** 2))
        for at, g in early: y[N(at * (1 + .07 * c * width))] += g
        out.append(hp(y, 90, 1))
    return np.stack(out)
def wet(x, ir): return np.stack([signal.fftconvolve(x if x.ndim == 1 else x[c], ir[c]) for c in range(2)])

# ---- loudness (ITU-R BS.1770)
def lufs(x, gate=True):
    x = np.atleast_2d(x)
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x)
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y)
    n, h = N(.4), N(.1)
    if x.shape[1] < n: y = np.pad(y, ((0, 0), (0, n - x.shape[1])))
    c = np.cumsum(np.pad((y ** 2).sum(0), (1, 0)))
    p = (c[n::h] - c[:-n:h][:len(c[n::h])]) / n
    if not gate: return -.691 + 10 * np.log10(p + 1e-12)              # curve of 400 ms windows
    p = p[p > 10 ** ((-70 + .691) / 10)]
    if not len(p): return -99.
    p = p[p > p.mean() * .1]
    return float(-.691 + 10 * np.log10(p.mean()))
def to_lufs(x, target, ceiling=.95):
    y = x * db(target - lufs(x)); m = np.abs(y).max()
    return y if m <= ceiling else np.tanh(y / ceiling * .98) * ceiling    # only a few stray peaks may touch this
