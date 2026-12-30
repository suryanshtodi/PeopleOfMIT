"""Dogs and cats: python animals.py -> dog.glb, cat.glb, fur.webp, animals.bin. Mesh, texture and clips come from Mesh2Motion (CC0); proportions are changed here to a campus dog and a cat."""
import json, struct, numpy as np
from PIL import Image
import glb
from clips import qmul, qinv, qrot, read, world
T = 'E:/mitgame/tmp/people/clips/'; DROP = ('root', 'mouth_tip', 'head_tip', 'nose', 'chest_tip', 'stomach_tip', 'ear_tip_l', 'ear_tip_r')
j = json.load(open(T + 'models/dog.json')); size = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}; acc = lambda i: np.array(j['data'][i], float).reshape(-1, size[j['accessors'][i]['type']]); nodes = j['nodes']; par = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}; name = [n.get('name') for n in nodes]
def chain(i): return chain(par[i]) + [i] if i in par else [i]
bones = [i for i in range(len(nodes)) if i in j['skins'][0]['joints'] and name[i] not in DROP]; bones.sort(key=lambda i: len(chain(i))); N = [name[i] for i in bones]; up = lambda i: next((k for k in reversed(chain(i)[:-1]) if k in bones), None); PAR = [bones.index(up(i)) if up(i) is not None else -1 for i in bones]
rest = world(*read('rest-pose', T + 'fox/')[:2], {}, np.zeros(1)); F = np.array([rest[n][0][0] for n in N]); own = world(nodes, par, {}, np.zeros(1)); P = np.array([own[n][1][0] for n in N])
p = j['meshes'][0]['primitives'][0]['attributes']; V, NOR, UV, JO, WE = [acc(p[k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0')]; TRI = acc(j['meshes'][0]['primitives'][0]['indices']).astype(int).reshape(-1, 3); W = np.zeros((len(V), len(N)))
for k in range(4):
    for a in range(len(V)):
        i = j['skins'][0]['joints'][int(JO[a, k])]
        while i not in bones and i in par: i = par[i]
        W[a, bones.index(i) if i in bones else 0] += WE[a, k]
leg = np.array([('leg' in n) and 'pelvis' not in n and 'shoulder' not in n and 'upper' not in n for n in N]); head = np.array([n.startswith(('head', 'ear', 'mouth')) for n in N]); tail = np.array([n.startswith('tail') for n in N]); hx = P[N.index('head')]
def reshape(kind):
    def f(x, w):
        x = x.copy(); lw, hw, tw = w @ leg, w @ head, w @ tail; belly = .62; g = 1.42 if kind == 'dog' else 1.22; low = np.minimum(x[:, 1], belly)
        for s in (-1, 1):                               # thinner legs around their own axis
            for front in (True, False): m = (np.sign(x[:, 0]) == s) & ((x[:, 2] > -.2) == front); ax = np.abs(P[[N.index(('front' if front else 'back') + '_leg_lower_l')]])[0, 0] * s; k = lw * m * (.24 if kind == 'dog' else .34); x[:, 0] += (ax - x[:, 0]) * k * .8
        x[:, 1] += (g - 1) * low; lift = (g - 1) * belly; c = hx + [0, lift, 0]; hs = .80 if kind == 'dog' else .88; x += (c - x) * (1 - hs) * hw[:, None]
        body = 1 - lw - hw - tw; x[:, 0] *= 1 - .16 * np.clip(body, 0, 1) * np.clip((P[N.index('spine_1')][2] + .9 - x[:, 2]), .2, 1); z0 = hx[2] + .12
        if kind == 'cat':
            m = np.clip((x[:, 2] - z0) / .25, 0, 1) * hw; x[:, 2] -= m * (x[:, 2] - z0) * .80; x[:, 0] *= 1 + .26 * m; e = (w @ np.array([n.startswith('ear') for n in N])); x[:, 1] -= e * (x[:, 1] - c[1] - .26).clip(0) * .5; t0 = P[N.index('tail_1')] + [0, lift, 0]; x += tw[:, None] * (x - t0) * [-.45, .25, .55]
        else: x[:, 2] += hw * (x[:, 2] - z0).clip(0) * .10
        return x
    k = (.30 if kind == 'dog' else .145); return f(V, W) * k, f(P, np.eye(len(N))) * k
def normals(v):
    key = np.unique(np.round(V * 1e4), axis=0, return_inverse=True)[1].ravel(); n = np.zeros((key.max() + 1, 3)); f = np.cross(v[TRI[:, 1]] - v[TRI[:, 0]], v[TRI[:, 2]] - v[TRI[:, 0]])
    for i in range(3): np.add.at(n, key[TRI[:, i]], f)
    n = n[key]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
def boxes(v, q):
    out = []                                            # centre and half size of what each bone moves, in the bone's own frame
    for i in range(len(N)):
        m = W[:, i] > .5; x = qrot(qinv(F[i]), v[m] - q[i]) if m.any() else np.zeros((1, 3)); out.append(np.round([*(x.max(0) + x.min(0)) / 2, *(x.max(0) - x.min(0)) / 2], 4).tolist() if m.any() else None)
    return out
R = {}
for kind in ('dog', 'cat'):
    v, q = reshape(kind); low = v[:, 1].min(); v[:, 1] -= low; q[:, 1] -= low; n = normals(v); lv = glb.levels({kind: dict(pos=v, nor=n, uv=UV, tri=TRI, targets=[2616, 900, 260], nw=.1)}); g = glb.Glb(); glb.part(g, kind, dict(pos=v, nor=n, uv=UV, W=W, kind=np.zeros(len(v))), lv[kind]); g.extras = {'rest': np.round(q, 5).tolist(), 'frames': np.round(F, 6).tolist(), 'parents': PAR, 'names': N, 'box': boxes(v, q)}; R[kind] = q; print(kind, v.min(0).round(2), v.max(0).round(2), g.save(glb.OUT + kind + '.glb') // 1024, 'KB')
im = np.asarray(Image.open('E:/mitgame/tmp/people/dogtex0.png').convert('RGB')).astype(float); hit = im.sum(2) > 12
from scipy.ndimage import distance_transform_edt as edt
idx = edt(~hit, return_distances=False, return_indices=True); Image.fromarray(im[idx[0], idx[1]].astype('u1')).save(glb.OUT + 'fur.webp', quality=88, method=6)
clips, data, at = [], [], 0; hips = N.index('hips'); LEG = rest['hips'][1][0][1]
def fk(kind, q, d):
    X = np.zeros((len(N), 3)); Q = np.zeros((len(N), 4)); P_ = R[kind]
    for i, k in enumerate(PAR):
        if k < 0: Q[i] = q[i]; X[i] = P_[i] + d * P_[hips][1]
        else: Q[i] = qmul(Q[k], q[i]); X[i] = X[k] + qrot(Q[k], qrot(qinv(F[k]), P_[i] - P_[k]))
    return X
for c in ('idle', 'idle-alert', 'walk', 'trot', 'run', 'sit', 'sleep', 'scratch-ear', 'bark', 'shake-off', 'play-bow'):
    nd, pr, tr, end = read(c, T + 'fox/'); n = max(2, round(end * 20) + 1); t = np.linspace(0, end, n); w = world(nd, pr, tr, t); q = np.stack([w[b][0] if PAR[i] < 0 else qmul(qinv(w[N[PAR[i]]][0]), w[b][0]) for i, b in enumerate(N)], 1)
    for i in range(1, n): q[i] *= np.where((q[i] * q[i - 1]).sum(1) < 0, -1, 1)[:, None]
    d = (w['hips'][1] - rest['hips'][1]) / LEG; meta = {'name': c}
    if c in ('walk', 'trot', 'run'):
        X = np.array([fk('dog', q[i], d[i]) for i in range(n)]); sp = []
        for b in ('front_leg_foot_l', 'front_leg_foot_r', 'back_leg_foot_l', 'back_leg_foot_r'): y = X[:, N.index(b), 1]; dz = -np.gradient(X[:, N.index(b), 2]) * (n - 1) / end; m = y < y.min() + .012; sp += list(dz[m & (dz > .05)])
        s = float(np.median(sp)); meta |= {'speed': round(s, 3), 'stride': round(s * end, 3)}
    full = np.zeros((n, 52, 4)); full[..., 3] = 1; full[:, :len(N)] = q; still = np.abs(full - full[:1]).max((0, 2)) < .004; move = [i for i in range(52) if not still[i]]; rest_ = [i for i in range(52) if still[i]]; blob = np.concatenate([np.round(full[:, move] * 32767).ravel(), np.round(full[0, rest_] * 32767).ravel(), np.round(np.clip(d, -3.99, 3.99) * 8192).ravel()]).astype('<i2'); meta |= {'frames': n, 'fps': round((n - 1) / end, 3), 'move': move, 'at': at}; at += len(blob); data.append(blob); clips.append(meta); print(c, {k: x for k, x in meta.items() if k not in ('move', 'at', 'name')}, 'open' if np.abs(np.abs((q[0] * q[-1]).sum(1)) - 1).max() > .03 else 'loop', 'hips', d[[0, -1], 1].round(2))
h = json.dumps({'bones': 52, 'clips': clips}, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4); open(glb.OUT + 'animals.bin', 'wb').write(struct.pack('<I', len(h)) + h + np.concatenate(data).tobytes()); print(len(N), 'bones', (len(h) + at * 2) // 1024, 'KB')
