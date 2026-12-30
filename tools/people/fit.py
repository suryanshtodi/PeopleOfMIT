"""Fits MakeHuman accessories (.mhclo + .obj, shapes only) on our bodies: asset(path, body vertices) -> dict(v, uv, f, S) with S mixing body vertices."""
import numpy as np, scipy.sparse as sp, glob
SYS = 'E:/mitgame/tmp/people/src/system/'
def obj(path):
    v, t, f = [], [], []
    for l in open(path, errors='ignore'):
        p = l.split()
        if not p: continue
        if p[0] == 'v': v.append([float(x) for x in p[1:4]])
        elif p[0] == 'vt': t.append([float(x) for x in p[1:3]])
        elif p[0] == 'f': f.append([[int(k or 0) - 1 for k in (c.split('/') + [''])[:2]] for c in p[1:]])
    return np.array(v), np.array(t), f
def asset(path, body):
    clo = glob.glob(path + '/*.mhclo')[0]; scale = np.ones(3); rows = []; on = False; name = None
    for l in open(clo, errors='ignore'):
        p = l.split()
        if not p or p[0].startswith('#'): continue
        if p[0] == 'obj_file': name = p[1]
        elif p[0] in ('x_scale', 'y_scale', 'z_scale'): a = 'xyz'.index(p[0][0]); scale[a] = abs(body[int(p[1]), a] - body[int(p[2]), a]) / float(p[3])
        elif p[0] in ('verts', 'refVerts'): on = True
        elif on and p[0].lstrip('-').isdigit(): rows.append([float(x) for x in (p + ['0'] * 3)[:9]] if len(p) >= 6 else [int(p[0]), int(p[0]), int(p[0]), 1, 0, 0, 0, 0, 0])
        elif on and p[0] in ('delete_verts', 'weights'): on = False
    R = np.array(rows, float); I = R[:, :3].astype(int); n = len(R); S = sp.csr_matrix((R[:, 3:6].ravel(), (np.repeat(np.arange(n), 3), I.ravel())), shape=(n, len(body))); v = S @ body + R[:, 6:9] * scale
    ov, t, F = obj(path + '/' + name); assert len(ov) == n, (len(ov), n)
    key = {}; src = []; uv = []; faces = []
    for q in F:
        r = []
        for a, b in q:
            if (a, b) not in key: key[a, b] = len(src); src.append(a); uv.append(t[b] if len(t) and b >= 0 else (0, 0))
            r.append(key[a, b])
        faces.append(r + [-1] * (4 - len(r)))
    src = np.array(src); return dict(v=v[src], uv=np.array(uv), f=np.array(faces), S=S[src], src=src)
def triangles(f): t = [f[:, [0, 1, 2]]]; q = f[f[:, 3] >= 0]; t.append(q[:, [0, 2, 3]]); return np.vstack(t)
