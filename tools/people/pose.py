"""Clothes with sleeves are draped with the arms down, because that is how people stand: python pose.py down <names> before drape.py, python pose.py back <names> after it.
"back" undoes the turn with the weights the game uses, so the cloth in the game hangs exactly as it settled here."""
import sys, os, numpy as np, scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
import mh, cut, parts
TMP = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people'); ANGLE = {"male": 17, "female": 21}
ARM = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')

def turns(sex, W):
    """Per vertex the matrix and shift that lower both arms."""
    J = {k: a for k, (a, b) in mh.joints(cut.body(sex)).items()}; M = np.tile(np.eye(3), (len(W), 1, 1)); t = np.zeros((len(W), 3))
    for s, side in (('_l', 1), ('_r', -1)):
        w = W[:, [i for i, b in enumerate(parts.BONES) if b.startswith(ARM) and b.endswith(s)]].sum(1); a, b = J['upperarm' + s], J['lowerarm' + s]; d = b - a; now = np.arctan2(d[0] * side, -d[1]); k = -(now - np.radians(ANGLE[sex])) * side
        R = np.array([[np.cos(k), -np.sin(k), 0], [np.sin(k), np.cos(k), 0], [0, 0, 1]]); M += w[:, None, None] * (R - np.eye(3)); t += w[:, None] * (a - R @ a)
    return M, t

def rims(v, F, held=None, rounds=30):
    """Evens out the open edges; the cloth next to them follows."""
    import bake
    E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); u, c = np.unique(E, axis=0, return_counts=True); e = u[c == 1]; e = e if held is None else e[held[e].max(1) < .5]; n = len(v); L = sp.csr_matrix((np.ones(len(e) * 2), (np.append(e[:, 0], e[:, 1]), np.append(e[:, 1], e[:, 0]))), (n, n)); on = np.asarray(L.sum(1)).ravel() > 0; q = v.copy()
    for _ in range(rounds): q[on] += .5 * ((L @ q)[on] / 2 - q[on])
    k, lab = connected_components(L, directed=False)
    for i in np.unique(lab[on]): m = lab == i; r = lambda x: np.linalg.norm(x[m] - x[m].mean(0), axis=1).mean(); c = q[m].mean(0); q[m] = c + (q[m] - c) * r(v) / r(q)      # smoothing must not tighten the opening
    A = bake.smoother(F, n); move = q - v; d = move.copy()
    for _ in range(14): d = A @ d; d[on] = move[on]
    return v + d

STAND = dict(tee=(.004, .018), shirt=(.008, .014), kurta=(.009, .015), kurti=(.009, .014), hoodie=(.013, .021))      # how far a sleeve may stand off the arm: at the shoulder, at the cuff
def hug(v, F, S, sex, kind):
    """Sleeves lie on the arm: with the arm hanging down, loose cloth over the shoulder looks like a pad."""
    import bake
    from scipy.spatial import cKDTree
    b = cut.body(sex); q = cut.quads('body'); arm, _, J = cut.limbs(sex)
    if kind == 'tee':                                       # the cuff climbs while draping: back to the middle of the upper arm
        share = np.asarray(S @ arm).ravel(); at = np.clip(cut.arm_t(v, J), 0, 1); far = np.percentile(at[share > .6], 97); d = np.where(v[:, :1] > 0, J['lowerarm_l'] - J['upperarm_l'], J['lowerarm_r'] - J['upperarm_r']); v = v + d * (at * (.60 / far - 1) * cut.smooth_step(.2, .7, share))[:, None]
    N = cut.vertex_normals(b, q); used = np.unique(q); d, i = cKDTree(b[used]).query(v, 6); i = used[i]; k = 1 / (d + .002) ** 2; k /= k.sum(1, keepdims=True)
    n = (N[i] * k[..., None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True); off = (((v[:, None] - b[i]) * N[i]).sum(2) * k).sum(1)
    a, c = STAND[kind]; at = np.clip(cut.arm_t(v, J), 0, 1); at = at / at[np.asarray(S @ arm).ravel() > .6].max() if kind == 'tee' else at; most = a + (c - a) * at; share = np.asarray(S @ arm).ravel(); want = np.where(off > 0, most * (1 - np.exp(-np.maximum(off, 0) / most)), off); want = .2 * want + .8 * most if kind == 'tee' else want; move = n * ((want - off) * cut.smooth_step(.04, .40, share))[:, None]; A = bake.smoother(F, len(v))
    for _ in range(3): move = A @ move
    return v + move

if __name__ == '__main__':
    if sys.argv[1] == 'hug':
        for name in sys.argv[2:]:
            sex = 'male' if name[0] == 'm' else 'female'; p = f'{TMP}/drape/{name}.npz'; d = dict(np.load(p))
            if name[2:] in STAND: v = d['v']; d['v'] = hug(v.astype(float), d['f'], sp.load_npz(f'{TMP}/cut/{name}.S.npz').astype(float), sex, name[2:]); print('HUG', name, np.abs(d['v'] - v).max().round(3)); np.savez(p, **d)
        sys.exit()
    for name in sys.argv[2:]:
        z = dict(np.load(f'{TMP}/cut/{name}.npz')); sex = 'male' if name[0] == 'm' else 'female'
        if name[2:] in parts.LEGS:
            if sys.argv[1] == 'back': p = f'{TMP}/drape/{name}.npz'; d = dict(np.load(p)); d['v'] = rims(d['v'], z['f'], z['pin'] if name.endswith('shirt') else None); np.savez(p, **d)
            continue
        M, t = turns(sex, parts.cloth_weights(name, z['f']))
        if sys.argv[1] == 'down':
            Mb, tb = turns(sex, parts.bone_weights()); z['posed_body'] = np.einsum('nij,nj->ni', Mb, z['body']) + tb; np.savez(f'{TMP}/cut/{name}.npz', **z)
        else: p = f'{TMP}/drape/{name}.npz'; d = dict(np.load(p)); d['v'] = np.linalg.solve(M, (rims(d['v'], z['f'], z['pin'] if name.endswith('shirt') else None) - t)[:, :, None])[:, :, 0]; np.savez(p, **d)
