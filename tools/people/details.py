"""Seams, hems, pockets, buttons and wear, drawn on the flat patterns. Every pixel knows where it sits on the body (rest, metres), so lines are drawn in body space.
draw() returns height in metres (added to the wrinkle map), a 0..1 mask for the second colour and a shade factor."""
import numpy as np
from scipy.ndimage import distance_transform_edt
def band(x, c, w): return np.exp(-((x - c) / w) ** 2)
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def draw(name, P, N, hit, metres, panel, share):
    h = np.zeros(hit.shape, 'f'); m = np.zeros_like(h); s = np.ones_like(h); px = metres / hit.shape[0]
    edge = distance_transform_edt(hit) * px                                 # distance to the panel border: seams and hems
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; front = N[..., 2] > 0; kind = name.split('-', 1)[1]
    stitch = lambda d, along, gap=.0032: (np.sin(along / gap * np.pi) > -.35) * band(d, 0, .0007)
    ax = np.abs(x); low, top = y[hit].min(), y[hit].max(); rib = lambda along: .0007 * np.sin(along / .0052 * 2 * np.pi); line = lambda d, w=.0013: band(d, 0, w)
    if kind in ('tee', 'shirt', 'kurta', 'kurti', 'hoodie'):
        sleeve = hit & (share[..., 2:6].sum(-1) > .5); body = hit & ~sleeve; q = np.stack([ax, y], -1); far = q[sleeve & (ax > np.percentile(ax[sleeve], 97))].mean(0); near = q[sleeve & (ax < np.percentile(ax[sleeve], 5))].mean(0); d = (far - near) / np.linalg.norm(far - near); u = q @ d; cuff = np.where(sleeve, u[sleeve].max() - u, 9)
        h -= .0007 * band(edge, .0015, .0016)                                # seams
        fr = front & body & (share[..., 0] > .4); chest = top - (.17 if name[0] == 'm' else .16)
        if kind != 'hoodie':
            for w, c in ((y - low, body), (cuff, sleeve)): h -= .0006 * line(w - .021) * c; s -= .12 * line(w - .021, .0012) * c
        if kind in ('shirt', 'kurta'):
            end = low if kind == 'shirt' else chest - .16; on = fr & (y > end); h += .0009 * step(.0175, .0155, ax) * on; s -= .16 * line(ax - .0175, .0011) * on; at = np.arange(top - .085, end + .03, -.088 if kind == 'shirt' else -.065)
            for b in at: r = np.hypot(x, y - b); h += .0013 * step(.0058, .0046, r) * fr; m = np.maximum(m, step(.0062, .0052, r) * fr * .85); s -= .35 * band(r, .0068, .0012) * fr
            if kind == 'kurta': h -= .0008 * line(y - end) * fr * (ax < .017)
        if kind == 'shirt' and name[0] == 'm': r = np.minimum(np.minimum(.056 - np.abs(x - .088), chest - y), y - chest + .125 - .10 * np.abs(x - .088)); h += .0008 * step(-.0006, .0006, r) * fr; s -= .15 * line(r, .0012) * fr
        if kind == 'kurti':
            for w, c in ((y - low - .034, body), (cuff - .026, sleeve)): along = np.where(sleeve, z, x) + z * .7; m = np.maximum(m, c * np.maximum((np.abs(w) < .013) * (np.abs(np.abs(along / .022 % 1 - .5) * .026 - .0065 + w * 0) + np.abs(w) < .0085), line(np.abs(w) - .015, .0011)))
            on = fr & (y > chest - .10); m = np.maximum(m, on * np.maximum(line(ax - .022, .0012), (ax < .018) * (np.hypot(x, (y / .024 % 1 - .5) * .024) < .0065)))
        if kind == 'hoodie':
            for w, c, a in ((y - low, body, x + z), (cuff, sleeve, z)): on = c & (w < .055); h += rib(a) * on - .0014 * line(w - .056, .002) * c; s -= .14 * line(w - .056, .002) * c
            r = np.minimum(np.minimum(.150 - ax, low + .245 - y), y - low - .062); r = np.minimum(r, (.205 - ax - (y - low - .062) * .62) * .85); h += .0016 * step(-.001, .001, r) * fr; s -= .2 * line(r, .0016) * fr
            cord = fr & (y > chest - .03) & (y < top - .05); k = line(ax - .030 - .004 * np.sin(y * 24), .0034); h += .0024 * k * cord; m = np.maximum(m, (k > .4) * cord)
    if kind in ('jeans', 'slim', 'cargo', 'joggers', 'shorts'):             # the outseam: a smooth line down the side of the leg, not the border of the pattern, which follows the mesh
        out = N[..., 0] * np.sign(x); at = hit & (out > .97); seam = np.where(out > .35, z - np.polyval(np.polyfit(y[at], z[at], 2), y), 1.)
    if kind in ('joggers', 'shorts', 'salwar', 'leggings'):
        side = np.abs(N[..., 0]); h -= .0006 * band(edge, .0012, .0015); w = top - .038; on = (y > w) & (kind != 'leggings'); h += rib(x + z) * on - .0010 * line(y - w, .002); s -= .12 * line(y - w, .002)
        if kind == 'joggers': on = y < low + .05; h += rib(x + z) * on - .0012 * line(y - low - .05, .002)
        else: h -= .0006 * line(y - low - .020); s -= .1 * line(y - low - .020)
        if kind in ('joggers', 'shorts'): m = np.maximum(m, (np.abs(seam) < .013) * (y < w)); r = ax - .115 - (w - y) * .35; on = front & (y < w - .01) & (y > w - .15); h -= .0010 * line(r, .0016) * on; s -= .16 * line(r, .0016) * on
    if kind in ('jeans', 'slim', 'cargo'):
        h -= .0009 * band(seam, 0, .0014); h += .0007 * band(seam, -.006, .004); m = np.maximum(m, stitch(seam + .009, y))
        w = top - .038; h += .0014 * step(w - .001, w + .001, y); m = np.maximum(m, stitch(y - w - .004, x)); m = np.maximum(m, stitch(y - top + .006, x))       # waistband
        for d in (.0,): pass
        # front pockets: a curve from the waistband to the side seam
        px_, py_ = (ax - .155) / .075, (y - w) / .085; r = np.sqrt(px_ ** 2 + py_ ** 2); pk = front & (y < w); h -= .0011 * band(r, 1, .012) * pk; m = np.maximum(m, (band(r, 1.07, .010) + band(r, 1.15, .010)) * pk * (ax > .06) * .9)
        # back pockets
        bx, by = ax - .078, w - .075 - y; wide = .064 - .10 * np.maximum(by - .06, 0); inside = np.minimum(np.minimum(wide - np.abs(bx), by), .135 - by - .16 * np.abs(bx)); bp = ~front; h += .0011 * step(-.0008, .0008, inside) * bp; m = np.maximum(m, (band(inside, .004, .0007) + band(inside, .010, .0007) * (by < .125)) * bp)
        # fly
        fl = front & (y < w) & (y > w - .15); cur = x - .032 * np.sqrt(np.clip(1 - ((w - .06 - y) / .09).clip(0, 1) ** 2, 0, 1)); m = np.maximum(m, band(cur, 0, .0008) * fl); h -= .0009 * band(x, -.002, .0012) * fl
        for bx0 in (.055, .14): bl = band(ax, bx0, .0045) > .37; h += .0016 * bl * (y > w - .004) * (y < top - .002)      # belt loops
        k = top - .5 * (top - low)                                          # worn thighs and knees
        s += .10 * band(y, w - .27, .13) * band(ax, .10, .05) * front + .07 * band(y, w - .27, .12) * band(ax, .1, .05) * ~front if kind != 'cargo' else 0
        hem = band(y, low + .014, .0012); h -= .0006 * hem; m = np.maximum(m, hem * .8)
        if kind == 'cargo':                                                 # pockets on the outside of the thigh
            knee = low + .46; r = np.minimum(np.minimum(.085 - np.abs(seam), knee + .23 - y), y - knee - .04); h += .0020 * step(-.001, .001, r) * (out > .35); s -= .22 * line(r, .0016) * (out > .35); h += .0012 * step(-.001, .001, np.minimum(r, y - knee - .175)) * (out > .35); s -= .2 * line(y - knee - .175, .0014) * (out > .35) * (r > 0)
    return h, np.clip(m, 0, 1), s
