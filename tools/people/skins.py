"""Skin sheets: python skins.py. From MakeHuman's own CC0 skins only the fine variation is kept, as a factor on any skin tone. Eyebrows, beard and hairline are drawn here, hair by hair.
skin-<s>-head (factor/2, gamma 2.2), skin-<s>-mask (r eyebrows, g beard, b scalp), skin-<s>-fine (rg normal, b lips), skin-<s>-limbs."""
import numpy as np, os
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.ndimage import gaussian_filter as blur, zoom
import mh, cut, glb, bake, parts
SRC = 'E:/mitgame/tmp/people/src/system/skins/'; FILES = dict(male='young_caucasian_male/young_lightskinned_male_diffuse.png', female='young_caucasian_female/young_lightskinned_female_diffuse.png')
lin = lambda c: (c / 255.) ** 2.2
def save(a, name, q=88): Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1')).save(glb.OUT + name + '.webp', quality=q, method=6); print(name, os.path.getsize(glb.OUT + name + '.webp') // 1024, 'KB')

def head_positions(sex, size=1024):
    """Rest position of every pixel of the head sheet (rows run down like the image)."""
    v = cut.body(sex); src, uv, T = parts.split(['body'], lambda V: v[V][:, :, 1].mean(1) > mh.joints(v)['neck_01'][0][1] - .16); x0, y0, x1, y1 = parts.HEAD_UV[sex]; u = (uv - [x0, y0]) / [x1 - x0, y1 - y0]; inside = ((u > -.2) & (u < 1.2)).all(1); T = T[inside[T].all(1)]
    n = parts.tri_normals(v, parts.base_tris('body')); img, hit = bake.raster(u, T, np.concatenate([v[src], n[src]], 1), size); return bake.spread(img, hit)[::-1], hit[::-1], v

def strokes(size, box, hairs, width=1.2, ss=2):
    """Draws tapered hairs given in metres into a front-view picture; box = x0, y0, x1, y1."""
    im = Image.new('L', (size * ss, size * ss)); d = ImageDraw.Draw(im); k = size * ss / (box[2] - box[0])
    for p, w, a in hairs:
        q = [((x - box[0]) * k, (box[3] - y) * k) for x, y in p]
        for i in range(len(q) - 1): d.line([q[i], q[i + 1]], fill=int(a * 255), width=max(1, round(w * ss * (1 - i / len(q) * .7))))
    return np.asarray(im.resize((size, size), Image.LANCZOS)) / 255.

