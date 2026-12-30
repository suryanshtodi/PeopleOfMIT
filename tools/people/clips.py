"""Mesh2Motion clips (CC0) -> bone rotations of our skeleton. Both skeletons use the same bone names; every bone takes over the world orientation of its source bone,
so one set of clips fits all bodies. Result: E:/mitgame/tmp/people/clips.npz-like dict via load_all(); pack.py writes the shipped file."""
import json, numpy as np, os
import mh, cut
SRC = os.environ.get('M2M', 'E:/mitgame/tmp/people/clips/human/')
BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'] + [b + s for s in ('_l', '_r') for b in ('clavicle', 'upperarm', 'lowerarm', 'hand')] + [b + s for s in ('_l', '_r') for b in ('thigh', 'calf', 'foot', 'ball')] + \
        [f'{f}_0{i}{s}' for s in ('_l', '_r') for f in ('thumb', 'index', 'middle', 'ring', 'pinky') for i in (1, 2, 3)]
RIG = mh.rig(); PARENT = [BONES.index(RIG[b]['parent']) if RIG[b]['parent'] in BONES else -1 for b in BONES]

def qmul(a, b):
    x, y, z, w = np.moveaxis(a, -1, 0); X, Y, Z, W = np.moveaxis(b, -1, 0)
    return np.stack([w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W, w * W - x * X - y * Y - z * Z], -1)
def qinv(q): return q * np.array([-1, -1, -1, 1])
def qrot(q, v): u = q[..., :3]; t = 2 * np.cross(u, v); return v + q[..., 3:] * t + np.cross(u, t)
def qmin(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); q = np.append(np.cross(a, b), 1 + a @ b); return q / np.linalg.norm(q)
def qaxis(axis, deg): a = np.asarray(axis, float); a = a / np.linalg.norm(a); h = np.radians(deg) / 2; return np.append(a * np.sin(h), np.cos(h))

def read(name, folder=SRC):
    j = json.load(open(folder + name + '.json')); size = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}
    acc = lambda i: np.array(j['data'][i], float).reshape(-1, size[j['accessors'][i]['type']])
    nodes = j['nodes']; par = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}; tracks = {}; end = 0
    for a in (j.get('animations') or [])[:1]:
        for c in a['channels']:
            s = a['samplers'][c['sampler']]; t = acc(s['input'])[:, 0]; end = max(end, t[-1]); tracks[c['target']['node'], c['target']['path']] = (t, acc(s['output']), s.get('interpolation'))
    return nodes, par, tracks, end

def sample(track, t):
    k, v, how = track; i = np.clip(np.searchsorted(k, t, 'right') - 1, 0, len(k) - 1); a = v[i]
    if how == 'STEP' or len(k) == 1: return a
    n = np.minimum(i + 1, len(k) - 1); f = np.clip((t - k[i]) / np.maximum(k[n] - k[i], 1e-9), 0, 1)[:, None]; b = v[n]
    if v.shape[1] == 4: b = b * np.where((a * b).sum(1) < 0, -1, 1)[:, None]
    r = a + (b - a) * f; return r / np.linalg.norm(r, axis=1, keepdims=True) if v.shape[1] == 4 else r

def world(nodes, par, tracks, t):
    """World rotation and position of every named node at the times t."""
    out = {}
    def go(i):
        if i in out: return out[i]
        n = nodes[i]; tr, rot = tracks.get((i, 'translation')), tracks.get((i, 'rotation'))
        p = sample(tr, t) if tr else np.tile(n.get('translation', [0, 0, 0]), (len(t), 1)).astype(float); q = sample(rot, t) if rot else np.tile(n.get('rotation', [0, 0, 0, 1]), (len(t), 1)).astype(float)
        if i in par: Q, P = go(par[i]); q, p = qmul(Q, q), P + qrot(Q, p)
        out[i] = (q, p); return out[i]
    return {n['name']: go(i) for i, n in enumerate(nodes) if 'name' in n}

