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
    if kind in ('tee', 'hoodie', 'jersey'):
        low, top = y[hit].min(), y[hit].max(); sleeve = share[..., 2:6].sum(-1) > .5
        h -= .0007 * band(edge, .0015, .0016)                                # seam
        hem = ~sleeve & (y < low + .05); h -= .0006 * band(y, low + .022, .0014) * hem; s -= .12 * band(y, low + .022, .0012) * hem
    if kind in ('jeans', 'cargo', 'shorts'):
        top, low = y[hit].max(), y[hit].min(); ax = np.abs(x)
        h -= .0009 * band(edge, .001, .0014); h += .0007 * band(edge, .006, .004)
        side = edge
        m = np.maximum(m, stitch(edge - .009, y) * (np.abs(x) > .02))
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
    return h, np.clip(m, 0, 1), s
