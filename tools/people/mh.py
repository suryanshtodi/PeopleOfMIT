"""MakeHuman base mesh and targets (CC0 data shipped with MPFB) as plain numpy. Metres, y up, facing +z, feet on y = 0."""
import gzip, json, os
from functools import lru_cache
import numpy as np

DATA = os.environ.get('MH_DATA', 'E:/mitgame/tmp/people/src/mpfb/data')

@lru_cache(None)
def base():
    """verts (n,3), uvs (m,2), groups {name: [(vertex indices, uv indices), ...]}"""
    v, t, groups, g = [], [], {}, None
    for line in open(DATA + '/3dobjs/base.obj'):
        a = line.split()
        if not a: continue
        if a[0] == 'v': v.append([float(x) for x in a[1:4]])
        elif a[0] == 'vt': t.append([float(x) for x in a[1:3]])
        elif a[0] == 'g': g = groups.setdefault(a[1], [])
        elif a[0] == 'f':
            q = [p.split('/') for p in a[1:]]
            g.append(([int(p[0]) - 1 for p in q], [int(p[1]) - 1 for p in q]))
    return np.array(v), np.array(t), groups

@lru_cache(None)
def target(path):
    n = len(base()[0]); d = np.zeros((n, 3))
    with gzip.open(f'{DATA}/targets/{path}.target.gz', 'rt') as f:
        for line in f:
            if line.startswith('#') or not line.strip(): continue
            i, x, y, z = line.split()[:4]
            d[int(i)] = float(x), float(y), float(z)
    return d

def _tri(x, names):
    """0..1 with 0.5 as the average to blend weights of (min, average, max)."""
    return {names[0]: max(0, 1 - 2 * x), names[1]: 1 - abs(2 * x - 1), names[2]: max(0, 2 * x - 1)}

def shape(sex, muscle=.5, weight=.5, height=.5, proportions=.5, race=(.25, .55, .2), cup=.5, firmness=.55, extra=None):
    """A young adult. race = weights of (asian, caucasian, african); extra = {target path: weight}. MakeHuman units (dm), helpers included."""
    v = base()[0].copy()
    for name, w in zip(('asian', 'caucasian', 'african'), race):
        if w: v += w * target(f'macrodetails/{name}-{sex}-young')
    M = _tri(muscle, ('minmuscle', 'averagemuscle', 'maxmuscle')); W = _tri(weight, ('minweight', 'averageweight', 'maxweight'))
    H = {'minheight': max(0, 1 - 2 * height), 'maxheight': max(0, 2 * height - 1)}
    P = {'uncommonproportions': max(0, 1 - 2 * proportions), 'idealproportions': max(0, 2 * proportions - 1)}
    C = _tri(cup, ('mincup', 'averagecup', 'maxcup')); F = _tri(firmness, ('minfirmness', 'averagefirmness', 'maxfirmness'))
    def add(path, w):
        nonlocal v
        if w > 1e-6 and os.path.exists(f'{DATA}/targets/{path}.target.gz'): v = v + w * target(path)
    for m, a in M.items():
        for w, b in W.items():
            if a * b < 1e-6: continue
            add(f'macrodetails/universal-{sex}-young-{m}-{w}', a * b)
            for h, c in H.items(): add(f'macrodetails/height/{sex}-young-{m}-{w}-{h}', a * b * c)
            for p, c in P.items(): add(f'macrodetails/proportions/{sex}-young-{m}-{w}-{p}', a * b * c)
            if sex == 'female':
                for c, x in C.items():
                    for f, y in F.items(): add(f'breast/female-young-{m}-{w}-{c}-{f}', a * b * x * y)
    for path, w in (extra or {}).items(): v = v + w * target(path)
    return v

@lru_cache(None)
def rig():
    return json.load(open(DATA + '/rigs/standard/rig.game_engine.json'))

def group_verts(name):
    return sorted({i for q, _ in base()[2][name] for i in q})

def ground(v):
    """Lowest point of the feet."""
    return v[group_verts('joint-ground')].mean(0)[1]

def metres(v):
    v = v.copy(); v[:, 1] -= ground(v); return v * .1

def joints(v):
    """Rest position of every bone's head and tail: {bone: (head, tail)}."""
    def at(d):
        s = d['strategy']
        if s == 'CUBE': return v[group_verts(d['cube_name'])].mean(0)
        if s == 'MEAN': return v[d['vertex_indices']].mean(0)
        if s == 'VERTEX': return v[d['vertex_index']]
        raise KeyError(s)
    return {n: (at(b['head']), at(b['tail'])) for n, b in rig().items()}

@lru_cache(None)
def weights():
    """(n, bones) dense skin weights and the bone names in order."""
    w = json.load(open(DATA + '/rigs/standard/weights.game_engine.json'))['weights']; names = list(rig())
    a = np.zeros((len(base()[0]), len(names)))
    for k, n in enumerate(names):
        for i, x in w.get(n, []): a[int(i), k] = x
    s = a.sum(1, keepdims=True)
    return a / np.where(s > 0, s, 1), names
