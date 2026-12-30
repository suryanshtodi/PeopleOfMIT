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

# ---- worn things, in the rest pose of each body: glasses, backpack, lanyard with a plain card ----
import cut, mh
def belt(P, N, wide, thick=.004):
    """Flat band along points P with outward normals N."""
    P, N = np.array(P, float), np.array(N, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); N = N - t * (N * t).sum(1, keepdims=True); N /= np.linalg.norm(N, axis=1, keepdims=True); W = np.cross(t, N) * np.reshape(wide, (-1, 1)) / 2; n = len(P)
    ring = np.stack([P - W, P - W + N * thick, P + W + N * thick, P + W], 1); o = np.arange(n * 4).reshape(n, 4); q = np.stack([o[:-1], np.roll(o, -1, 1)[:-1], np.roll(o, -1, 1)[1:], o[1:]], -1).reshape(-1, 4); return ring.reshape(-1, 3), np.vstack([q[:, [0, 2, 1]], q[:, [0, 3, 2]]])
def worn(sex):
    global I
    I = {}; v = cut.body(sex); J = {k: a for k, (a, b) in mh.joints(v).items()}; skin = v[np.unique(cut.quads('body'))]; eye = v[mh.group_verts('helper-l-eye')].mean(0); near = lambda x, y, r=.022: skin[(np.abs(skin[:, 0] - x) < r) & (np.abs(skin[:, 1] - y) < r)]
    front = lambda x, y: near(x, y)[:, 2].max(); rear = lambda x, y: near(x, y)[:, 2].min(); neck = J['neck_01']; F = eye[1]
    ears = skin[(skin[:, 0] > .068) & (np.abs(skin[:, 1] - F) < .02) & (skin[:, 0] < .11)]; ez = ears[:, 2].mean(); ex = ears[:, 0].max() - .006; z0 = eye[2] + .021
    for name, (w, h, p, col) in {'glasses': (.0255, .0205, 3.2, BLACK), 'round': (.0235, .0230, 2., STEEL)}.items():
        b = item(name); a = np.linspace(0, 2 * np.pi, 29); r = .0019 if name == 'glasses' else .0011
        for s in (1, -1):
            c, d = np.cos(a), np.sin(a); x = np.sign(c) * np.abs(c) ** (2 / p) * w; y = np.sign(d) * np.abs(d) ** (2 / p) * h; X = eye[0] * 1.04 + x; b.add(tube(np.stack([s * X, F - .002 + y, z0 - .010 * ((X - .012) / .05).clip(0, 2) ** 2], 1), r, 5), col)
            ox = eye[0] * 1.04 + w; b.add(tube([[s * ox, F + .006, z0 - .0135], [s * (ox + .006), F + .007, z0 - .022], [s * (ex - .002), F + .008, ez + .012], [s * ex, F + .002, ez - .004], [s * (ex - .002), F - .020, ez - .015]], r, 5), col)
        ix = eye[0] * 1.04 - w; b.add(tube([[-ix, F + .003, z0], [0, F + .007, z0 + .003], [ix, F + .003, z0]], r, 5), col)
    # what goes over clothes is measured on the sewn tops
    skin = np.vstack([skin] + [np.load(f'E:/mitgame/tmp/people/drape/{sex[0]}-{k}.npz')['v'] for k in ('tee', 'shirt')]); hood = np.load(f'E:/mitgame/tmp/people/drape/{sex[0]}-hoodie.npz')['v']; skin = np.vstack([skin, hood[hood[:, 1] < J['neck_01'][1] - .10]])
    # backpack: soft box, pocket, handle, two straps over the shoulders
    b = item('backpack'); top, low = neck[1] - .055, neck[1] - .48; mid = (top + low) / 2; back = min(rear(x, y) for x in (0, .05, .09) for y in np.linspace(low + .05, top - .03, 6)) - .018; half = .150 if sex == 'male' else .138
    def soft(u): t = (u[:, 1] - low) / (top - low); k = 1 - .22 * np.clip((t - .72) / .28, 0, 1) ** 2; return np.stack([u[:, 0] * k, u[:, 1], back + (u[:, 2] - back) * (.80 + .35 * np.sin(np.pi * np.clip(.92 - t * .85, 0, 1)))], 1)
    b.add(rbox((-half, half), (low, top), (back - .150, back), .045, 4, taper=soft), CLOTH); b.add(rbox((-half + .03, half - .03), (low + .030, mid + .010), (back - .195, back - .12), .030, 3, taper=soft), CLOTH); b.add(tube([[-half + .035, mid + .012, back - .178], [half - .035, mid + .012, back - .178]], .0028, 5), BLACK); b.add(tube([[-.03, top - .012, back - .035], [-.022, top + .022, back - .040], [.022, top + .022, back - .040], [.03, top - .012, back - .035]], .006, 6), BLACK)
    for s in (1, -1):
        x = .088 if sex == 'male' else .078; P = [[s * .060, top - .03, back + .004]]; N = [[0, .3, -1]]; crest = near(s * x, neck[1] - .02, .03); peak = crest[crest[:, 1].argmax()]
        P += [[s * (x - .008), peak[1] - .002, peak[2] - .055], [s * x, peak[1] + .012, peak[2]], [s * (x + .006), peak[1] - .006, peak[2] + .055]]; N += [[0, 1, -.8], [0, 1, 0], [0, 1, .8]]
        for y in np.linspace(peak[1] - .06, low + .22, 5): k = (peak[1] - y) / (peak[1] - low); q = s * (x + .008 + .13 * k ** 3); P.append([q, y, front(q, y) + .007]); N.append([s * .35, .1, 1])
        y = low + .15; side = skin[(skin[:, 0] * s > .08) & (skin[:, 0] * s < .215) & (np.abs(skin[:, 1] - y) < .02)]; P += [[s * (np.abs(side[:, 0]).max() + .006), y, side[np.abs(side[:, 0]).argmax(), 2]], [s * .115, low + .09, back + .006]]; N += [[s, 0, 0], [s * .4, 0, -1]]
        t = np.linspace(0, len(P) - 1, 34); from scipy.interpolate import CubicSpline; S = CubicSpline(np.arange(len(P)), np.array(P)); M = CubicSpline(np.arange(len(P)), np.array(N, float)); b.add(belt(S(t), M(t), np.interp(t, [6.5, 8.2], [.046, .024]), .008), CLOTH)
    # lanyard: ribbon round the collar to a card on the chest
    b = item('lanyard'); cy = neck[1] - (.30 if sex == 'male' else .27); fz = max(front(x, y) for x in (0, .03) for y in np.linspace(cy - .04, cy + .06, 5)) + .008; P, N = [], []
    for s in (1, -1):
        A = [[0, neck[1] + .030, rear(0, neck[1] + .02) - .016], [s * .050, neck[1] + .020, neck[2] - .035], [s * .072, neck[1] - .005, neck[2] + .020]] + [[s * q, y, front(s * q, y) + .009] for q, y in ((.066, neck[1] - .06), (.046, neck[1] - .12))] + [[s * .010, cy + .055, fz]]; M = [[0, .4, -1], [s, .6, -.5], [s, .8, .5], [0, .3, 1], [0, .1, 1], [0, 0, 1]]
        t = np.linspace(0, 5, 22); from scipy.interpolate import CubicSpline; b.add(belt(CubicSpline(range(6), np.array(A, float))(t), CubicSpline(range(6), np.array(M, float))(t), .014, .0016), BLUE)
    b.add(rbox((-.006, .006), (cy + .040, cy + .058), (fz - .002, fz + .004), .002, 1), STEEL); b.add(rbox((-.028, .028), (cy - .045, cy + .042), (fz - .001, fz + .003), .003, 1), WHITE); b.add(rbox((-.0285, .0285), (cy + .022, cy + .0425), (fz - .0015, fz + .0036), .002, 1), BLUE); b.add(rbox((-.020, .000), (cy - .010, cy + .015), (fz - .001, fz + .0036), .001, 1), PAPER)
    for k in range(3): b.add(rbox((-.020, .018 - k * .006), (cy - .020 - k * .008, cy - .0165 - k * .008), (fz - .001, fz + .0034), .0005, 1), STEEL)
    save(I, sex[0] + '-worn.glb')
save(I, 'items.glb')
for s in ('male', 'female'): worn(s)