_n, _p, _t, _e = read('rest-pose'); REST = {k: (q[0], p[0]) for k, (q, p) in world(_n, _p, _t, np.zeros(1)).items()}
def skeleton(sex):
    """Rest joints (n,3) and rest frames (n,4) of a body in its own rest pose."""
    J = mh.joints(cut.body(sex)); P = np.array([J[b][0] for b in BONES]); F = []
    for i, b in enumerate(BONES):
        S = REST[b][0]; base = b[:-2] if b[-2:] in ('_l', '_r') else b
        if base in ('pelvis', 'head', 'foot', 'ball', 'clavicle', 'spine_01', 'spine_02', 'spine_03', 'neck_01'): F.append(S); continue
        if base == 'hand': k = BONES.index('lowerarm' + b[-2:]); F.append(qmul(qmul(F[k], qinv(REST['lowerarm' + b[-2:]][0])), S)); continue
        kid = [c for c in range(len(BONES)) if PARENT[c] == i]; d = (P[kid[0]] if kid else J[b][1]) - P[i]; F.append(qmul(qmin(qrot(S, np.array([0, 1., 0])), d), S))
    return P, np.array(F)

def convert(name, fps=30, t0=0, t1=None):
    """{q: (frames, bones, 4) rotations local to the parent, p: pelvis position relative to rest in leg lengths, fps, loop length}"""
    nodes, par, tracks, end = read(name); end = min(end, t1 or end); n = max(2, round((end - t0) * fps) + 1); t = np.linspace(t0, end, n); W = world(nodes, par, tracks, t); leg = REST['thigh_l'][1][1] - REST['foot_l'][1][1]
    q = np.stack([W[b][0] if PARENT[i] < 0 else qmul(qinv(W[BONES[PARENT[i]]][0]), W[b][0]) for i, b in enumerate(BONES)], 1)
    for i in range(1, n): q[i] *= np.where((q[i] * q[i - 1]).sum(1) < 0, -1, 1)[:, None]
    p = (W['pelvis'][1] - REST['pelvis'][1]) / leg
    return dict(q=q, p=p, fps=(n - 1) / (end - t0), name=name)

def pose(clip, sex, frame, skel=None):
    """Bone matrices: rotation (n,4) and translation (n,3) that move rest vertices."""
    P, F = skel or skeleton(sex); leg = P[BONES.index('thigh_l')][1] - P[BONES.index('foot_l')][1]; W = np.zeros((len(BONES), 4)); X = np.zeros((len(BONES), 3))
    for i, k in enumerate(PARENT):
        if k < 0: W[i] = clip['q'][frame, i]; X[i] = P[i] + clip['p'][frame] * leg
        else: W[i] = qmul(W[k], clip['q'][frame, i]); X[i] = X[k] + qrot(W[k], qrot(qinv(F[k]), P[i] - P[k]))
    R = qmul(W, qinv(F)); return R, X - qrot(R, P), X

def gait(clip, sex='male'):
    """Ground speed in m/s from the feet that stand, for clips that walk on the spot."""
    sk = skeleton(sex); f, b = [BONES.index(x) for x in ('foot_l', 'foot_r')], [BONES.index(x) for x in ('ball_l', 'ball_r')]
    X = np.array([pose(clip, sex, i, sk)[2] for i in range(len(clip['q']))]); v = []
    for k in b + f:
        y = X[:, k, 1]; low = y < y.min() + .012; dz = -np.gradient(X[:, k, 2]) * clip['fps']; v += list(dz[low & (dz > .3)])
    return float(np.median(v)) if v else 0.

if __name__ == '__main__':
    for c in ('walk', 'walk-relaxed', 'walk-female', 'walk-formal', 'walk-happy', 'texting-walk', 'walk-carry', 'jog', 'sprint', 'run-female', 'walk-large'):
        k = convert(c); print(c, len(k['q']), 'frames', round((len(k['q']) - 1) / k['fps'], 3), 's', 'speed', round(gait(k), 2), 'loop error', np.abs(np.abs((k['q'][0] * k['q'][-1]).sum(1)) - 1).max().round(4))
