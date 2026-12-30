"""Things people carry: python items.py -> items.glb. Frame of an item: x out of the palm, y from the little finger to the index finger (up while holding), z along the fingers; origin in the middle of the closed hand."""
import numpy as np, glb
from vehicles import Build, rbox, tube, lathe, slab, grid, smooth, a_
CARD, WHITE, STEEL, TEA, CLEAR, PAPER, CREAM, WAFFLE, GREEN, RED, YELLOW, BLACK, CLOTH, SCREEN, WOOD, BLUE = range(16)
up = ('z', 90, a_(0, 0, 0))                          # lathe turns around x; this puts the axis on y (top at -x becomes -y … so profiles run from the bottom)
def pot(profile, n=20): v, t = lathe([(r, -y) for r, y in profile], n); return np.stack([v[:, 1], -v[:, 0], v[:, 2]], 1), t
I = {}
def item(name): b = Build(); I[name] = b; return b
b = item('cup'); b.add(pot([(0, -.045), (.026, -.045), (.028, -.043), (.0375, .045), (.039, .047), (.0365, .047), (.034, .030)]), WHITE, move=(.030, 0, .012)); b.add(pot([(.0352, .034), (0, .034)]), TEA, move=(.030, 0, .012))
b = item('glass'); b.add(pot([(0, -.050), (.027, -.050), (.029, -.046), (.034, .052), (.032, .053), (.030, .035)]), CLEAR, move=(.030, 0, .012)); b.add(pot([(.0305, .036), (0, .036)]), TEA, move=(.030, 0, .012))
b = item('bottle'); b.add(pot([(0, -.10), (.030, -.10), (.033, -.095), (.033, .06), (.028, .085), (.014, .105), (.014, .112)]), CLEAR, move=(.030, 0, .012)); b.add(pot([(.017, .108), (.017, .128), (0, .130)], 14), BLUE, move=(.030, 0, .012)); b.add(pot([(.0335, -.03), (.0335, .03)]), BLUE, move=(.030, 0, .012))
b = item('plate'); b.add(pot([(0, .0), (.085, .0), (.118, .012), (.122, .014), (.118, .017), (.085, .006), (0, .006)], 30), STEEL, move=(.055, .030, .125)); b.add(pot([(.050, .004), (.044, .020), (.022, .030), (0, .032)], 18), CREAM, move=(.040, .030, .150)); b.add(pot([(.030, .004), (.026, .015), (0, .018)], 14), YELLOW, move=(.085, .030, .085)); b.add(pot([(.024, .004), (.020, .014), (0, .016)], 12), GREEN, move=(.020, .030, .080))
b = item('bowl'); b.add(pot([(0, -.018), (.034, -.018), (.058, .020), (.064, .034), (.061, .034), (.052, .014)], 24), STEEL, move=(.060, .022, .055)); b.add(pot([(.058, .024), (.03, .030), (0, .032)], 18), YELLOW, move=(.060, .022, .055))
b = item('wrap'); b.add(pot([(0, -.075), (.019, -.072), (.024, -.05), (.025, .03), (.024, .031)], 16), PAPER, move=(.026, .02, .012)); b.add(pot([(.023, .028), (.024, .060), (.020, .072), (0, .076)], 16), WAFFLE, move=(.026, .02, .012)); b.add(pot([(.018, .070), (.010, .080), (0, .081)], 10), GREEN, move=(.026, .02, .012))
b = item('packet'); b.add(rbox((.004, .044), (-.075, .085), (-.045, .070), .018, 3, taper=lambda v: v * [1, 1, 1] + np.stack([(np.abs(v[:, 1] - .005) > .066) * (.024 - v[:, 0]) * .85, v[:, 0] * 0, v[:, 0] * 0], 1)), RED); b.add(rbox((.0405, .0445), (-.03, .04), (-.02, .045), .002, 1), YELLOW)
b = item('cone'); b.add(pot([(0, -.075), (.004, -.075), (.024, .035), (.026, .040), (.022, .040)], 16), WAFFLE, move=(.026, .015, .010)); b.add(pot([(.024, .036), (.031, .050), (.030, .066), (.018, .082), (0, .087)], 16), CREAM, move=(.026, .015, .010))
b = item('fruit'); b.add(pot([(0, -.034), (.018, -.033), (.034, -.016), (.037, .002), (.032, .022), (.016, .034), (.005, .031), (0, .028)], 18), RED, move=(.040, .012, .020)); b.add(tube([[.040, .040, .020], [.043, .058, .023]], .0016, 5), WOOD)
b = item('phone'); b.add(rbox((.010, .0185), (-.060, .098), (-.022, .054), .004, 2), BLACK); b.add(rbox((.0184, .0192), (-.055, .093), (-.018, .050), .001, 1), SCREEN)
b = item('umbrella'); b.add(tube([[.020, -.09, .010], [.020, .86, .010]], .0055, 8), STEEL); b.add(rbox((.008, .032), (-.12, -.02), (-.002, .022), .010, 2), BLACK); b.add(tube([[.020, .85, .010], [.020, .91, .010]], [.006, .002], 6), BLACK)
rib, ring = 8, 7; P = np.zeros((rib * 4 + 1, ring, 3))
for i in range(rib * 4 + 1):
    a = i / (rib * 4) * 2 * np.pi; sag = 1 - .035 * np.sin((i % 4) / 4 * np.pi); drop = .012 * np.sin((i % 4) / 4 * np.pi)
    for j in range(ring): f = j / (ring - 1); r = .52 * np.sin(f * 1.05) / np.sin(1.05) * (sag if f > .4 else 1); P[i, j] = (.020 + np.cos(a) * r, .85 - .21 * (1 - np.cos(f * 1.05)) / (1 - np.cos(1.05)) + drop * f, .010 + np.sin(a) * r)