def make(sex):
    rng = np.random.default_rng(5 if sex == 'male' else 9); s = sex[0]; im = np.asarray(Image.open(SRC + FILES[sex]).convert('RGB')).astype(float); H = im.shape[0]; x0, y0, x1, y1 = parts.HEAD_UV[sex]
    crop = Image.fromarray(im.astype('u1')).crop((int(x0 * H), int((1 - y1) * H), int(x1 * H), int((1 - y0) * H))).resize((1024, 1024), Image.LANCZOS); c = lin(np.asarray(crop).astype(float)); P, hit, v = head_positions(sex); J = mh.joints(v); eye = v[mh.group_verts('helper-l-eye')].mean(0); X, Y, Z = P[..., 0], P[..., 1], P[..., 2]; ax = np.abs(X)
    face = (Z > J['head'][0][2] + .03) & hit; cheek = face & (np.abs(ax - .035) < .012) & (np.abs(Y - eye[1] + .035) < .012); tone = np.median(c[cheek], 0); f = c / tone; L = f @ [.3, .5, .2]
    # keep pores and lip lines, soften the painted light and the pink of the original
    hs = np.clip(1 - np.maximum(0, (Y - eye[1] - .055) / .03), 0, 1); soft = np.stack([blur(f[..., i], 26) for i in range(3)], 2); base = 1 + (soft - 1) * .38; base = 1 + (base - 1) * np.array([.7, .8, .8]); fine = f / np.maximum(soft, .05); g = np.clip(base * (1 + (fine - 1) * .85), .3, 1.7)
    skull = np.clip((Y - eye[1] - .045) / .02, 0, 1) + np.clip((J['head'][0][2] + .035 - Z) / .02, 0, 1) * np.clip((Y - eye[1] + .05) / .03, 0, 1); skull = np.clip(skull, 0, 1)[..., None]; g = g * (1 - skull) + (1 + (g - 1) * .25) * skull          # the painted stubble on the skull goes
    # lips from the mouth geometry, colour a little deeper and cooler
    red = np.clip((c[..., 0] / np.maximum(c[..., 1], 1e-3)) / (tone[0] / tone[1]) - 1.12, 0, .5) * 2.6; mouthy = v[np.array([q for q in mh.group_verts('helper-upper-teeth')])][:, 1].mean(); lips = blur(np.clip(red, 0, 1), 1.2) * np.exp(-((Y - mouthy + .002) / .013) ** 4) * (ax < .036) * face; g = g * (1 - lips[..., None]) + lips[..., None] * (np.array([.86, .60, .60]) * (1 + (L / np.maximum(blur(L, 9), .1) - 1)[..., None] * .8))
    Lh = L - blur(L, 6); gy, gx = np.gradient(blur(Lh, .8)); k = 1.6 if sex == 'male' else 1.1; save(np.stack([.5 - gx * k * hs, .5 + gy * k * hs, lips], 2), f'skin-{s}-fine', 86)
    save((np.clip(g, 0, 2) / 2) ** (1 / 2.2), f'skin-{s}-head', 90)
    # eyebrows: hairs along an arch, thick at the nose, thin at the temple
    hairs = []; thick = .0050 if sex == 'male' else .0036; lift = .0225 if sex == 'male' else .0245
    for side in (-1, 1):
        for i in range(950 if sex == 'male' else 800):
            t = rng.random() ** .85; x = .0125 + .047 * t; arch = lift + .0065 * np.sin(np.clip(t * 1.25, 0, 1.25) * np.pi * .62) - .0085 * np.clip(t - .62, 0, 1) ** 1.2 * 2.2; w = thick * np.interp(t, [0, .12, .5, .8, 1], [.6, 1, .95, .6, .2]); off = (rng.random() * 2 - 1) * w; y = eye[1] + arch + off
            ang = np.interp(t, [0, .15, .4, 1], [80, 52, 24, -16]) - off / w * 14 + rng.normal() * 7; ln = .0062 * np.interp(t, [0, .3, 1], [.8, 1.1, .8]) * (.8 + .4 * rng.random()); a = np.radians(ang); pts = [(side * (x + np.cos(a - .12 * j) * ln * j / 3), y + np.sin(a - .12 * j) * ln * j / 3) for j in range(4)]; hairs.append((pts, 1.7, .55 + .4 * rng.random()))
    box = (-.09, eye[1] - .06, .09, eye[1] + .12); pic = strokes(1400, box, hairs); px = np.clip(((X - box[0]) / .18 * 1400).astype(int), 0, 1399); py = np.clip(((box[3] - Y) / .18 * 1400).astype(int), 0, 1399); brow = pic[py, px] * (Z > eye[2] - .005) * (np.abs(Y - eye[1] - .025) < .03)
    brow = np.clip(np.maximum(blur(brow, .6) * 1.2, blur(brow, 3.) * .85), 0, 1)
    # beard: density over jaw, chin, lip and cheeks, broken up by single hairs
    chin = J['head'][0]; jaw = v[mh.group_verts('body')]; front = jaw[(np.abs(jaw[:, 0]) < .01) & (jaw[:, 1] < mouthy - .01) & (jaw[:, 1] > mouthy - .06)]; low = mouthy - .062
    line = np.interp(ax, [0, .02, .045, .062, .08], [mouthy + .012, mouthy + .010, mouthy + .008, mouthy + .030, eye[1] - .01]); dens = np.clip((line - Y) / .012, 0, 1) * np.clip((Y - low + .02 * 0) / .022, 0, 1) * np.clip((Z - chin[2] + .012) / .02, 0, 1)
    lipgap = 1 - np.exp(-((Y - mouthy + .002) / .0115) ** 4) * (ax < .029); mous = np.exp(-((Y - mouthy - .0165) / .0062) ** 4) * np.clip((.033 - ax) / .006, 0, 1); philt = 1 - .55 * np.exp(-(ax / .0035) ** 2) * (Y > mouthy + .008); dens = np.maximum(dens * lipgap, mous) * philt * face; dens = blur(dens, 4)
    dots = Image.new('L', (2048, 2048)); d = ImageDraw.Draw(dots); n = 60000; q = rng.random((n, 2)) * 2048
    for x_, y_ in q: a = np.pi / 2 + rng.normal() * .35; l = 5 + 5 * rng.random(); d.line([(x_, y_), (x_ + np.cos(a) * l, y_ + np.sin(a) * l)], fill=int(130 + 120 * rng.random()), width=2)
    dots = np.asarray(dots.resize((1024, 1024), Image.LANCZOS)) / 255.; beard = np.clip(dens * (.42 + .95 * dots), 0, 1) if sex == 'male' else np.zeros_like(dens)
    # scalp: where hair grows; the line is broken by fine hairs
    fore = .068 if sex == 'male' else .070; hl = np.interp(ax, [0, .02, .042, .058, .070, .085], [fore, fore + .003, fore - .002, .044, .012, -.012]) + eye[1]; back = np.clip((chin[2] + .028 - Z) / .012, 0, 1); ear = np.clip((ax - .068) / .004, 0, 1) * (np.abs(Z - chin[2]) < .03) * (Y < eye[1] + .012)
    nape = chin[1] - .012; noise = blur(rng.random((1024, 1024)), 1.4); noise = (noise - noise.mean()) / noise.std(); up = np.clip((Y - hl) / .010 + .12 * noise, 0, 1); sidesB = back * np.clip((Y - nape) / .02 + .12 * noise, 0, 1); scalp = np.maximum(up, sidesB) * (1 - ear); scalp = np.clip(scalp * (.75 + .4 * dots), 0, 1)
    save(np.stack([brow, beard, scalp], 2), f'skin-{s}-mask', 86)
    # arms and legs: whole sheet at half size, body hair and painted shade reduced
    c = lin(np.asarray(Image.fromarray(im.astype('u1')).resize((1024, 1024), Image.LANCZOS)).astype(float)); f = c / tone; soft = np.stack([blur(f[..., i], 18) for i in range(3)], 2); g = np.clip((1 + (soft - 1) * .45) * (1 + (f / np.maximum(soft, .05) - 1) * .8), .3, 1.7); g[260:520, 60:640] = np.clip(g[260:520, 60:640].mean((0, 1)), .8, 1.1)
    # every seam gets one tone, and nothing but skin stays in the sheet
    src, uv, T = parts.split(['body'], lambda V: np.ones(len(V), bool)); hit = bake.raster(uv, T, np.zeros((len(src), 1)), 1024)[1][::-1]; far = ndimage.distance_transform_edt(hit); tone1 = np.median(g[hit & (far > 8)], 0); row = np.arange(1024)[:, None]
    w = np.clip((far - 2) / np.where(row > 820, 4, 16), 0, 1)[..., None]; g = np.where(hit[..., None], tone1 + (g - tone1) * w * w * (3 - 2 * w), tone1); g[:820, 650:] = g[820:, 790:] = tone1
    save((np.clip(g, 0, 2) / 2) ** (1 / 2.2), f'skin-{s}-limbs', 80)
if __name__ == '__main__':
    import sys
    for s in sys.argv[1:] or ('male', 'female'): make(s)
