"""Renders every sound into public/audio (MP3, the one format all browsers decode) and writes sounds.json.
   python tools/audio/build.py [bank] [beds] [music] [name ...]   nothing = everything. Needs ffmpeg.
   A single one-shot by name renders only that one; the others come from the last run (CACHE)."""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import dsp
from dsp import SR, N, db, lufs, seed
OUT = os.path.join(os.path.dirname(__file__), '../../public/audio/'); INDEX = OUT + 'sounds.json'
CACHE = 'E:/mitgame/tmp/audio/takes/'; PAD, MARK = .25, .1                                      # loops carry a wrapped quarter second at both ends; banks start with a click at MARK

def hit(x):
    """Loudness of the loudest 50 ms."""
    y = np.atleast_2d(x); from scipy import signal
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], np.pad(y, ((0, 0), (0, N(.05)))))
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y); c = np.cumsum(np.pad((y ** 2).sum(0), (1, 0))); n = N(.05)
    return -.691 + 10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-12)
def encode(name, x, kbps):
    x = np.atleast_2d(x); ch = len(x); path = OUT + name + '.mp3'
    pcm = np.clip(x.T, -1, 1).astype('<f4').tobytes()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(ch), '-i', '-', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', f'{kbps}k', '-compression_level', '2',
                    *(['-joint_stereo', '1'] if ch == 2 else []), '-id3v2_version', '0', path], input=pcm, check=True)
    data = open(path, 'rb').read(); return dict(f=name + '.mp3', h=hashlib.sha1(data).hexdigest()[:8], b=len(data))
def takes_of(job):
    from sfx import SOUNDS
    key, again = job; path = CACHE + key + '.npy'
    if not again and os.path.exists(path): return [(x, h) for x, h in np.load(path, allow_pickle=True)]
    seed(key); takes = []
    for _ in range(SOUNDS[key]['n']):
        x = np.asarray(SOUNDS[key]['fn']()); x = x * (.8 / np.abs(x).max()); takes.append((x.astype('f4'), hit(x)))
    box = np.empty((len(takes), 2), object)
    for i, (x, h) in enumerate(takes): box[i, 0] = x; box[i, 1] = h
    os.makedirs(CACHE, exist_ok=True); np.save(path, box); return takes
def bank(pool, name, late, kbps, again):
    from sfx import SOUNDS
    at = .3; parts = [(MARK, np.ones(12) * .9)]; table = {}
    keys = [k for k, s in SOUNDS.items() if s['late'] == late]
    for key, takes in zip(keys, pool.map(takes_of, [(k, not again or k in again) for k in keys])):
        table[key] = dict(g=[], s=[])
        for x, h in takes:
            table[key]['g'].append(round(db(SOUNDS[key]['level'] - h), 4)); table[key]['s'].append([round(at, 4), round(len(x) / SR, 4)])
            parts.append((at, x)); at += len(x) / SR + .06
    return dict(encode(name, dsp.mix(at + .1, *parts), kbps), sec=round(at, 1), mark=MARK, sounds=table)
def loop(name, x, level, kbps, **more):
    """x: one full turn; level: LUFS at gain 1."""
    x = np.atleast_2d(x); x = x * (.8 / np.abs(x).max()); g = db(level - lufs(np.concatenate([x, x], 1))); p = N(PAD)
    return dict(encode(name, np.concatenate([x[:, -p:], x, x[:, :p]], 1), kbps), g=round(g, 4), pad=PAD, len=round(x.shape[1] / SR, 6), **more)
def once(name, x, level, kbps, **more):
    x = np.atleast_2d(x); x = x * (.8 / np.abs(x).max()); return dict(encode(name, x, kbps), g=round(db(level - lufs(x)), 4), pad=0, len=round(x.shape[1] / SR, 3), **more)

def make(job):
    kind, name = job; import beds, music
    seed(name); return {'loops': beds.BEDS, 'music': music.PIECES}[kind][name]()

if __name__ == '__main__':
    import beds, music
    os.makedirs(OUT, exist_ok=True); want = set(sys.argv[1:]); index = json.load(open(INDEX)) if os.path.exists(INDEX) else dict(banks={}, loops={}, music={})
    with ProcessPoolExecutor(3) as pool:
        items = dict(loops=beds.BEDS, music=music.PIECES)
        jobs = [(k, n) for k, v in items.items() for n in v if not want or want & {n, {'loops': 'beds'}.get(k, k)}]; made = pool.map(make, jobs)
        from sfx import SOUNDS
        single = want & set(SOUNDS)
        if not want or 'bank' in want or single: index['banks'] = dict(first=bank(pool, 'first', False, 64, single), later=bank(pool, 'later', True, 48, single))
        for (kind, name), entry in zip(jobs, made): index[kind][name] = entry
    for kind in items: index[kind] = {n: index[kind][n] for n in items[kind] if n in index[kind]}
    json.dump(index, open(INDEX, 'w', newline='\n'), separators=(',', ':'))
    sizes = {k: sum(v['b'] for v in index[k].values()) for k in index}; print({k: f'{v / 1000:.0f} kB' for k, v in sizes.items()}, f'total {sum(sizes.values()) / 1e6:.2f} MB', 'first bank', index['banks']['first']['b'] // 1000, 'kB')
