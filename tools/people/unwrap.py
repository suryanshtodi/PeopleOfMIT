"""Flat patterns: blender -b -P unwrap.py -- names. Unwraps every panel of cut/<name>.npz, turns it upright and packs all panels at one scale. Writes uv/<name>.npz: src (vertex of the garment), f, uv, metres (size of the sheet)."""
import bpy, sys, os, numpy as np
TMP = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people'); os.makedirs(TMP + '/uv', exist_ok=True)
for name in sys.argv[sys.argv.index('--') + 1:]:
    z = np.load(f'{TMP}/cut/{name}.npz'); v, F, P = z['v'], z['f'], z['panel']; src, faces, uvs, off = [], [], [], 0; isl = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for p in np.unique(P):
        fs = F[P == p]; parent = {}                                          # connected pieces of the panel
        def find(a):
            while parent.setdefault(a, a) != a: a = parent[a]
            return a
        for q in fs:
            r = find(int(q[0]))
            for k in q[1:]: parent[find(int(k))] = r
        roots = np.array([find(int(q[0])) for q in fs])
        for r in np.unique(roots):
            g = fs[roots == r]; used, G = np.unique(g, return_inverse=True); G = G.reshape(-1, 4); w = v[used]
            m = bpy.data.meshes.new('p'); m.from_pydata(w.tolist(), [], G.tolist()); m.uv_layers.new(); o = bpy.data.objects.new('p', m); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True)
            bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='ANGLE_BASED' if len(G) > 8 else 'CONFORMAL', margin=0); bpy.ops.object.mode_set(mode='OBJECT')
            c = np.empty(len(m.loops) * 2, 'f'); m.uv_layers.active.data.foreach_get('uv', c); li = np.empty(len(m.loops), int); m.loops.foreach_get('vertex_index', li); u = np.zeros((len(used), 2)); u[li] = c.reshape(-1, 2); bpy.data.objects.remove(o)
            # upright and in metres: least squares of the pattern against a 3D frame
            up = np.array([0, 1., 0]); a3 = np.linalg.norm(np.cross(w[G[:, 2]] - w[G[:, 0]], w[G[:, 3]] - w[G[:, 1]]), axis=1).sum() / 2; e, h = u[G[:, 2]] - u[G[:, 0]], u[G[:, 3]] - u[G[:, 1]]; cr = (e[:, 0] * h[:, 1] - e[:, 1] * h[:, 0]); a2 = abs(cr.sum()) / 2; u *= np.sqrt(a3 / max(a2, 1e-12))
            n = np.cross(w[G[:, 2]] - w[G[:, 0]], w[G[:, 3]] - w[G[:, 1]]).sum(0); n /= np.linalg.norm(n)
            if cr.sum() < 0: u[:, 0] *= -1
            uc = u - u.mean(0); yc = w[:, 1] - w[:, 1].mean(); d = np.linalg.lstsq(uc, yc, rcond=None)[0]; an = np.pi / 2 - np.arctan2(d[1], d[0]); R = np.array([[np.cos(an), -np.sin(an)], [np.sin(an), np.cos(an)]]); u = uc @ R.T; u -= u.min(0)
            isl.append((u, used, G))
    # shelf packing at the largest common scale
    pad = .012; order = sorted(range(len(isl)), key=lambda i: -isl[i][0][:, 1].max()); best = None
    for W in np.linspace(.3, 2.5, 90):
        x = y = h = 0; at = {}; ok = True
        for i in order:
            w_, h_ = isl[i][0].max(0) + pad
            if w_ > W: ok = False; break
            if x + w_ > W: x = 0; y += h; h = 0
            at[i] = (x, y); x += w_; h = max(h, h_)
        if ok and (best is None or max(W, y + h) < best[0]): best = (max(W, y + h), at)
    size, at = best; metres = size + pad
    for i, (u, used, G) in enumerate(isl): src.append(used); faces.append(G + off); uvs.append((u + np.array(at[i]) + pad) / metres); off += len(used)
    uv = np.vstack(uvs); np.savez(f'{TMP}/uv/{name}.npz', src=np.concatenate(src), f=np.vstack(faces), uv=uv, metres=metres); print('UNWRAPPED', name, 'islands', len(isl), 'sheet', round(metres, 2), 'm', uv.min(0), uv.max(0), flush=True)