v, t = grid(P); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); t = t if f[:, 1].sum() > 0 else t[:, ::-1]; b.add((v, t), CLOTH)
for i in range(rib): a = i / rib * 2 * np.pi; q = P[i * 4]; b.add(tube([q[1] - [0, .006, 0], q[3] - [0, .006, 0], q[6] - [0, .004, 0]], .0022, 3), STEEL); b.add(tube([[.020, .60, .010], q[3] - [0, .008, 0]], .0018, 3), STEEL)
b = item('parcels')
for k in range(5): d = (k % 2) * .012 - .006; b.add(rbox((.02 + d, .33 + d), (.0 + k * .088 - .03, .085 + k * .088 - .03), (-.03, .22), .006, 1), CARD + 16 * k); b.add(rbox((.155 + d, .195 + d), (-.0305 + k * .088, .0855 + k * .088 - .03), (-.0305, .2205), .002, 1), PAPER + 16 * k)
b = item('bat'); b.add(tube([[.018, -.12, .010], [.018, .15, .010]], .016, 8), BLACK); b.add(rbox((-.004, .040), (.14, .72), (-.044, .064), .014, 3, taper=lambda v: np.stack([v[:, 0], v[:, 1], .010 + (v[:, 2] - .010) * np.clip((v[:, 1] - .10) / .14, .35, 1)], 1)), WOOD)
b = item('stick'); b.add(tube([[.018, -.09, .010], [.018, .34, .010]], .0095, 8), WOOD); b.add(tube([[.018, .27, .010], [.018, .31, .010]], .0105, 8), RED); b.add(tube([[.018, .20, .010], [.018, .23, .010]], .0105, 8), YELLOW)
def save(I, file):
    g = glb.Glb(); jobs = {}; M = {}
    for n, b in I.items(): V, N, K, T = b.mesh(); M[n] = (V, N, K); jobs['i-' + n] = dict(pos=V, nor=N, uv=np.stack([K * .5, K * 0], 1).astype(float), tri=T, targets=[len(T), max(60, len(T) // 4)], nw=.15)
    lv = glb.levels(jobs)
    for n, (V, N, K) in M.items():
        ids, L = lv['i-' + n]; V, N, K = V[ids], N[ids], K[ids]; lo = V.min(0); size = float((V.max(0) - lo).max()); q = np.round((V - lo) / size * 65535).astype('<u2'); row = np.zeros((len(V), 12), 'u1'); row[:, :6] = np.ascontiguousarray(q).view('u1').reshape(-1, 6); row[:, 6:8] = np.ascontiguousarray(K.astype('<u2')).view('u1').reshape(-1, 2); row[:, 8:11] = np.round(N * 127).astype('i1').view('u1'); v = g.add(row.tobytes(), 12, 34962)
        A = {'POSITION': g.accessor(v, 0, 5123, len(V), 'VEC3', True, min=(q.min(0) / 65535).tolist(), max=(q.max(0) / 65535).tolist()), '_KIND': g.accessor(v, 6, 5123, len(V), 'SCALAR'), 'NORMAL': g.accessor(v, 8, 5120, len(V), 'VEC3', True)}; first = len(g.meshes)
        for i, l in enumerate(L): g.meshes.append({'name': f'{n}.{i}', 'primitives': [{'attributes': A, 'indices': g.accessor(g.add(l.astype('<u2').tobytes(), None, 34963), 0, 5123, len(l), 'SCALAR')}]})
        g.nodes.append({'name': n, 'mesh': first, 'translation': lo.tolist(), 'scale': [size] * 3})
    print(file, len(I), g.save(glb.OUT + file) // 1024, 'KB')

# ---- glasses, in the rest pose of each body ----
import cut, mh
def glasses(sex):
    global I
    I = {}; v = cut.body(sex); skin = v[np.unique(cut.quads('body'))]; eye = v[mh.group_verts('helper-l-eye')].mean(0); F = eye[1]
    ears = skin[(skin[:, 0] > .068) & (np.abs(skin[:, 1] - F) < .02) & (skin[:, 0] < .11)]; ez = ears[:, 2].mean(); ex = ears[:, 0].max() - .006; z0 = eye[2] + .021
    for name, (w, h, p, col) in {'glasses': (.0255, .0205, 3.2, BLACK), 'round': (.0235, .0230, 2., STEEL)}.items():
        b = item(name); a = np.linspace(0, 2 * np.pi, 29); r = .0019 if name == 'glasses' else .0011
        for s in (1, -1):
            c, d = np.cos(a), np.sin(a); x = np.sign(c) * np.abs(c) ** (2 / p) * w; y = np.sign(d) * np.abs(d) ** (2 / p) * h; X = eye[0] * 1.04 + x; b.add(tube(np.stack([s * X, F - .002 + y, z0 - .010 * ((X - .012) / .05).clip(0, 2) ** 2], 1), r, 5), col)
            ox = eye[0] * 1.04 + w; b.add(tube([[s * ox, F + .006, z0 - .0135], [s * (ox + .006), F + .007, z0 - .022], [s * (ex - .002), F + .008, ez + .012], [s * ex, F + .002, ez - .004], [s * (ex - .002), F - .020, ez - .015]], r, 5), col)
        ix = eye[0] * 1.04 - w; b.add(tube([[-ix, F + .003, z0], [0, F + .007, z0 + .003], [ix, F + .003, z0]], r, 5), col)
    save(I, sex[0] + '-glasses.glb')
save(I, 'items.glb')
for s in ('male', 'female'): glasses(s)
