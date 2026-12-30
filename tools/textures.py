"""Build the game's texture arrays from CC0 scans (Poly Haven, ambientCG) and procedural layers.

  python tools/textures.py            build every layer that is missing
  python tools/textures.py brick ...  rebuild some layers
  python tools/textures.py --leaves   rebuild the foliage cards
  python tools/textures.py --sheet    contact sheet of the packed layers in the work folder

Output in public/world/textures/<px>/: `<layer>_c.webp` albedo, `<layer>_n.webp` grey sheet with four quadrants
(normal x, normal y | roughness, occlusion), which keeps full resolution where WebP would halve the chroma.
`layers.json` holds the metres covered by one repeat and shading hints. Downloads are cached in E:/mitgame/tmp/gfx/src.
"""
import io, json, sys, urllib.request, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'world'))
from kit import MATS
OUT = ROOT/'public/world/textures'
SRC = Path('E:/mitgame/tmp/gfx/src')
N = 1024
UA = {'User-Agent': 'texture-packer/1.0'}
CREDITS = ROOT/'public/world/CREDITS.txt'


# ---- sources ------------------------------------------------------------------------------------
def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def source(name):
    """Return dict of float arrays: c (linear rgb), n (tangent normal, y up), r, ao, each N x N."""
    d = SRC/name
    if not (d/'ok').exists():
        d.mkdir(parents=True, exist_ok=True)
        if name[0].islower():
            f = json.loads(fetch(f'https://api.polyhaven.com/files/{name}'))
            for key, want in (('Diffuse', 'c'), ('nor_gl', 'n'), ('Rough', 'r'), ('AO', 'ao')):
                k = next((x for x in f if x.lower() == key.lower()), None)
                if k:
                    (d/(want+'.jpg')).write_bytes(fetch(f[k]['2k' if want == 'c' else '1k']['jpg']['url']))
        else:
            z = zipfile.ZipFile(io.BytesIO(fetch(f'https://ambientcg.com/get?file={name}_1K-JPG.zip')))
            for n in z.namelist():
                for key, want in (('_Color', 'c'), ('_NormalGL', 'n'), ('_Roughness', 'r'), ('_AmbientOcclusion', 'ao')):
                    if key in n:
                        (d/(want+'.jpg')).write_bytes(z.read(n))
        (d/'ok').write_text(name)
    def img(k, mode):
        p = d/(k+'.jpg')
        return np.asarray(Image.open(p).convert(mode).resize((N, N), Image.LANCZOS), 'f4')/255 if p.exists() else None
    c, n, r, ao = img('c', 'RGB'), img('n', 'RGB'), img('r', 'L'), img('ao', 'L')
    credit(name)
    n = np.dstack([n[..., 0]*2-1, n[..., 1]*2-1]) if n is not None else np.zeros((N, N, 2), 'f4')
    return dict(c=lin(c), n=n, r=r if r is not None else np.full((N, N), .8, 'f4'), ao=ao if ao is not None else np.ones((N, N), 'f4'))


used = set()
def credit(name):
    used.add(name)


def lin(c): return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4).astype('f4')
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)
def hexlin(h): return lin(np.array([int(h[i:i+2], 16)/255 for i in (0, 2, 4)], 'f4'))
def lum(c): return c@np.array([.2126, .7152, .0722], 'f4')


# ---- periodic helpers ---------------------------------------------------------------------------
_f = np.fft.fftfreq(N)[:, None]**2+np.fft.rfftfreq(N)[None]**2


def blur(a, px):
    k = np.exp(-2*(np.pi*px)**2*_f)
    if a.ndim == 3:
        return np.dstack([blur(a[..., i], px) for i in range(a.shape[2])])
    return np.fft.irfft2(np.fft.rfft2(a)*k, s=(N, N)).astype('f4')


def noise(seed, px, aniso=(1, 1)):
    """Tileable gaussian noise with feature size about px, zero mean, unit deviation."""
    w = np.random.default_rng(seed).normal(size=(N, N))
    fy, fx = np.fft.fftfreq(N)[:, None]*aniso[1], np.fft.rfftfreq(N)[None]*aniso[0]
    a = np.fft.irfft2(np.fft.rfft2(w)*np.exp(-2*(np.pi*px)**2*(fx*fx+fy*fy)), s=(N, N))
    return ((a-a.mean())/a.std()).astype('f4')


def fbm(seed, px, octaves=5, gain=.55, **kw):
    a = sum(gain**k*noise(seed+k, px/2**k, **kw) for k in range(octaves))
    return a/a.std()


def normals(h, strength):
    """Height in pixels of relief to a tangent normal (y up, rows run downwards)."""
    dx = (np.roll(h, -1, 1)-np.roll(h, 1, 1))/2*strength
    dy = (np.roll(h, 1, 0)-np.roll(h, -1, 0))/2*strength
    k = 1/np.sqrt(1+dx*dx+dy*dy)
    return np.dstack([-dx*k, -dy*k]).astype('f4')


def cavity(h, px=12, k=1.):
    return np.clip(1+k*(h-blur(h, px)), .25, 1).astype('f4')


def grade(c, mean, flat=.6, contrast=1., sat=1., px=90):
    """Even out blotches that would betray tiling, then move the mean colour to `mean`."""
    c = np.maximum(c, 1e-4)
    if flat:
        low = np.maximum(blur(c, px), 1e-3)
        c = c*((1-flat)+flat*c.mean((0, 1))/low)
    m = c.mean((0, 1))
    c = (c/m)**contrast
    L = lum(c)[..., None]
    c = L+(c-L)*sat
    c = np.maximum(c, 0)
    return c/c.mean((0, 1))*hexlin(mean)


NEUTRAL = 'f0f0f0'      # linear .87: bright enough that the vertex tint decides the colour


# ---- layers: each returns (albedo, normal, roughness, occlusion) -----------------------------------
def scan(name, mean, flat=.6, contrast=1., sat=1., bump=1., rough=None, px=90, turn=0):
    s = source(name)
    r = s['r']
    if rough:
        r = np.clip(rough[0]+(rough[1]-rough[0])*(r-r.min())/max(float(np.ptp(r)), 1e-3), 0, 1)
    c, n, ao = grade(s['c'], mean, flat, contrast, sat, px), s['n']*bump, s['ao']
    if turn:
        c, r, ao = np.rot90(c), np.rot90(r), np.rot90(ao)
        n = np.rot90(n); n = np.dstack([-n[..., 1], n[..., 0]])
    return c, n, r, ao


def cells(cols, rows, bond=.5, gap=(.02, .02), wobble=0, seed=3):
    """Running-bond layout: cell id, distance to the joint in pixels, local coordinates 0..1."""
    y, x = np.mgrid[0:N, 0:N].astype('f4')
    if wobble:
        x, y = x+wobble*noise(seed, 24), y+wobble*noise(seed+1, 24)
    w, h = N/cols, N/rows
    row = np.floor(y/h).astype(int)
    xx = x+(row % 2)*bond*w
    col = np.floor(xx/w).astype(int)
    u, v = (xx/w) % 1, (y/h) % 1
    d = np.minimum(np.minimum(u, 1-u)*w-gap[0]*w/2, np.minimum(v, 1-v)*h-gap[1]*h/2)
    return (row % rows)*97+(col % cols), d, u, v


def pick(ids, seed, n=1):
    t = np.random.default_rng(seed).uniform(size=(100000, n)).astype('f4')
    return t[ids % 100000] if n > 1 else t[ids % 100000, 0]


def brick_dark():
    """TechShop screen: projecting headers and stretchers, orange-brown drifting into blue-black."""
    ids, d, u, v = cells(8, 24, gap=(.035, .09), wobble=.6)
    out = pick(ids, 5)
    rows = (ids//97) % 2
    h = np.clip(d/3.5, 0, 1)*(1+1.4*rows*0+1.6*(((ids % 97)+(ids//97)) % 2))
    h = h+.10*fbm(8, 5)*(d > 0)
    base = np.where((pick(ids, 9) > .22)[..., None], hexlin('7a3d28'), hexlin('3a2f38'))
    c = base*(.78+.5*out)[..., None]*(1+.10*fbm(14, 6))[..., None]
    c = np.where((d > .5)[..., None], c, hexlin('4b423c')*(1+.1*noise(3, 2))[..., None])
    return c, normals(h, 2.6), np.clip(.72+.05*fbm(4, 5), 0, 1), cavity(h, 14, .45)


def sheet_metal():
    x = (np.arange(N)/N*8) % 1                       # 8 ribs across the tile
    p = np.clip((np.abs(x-.5)-.17)/.09, 0, 1)
    h = np.repeat((1-p)[None]*15, N, 0).astype('f4')
    h += .5*fbm(3, 60, 3)
    streak = fbm(21, 6, 4, aniso=(1, .06))
    c = np.ones((N, N, 3), 'f4')*.8*(1+.05*streak+.03*fbm(6, 20))[..., None]
    return c/c.mean()*.80, normals(h, 1.), np.clip(.42+.06*streak+.05*fbm(9, 30), .2, .9), cavity(h, 20, .03)


def metal():
    c = np.ones((N, N, 3), 'f4')*(.84*(1+.025*fbm(3, 30)+.015*fbm(9, 3)))[..., None]
    return c, normals(fbm(5, 9), .10), np.clip(.40+.05*fbm(8, 24)+.02*fbm(2, 3), .2, .8), np.ones((N, N), 'f4')


def paint():
    h = fbm(5, 3, 3)
    c = np.ones((N, N, 3), 'f4')*(.87*(1+.012*fbm(3, 60)))[..., None]
    return c, normals(h, .16), np.clip(.55+.03*fbm(8, 24), 0, 1), np.ones((N, N), 'f4')


def court():
    h = fbm(5, 1.6, 2)
    c = np.ones((N, N, 3), 'f4')*(.86*(1+.03*fbm(3, 70)+.03*h))[..., None]
    return c, normals(h, .35), np.clip(.74+.05*fbm(8, 30), 0, 1), np.ones((N, N), 'f4')


def turf():
    a = [noise(s, 1.7, (1, .22)) for s in (1, 2)]+[noise(4, 1.7, (.22, 1))]
    h = np.maximum(np.maximum(a[0], a[1]), a[2]*.9)
    c = hexlin('4f8234')*(1+.28*(h-h.mean())+.05*fbm(12, 60))[..., None]
    return np.maximum(c, .01), normals(h, .8), np.clip(.82+.03*noise(6, 3), 0, 1), np.clip(.8+.16*h, .35, 1)


def track():
    s = scan('rubberized_track', '9a4335', flat=.8, contrast=.9, sat=1.1, bump=1.1, rough=(.72, .92))
    return s


def floor_tile():
    """600 mm vitrified tiles: 2.4 m repeat, slight tone change per tile and thin grey grout."""
    ids, d, u, v = cells(4, 4, bond=0, gap=(.007, .007))
    tone = pick(ids, 3)
    cloud = fbm(9, 50)
    c = np.ones((N, N, 3), 'f4')*(.88*(.97+.045*tone+.012*cloud))[..., None]
    g = d < .2
    c = np.where(g[..., None], .42, c)
    h = np.clip(d/2.5, 0, 1)*1.2
    tilt = (pick(ids, 8, 2)-.5)*.012
    n = normals(h, 1.)+tilt
    return c, n, np.where(g, .85, .20+.05*tone+.03*np.abs(cloud)), np.where(g, .7, 1.).astype('f4')


def solar():
    """One 1 x 2 m module per 2 m repeat: 6 x 12 dark cells, busbars, aluminium frame."""
    y, x = np.mgrid[0:N, 0:N].astype('f4')/N*2                 # metres
    mx, my = x % 1., y
    f = .035
    frame = (mx < f) | (mx > 1-f) | (my < f) | (my > 2-f)
    cx, cy = (mx-f)/(1-2*f)*6, (my-f)/(2-2*f)*12
    ux, uy = cx % 1, cy % 1
    gap = (np.minimum(ux, 1-ux) < .018) | (np.minimum(uy, 1-uy) < .018)
    corner = np.minimum(ux, 1-ux)+np.minimum(uy, 1-uy) < .13
    bus = np.abs((ux*4) % 1-.5) < .018
    cid = (np.floor(cy)*7+np.floor(cx)+np.floor(x)*91).astype(int)
    c = hexlin('10203f')*(.8+.5*pick(cid, 4))[..., None]
    c = np.where(bus[..., None], hexlin('6e7887'), c)
    c = np.where((gap | corner)[..., None], hexlin('aab2bb'), c)
    c = np.where(frame[..., None], hexlin('c4c8ca'), c)
    h = frame*6.
    return c.astype('f4')*(1+.04*fbm(4, 80))[..., None], normals(blur(h.astype('f4'), .8), 1.), np.where(frame, .45, .10).astype('f4'), np.ones((N, N), 'f4')


def plaza_stone():
    """Stamped sandy-yellow concrete: faint cobble stamping, trowel marks, tan and grey-green blotches."""
    s = source('Concrete036')
    ids, d, u, v = cells(10, 14, gap=(.03, .04), wobble=5, seed=40)
    tone = pick(ids, 3)
    stamp = np.clip(d/7, 0, 1)
    g = lum(s['c']); g = g/blur(g, 80)
    c = hexlin('dfb878')*(.90+.13*tone+.05*(stamp-.8))[..., None]*(g**.55)[..., None]
    pink = np.clip(fbm(31, 90)-.3, 0, 1)[..., None]*.35
    c = c*(1-pink)+c*np.array([1.02, .86, .80], 'f4')*pink
    mould = np.clip(fbm(77, 46, 6)-1.15, 0, 1)[..., None]
    c = c*(1-.55*mould)+hexlin('6d6550')*.55*mould
    h = stamp*1.3+.35*fbm(8, 7)
    return c, normals(h, .55)+s['n']*.6, np.clip(.62+.10*mould[..., 0]+.05*fbm(4, 18), 0, 1), cavity(h, 14, .18)


def stone_wall():
    """Cut laterite blocks, 0.4 x 0.2 m, pitted and rusty, with pale mortar."""
    s = source('coral_fort_wall_01')
    ids, d, u, v = cells(6, 12, gap=(.045, .085), wobble=3.5, seed=11)
    rock = lum(s['c']); rock = rock/blur(rock, 60)
    pits = np.clip(fbm(3, 5, 3)-.9, 0, 1)
    t = pick(ids, 4, 3)
    base = hexlin('7c5341')*(1-t[..., :1]*.45)+hexlin('977357')*t[..., :1]*.45
    c = base*(.72+.5*t[..., 1:2])*np.clip(rock, .35, 1.8)[..., None]**.8*(1-.55*pits)[..., None]
    lichen = np.clip(fbm(15, 40, 6)-1.2, 0, 1)[..., None]
    c = c*(1-.6*lichen)+hexlin('4b4a3c')*.6*lichen
    mortar = np.clip(1-d/2.2, 0, 1)[..., None]
    c = c*(1-mortar)+hexlin('8d8071')*(.85+.12*fbm(5, 6))[..., None]*mortar
    h = np.clip(d/5, 0, 1)*4-pits*3
    return np.maximum(c, .004), normals(h, .9)+s['n']*.75*(1-mortar), np.clip(.88+.04*fbm(2, 9), 0, 1), cavity(h, 16, .12)*s['ao']


def plaster_old():
    """Nearly even weathered paint. The scan gives only its fine grain; marks are large, faint and shapeless.
    Streaks, sills and ground damp are drawn by the shader, where they can follow the building."""
    s = source('concrete_wall_003')
    c = grade(s['c'], 'edede8', flat=1., contrast=.42, sat=.35, px=22)
    cloud = .55*fbm(61, 150, 3)+.45*fbm(67, 75, 4)
    c = c*(1+.030*cloud)[..., None]
    warm = np.clip(fbm(83, 120, 4), -1.5, 1.5)[..., None]*.012
    c = c*(1+warm*np.array([1., 0., -1.4], 'f4'))
    r = np.clip(.86+.03*fbm(5, 40), 0, 1)
    return c, normals(fbm(12, 26, 5), .30)+(s['n']-np.dstack([blur(s['n'][..., i], 30) for i in (0, 1)]))*.45, r, 1-(1-s['ao'])*.5


def paver_grey():
    s = scan('brick_pavement_03', 'b9b0a2', flat=.55, contrast=.8, sat=.5, rough=(.62, .9))
    return s


def clay_tile():
    """Mangalore tiles: 8 across by 6 down in a 2 m repeat (0.25 x 0.33 m), two water channels, butt shadow line."""
    y, x = np.mgrid[0:N, 0:N].astype('f4')
    w, l = N/8, N/6
    row = np.floor(y/l).astype(int)
    xx = x+(row % 2)*w*.5+1.2*noise(71, 40)
    col = np.floor(xx/w).astype(int)
    u, v = (xx/w) % 1, (y/l+.012*noise(72, 30)) % 1          # v runs down the slope
    ids = (row % 6)*97+(col % 8)
    prof = .62*np.exp(-((u-.5)/.07)**2)+1.0*np.exp(-((u-.03)/.075)**2)+1.0*np.exp(-((u-.97)/.06)**2)+.25*np.cos(u*np.pi*4)
    h = prof*7+v*9*1.0+pick(ids, 5)*2.
    s = source('clay_roof_tiles_03')
    g = lum(s['c']); g = np.clip(g/blur(g, 40), .4, 1.7)
    t = pick(ids, 6, 3)
    c = hexlin('a27464')*(1-.5*t[..., :1])+hexlin('7d5244')*.5*t[..., :1]
    c = c*(.80+.42*t[..., 1:2])*(g**.5)[..., None]*(1+.07*fbm(4, 18))[..., None]
    black = np.clip(fbm(55, 60, 6, aniso=(1, .55))-.47, 0, 1)[..., None]
    c = c*(1-.72*np.minimum(black, .9))+hexlin('2f2a25')*.72*np.minimum(black, .9)
    shade = np.clip(v/.10, 0, 1)
    ao = np.clip(.35+.65*shade, 0, 1)*np.clip(.72+.3*prof, .5, 1)
    c = c*(.45+.55*shade)[..., None]
    return c, normals(blur(h, .8), .55), np.clip(.78+.08*black[..., 0]+.03*fbm(9, 8), 0, 1), ao.astype('f4')


# layer: (builder, metres per repeat (64/n), hint: breakup 0 pattern / 1 stochastic, puddles, normal strength)
L = {
    'plaster':      (lambda: scan('Plaster001', NEUTRAL, flat=.96, contrast=.22, sat=.12, bump=.4, rough=(.78, .95)), 32, 1, 0),
    'plaster_old':  (plaster_old, 16, 1, 0),
    'concrete':     (lambda: scan('Concrete036', 'e8e8e6', flat=.95, contrast=.5, sat=.45, bump=1., rough=(.66, .94), px=70), 16, 1, .8),
    'brick':        (lambda: scan('red_brick', '99503b', flat=.8, contrast=.92, sat=.95, bump=1.1, rough=(.66, .93)), 46, 0, .15),
    'brick_dark':   (brick_dark, 32, 0, 0),
    'clay_tile':    (clay_tile, 32, 0, 0),
    'sheet_metal':  (sheet_metal, 32, 0, 0),
    'metal':        (metal, 64, 1, .3),
    'granite':      (lambda: scan('Granite005A', 'b4aaa2', flat=.8, contrast=1., sat=.7, rough=(.34, .52)), 64, 1, .7),
    'granite_dark': (lambda: scan('Granite002B', '4a3c38', flat=.8, contrast=.62, sat=.8, rough=(.26, .42)), 64, 1, .7),
    'plaza_stone':  (plaza_stone, 16, 1, 1),
    'paver_red':    (lambda: scan('brick_pavement', '7c5249', flat=.65, contrast=.8, sat=.55, bump=1., rough=(.60, .88)), 32, 0, .8),
    'paver_grey':   (paver_grey, 26, 0, .8),
    'asphalt':      (lambda: scan('asphalt_04', '7d7872', flat=.75, contrast=1.05, sat=.35, bump=1.2, rough=(.74, .96)), 16, 1, 1),
    'cobble':       (lambda: scan('cobblestone_floor_08', '8f877c', flat=.5, contrast=.9, sat=.8, rough=(.6, .9)), 32, 0, .6),
    'grass':        (lambda: scan('Grass004', '737948', flat=.8, contrast=.85, sat=.7, bump=.9, rough=(.78, .96)), 32, 1, .4),
    'laterite':     (lambda: scan('red_laterite_soil_stones', '8f6244', flat=.7, contrast=1., sat=.85, bump=1.1, rough=(.78, .97)), 32, 1, .9),
    'forest_floor': (lambda: scan('forest_leaves_03', '6b563f', flat=.6, contrast=.95, sat=.9, rough=(.7, .95)), 28, 1, .3),
    'stone_wall':   (stone_wall, 32, 0, 0),
    'track':        (track, 32, 1, .7),
    'turf':         (turf, 64, 1, .3),
    'court':        (court, 64, 1, .9),
    'floor_tile':   (floor_tile, 80/3, 0, .8),
    'wood':         (lambda: scan('wood_planks', '96633c', flat=.6, contrast=.9, sat=.9, rough=(.45, .75)), 43, 0, 0),
    'solar':        (solar, 32, 0, 0),
    'fabric':       (lambda: scan('Fabric036', NEUTRAL, flat=.9, contrast=.8, sat=.2, rough=(.86, .98)), 64, 1, 0),
    'paint':        (paint, 64, 1, 0),
    'marble':       (lambda: scan('Marble012', 'eeeeea', flat=.5, contrast=.8, sat=.5, rough=(.12, .22)), 32, 1, .4),
    'sand':         (lambda: scan('sand_01', 'c2a273', flat=.8, contrast=.8, sat=.7, rough=(.85, .98)), 43, 1, .5),
}
# 80/3 repeats of 2.4 m do not fit 64 m, so floor tiles use 0.64 m modules instead: 25 repeats of 2.56 m.
L['floor_tile'] = (floor_tile, 25, 0, .8)


# ---- foliage cards --------------------------------------------------------------------------------
# One texture array for all plants: colour on the left half of each image, coverage on the right.
CARDS = ['broad', 'round', 'glossy', 'pinnate', 'gulmohar', 'ashoka', 'needle', 'bamboo', 'coconut', 'areca', 'shrub', 'ixora', 'hibiscus',
         'bougain', 'hedge', 'bark', 'palm']
S = 1024            # working size; shipped at 512 and 256


def leafset(name):
    """Cut an ambientCG leaf atlas into single leaves with the stalk at the bottom."""
    d = SRC/name
    if not (d/'ok').exists():
        d.mkdir(parents=True, exist_ok=True)
        z = zipfile.ZipFile(io.BytesIO(fetch(f'https://ambientcg.com/get?file={name}_1K-JPG.zip')))
        for n in z.namelist():
            for key, want in (('_Color', 'c'), ('_Opacity', 'a')):
                if key in n:
                    (d/(want+'.jpg')).write_bytes(z.read(n))
        (d/'ok').write_text(name)
    credit(name)
    c, a = Image.open(d/'c.jpg').convert('RGB'), Image.open(d/'a.jpg').convert('L')
    small = np.asarray(a.resize((256, 256)))>60
    lab, n = np.zeros((256, 256), int), 0
    for y, x in zip(*np.nonzero(small)):
        if lab[y, x]: continue
        n += 1; stack = [(y, x)]; lab[y, x] = n
        while stack:
            j, i = stack.pop()
            for q, p in ((j+1, i), (j-1, i), (j, i+1), (j, i-1)):
                if 0 <= q < 256 and 0 <= p < 256 and small[q, p] and not lab[q, p]:
                    lab[q, p] = n; stack.append((q, p))
    out, f = [], c.width/256
    for k in range(1, n+1):
        ys, xs = np.nonzero(lab == k)
        if len(ys) < 120: continue
        box = [int((v)*f) for v in (max(xs.min()-1, 0), max(ys.min()-1, 0), min(xs.max()+2, 256), min(ys.max()+2, 256))]
        im = c.crop(box).convert('RGBA'); im.putalpha(a.crop(box))
        # stand the leaf upright, then cut the bare stalk so that the blade starts at the twig
        yy, xx = np.nonzero(np.asarray(im)[..., 3] > 128); w, v = np.linalg.eigh(np.cov(np.stack([xx, yy])))
        deg = np.degrees(np.arctan2(v[1, 1], v[0, 1])) % 180-90
        im = im.rotate(deg, Image.BICUBIC, expand=True) if abs(deg) > 6 else im
        m = np.asarray(im)[..., 3] > 128; wide = m.sum(1); rows = np.nonzero(wide > wide.max()*.16)[0]; cols = np.nonzero(m.any(0))[0]
        out.append(im.crop((cols[0], rows[0], cols[-1]+1, min(rows[-1]+4, im.height))))
    return out


def tone(im, rgbmul, sat=1.):
    v = np.asarray(im).astype('f4'); L = v[..., :3].mean(-1, keepdims=True)
    v[..., :3] = np.clip((L+(v[..., :3]-L)*sat)*np.array(rgbmul, 'f4'), 0, 255)
    return Image.fromarray(v.astype('u1'), 'RGBA')


def level(leaves, want):
    """Bring a leaf set to one mean colour so species keep their own green."""
    m = np.concatenate([np.asarray(i)[np.asarray(i)[..., 3] > 128][:, :3] for i in leaves]).astype('f4').mean(0)
    w = np.array([int(want[i:i+2], 16) for i in (0, 2, 4)], 'f4')
    return [tone(i, w/m) for i in leaves]


def stamp(cv, im, x, y, size, deg, shade=1., squash=1.):
    """Paste a leaf whose stalk sits at (x, y) and which points along deg (90 is up)."""
    k = size/im.height
    im = im.resize((max(2, int(im.width*k*squash)), max(2, int(size))), Image.LANCZOS)
    pad = Image.new('RGBA', (im.width, im.height*2)); pad.paste(im, (0, 0))
    r = pad.rotate(deg-90, Image.BICUBIC, expand=True)
    if shade != 1: r = tone(r, (shade, shade, shade*.92))
    cv.alpha_composite(r, (max(0, int(x-r.width/2)), max(0, int(y-r.height/2)))) if -r.width/2 < x < cv.width and -r.height/2 < y < cv.height else None


def blank(): return Image.new('RGBA', (S*2, S*2))
def crop(cv):
    """Fit the whole spray into one card, so that no leaf is cut by the card edge."""
    a = np.asarray(cv)[..., 3] > 40; y, x = np.nonzero(a); cx, cy = (x[0:].min()+x.max())/2, (y.min()+y.max())/2; r = max(x.max()-x.min(), y.max()-y.min())/2+S*.012
    return cv.crop((int(cx-r), int(cy-r), int(cx+r), int(cy+r))).resize((S, S), Image.LANCZOS)


def twig(rng, cv, leaves, x, y, deg, length, size, n, spread=55, droop=0., shade=(.5, 1.), stem='5a4a30', squash=1., alt=True, curl=14):
    """A stem with leaves on both sides, drawn from the tip backwards so near leaves overlap far ones."""
    d = ImageDraw.Draw(cv); pts = [(x, y)]; a = deg
    for _ in range(n):
        a += rng.normal(0, 4)-droop*np.cos(np.radians(a)); st = length/n
        pts.append((pts[-1][0]+st*np.cos(np.radians(a)), pts[-1][1]-st*np.sin(np.radians(a))))
    d.line(pts, fill=tuple(int(stem[i:i+2], 16) for i in (0, 2, 4))+(255,), width=max(2, int(size*.035)), joint='curve')
    for k in range(n, 0, -1):
        px_, py_ = pts[k]; aa = np.degrees(np.arctan2(pts[k-1][1]-py_, px_-pts[k-1][0]))
        for side in ((-1, 1) if alt else (rng.choice([-1, 1]),)):
            sh = rng.uniform(*shade)
            stamp(cv, leaves[rng.integers(len(leaves))], px_, py_, size*rng.uniform(.72, 1.12)*(1-.25*(k/n)**3), aa+side*(spread+rng.normal(0, curl)), sh, squash*rng.uniform(.75, 1.))
    stamp(cv, leaves[rng.integers(len(leaves))], *pts[-1], size, a, shade[1], squash)


def cluster(seed, leaves, size, twigs=9, reach=.46, n=6, **kw):
    """A round spray of twigs from the card centre: dark ones behind, bright ones in front."""
    rng = np.random.default_rng(seed); cv = blank(); c = S
    for t in range(twigs):
        f = t/max(twigs-1, 1); a = 360*t*.381966+rng.uniform(-14, 14); r0 = rng.uniform(0, .10)*S
        twig(rng, cv, leaves, c+r0*np.cos(np.radians(a+90)), c+r0*np.sin(np.radians(a+90)), a, S*reach*rng.uniform(.72, 1.), size, n, shade=(.42+.30*f, .66+.40*f), **kw)
    return crop(cv)


def frond(seed, leaflets, colour, width, droop, stem, curve=0., gap=1.):
    """A palm leaf from the bottom centre to the top, leaflets drawn as tapered blades."""
    rng = np.random.default_rng(seed); cv = Image.new('RGBA', (S*2, S*2)); d = ImageDraw.Draw(cv)
    base = np.array([int(colour[i:i+2], 16) for i in (0, 2, 4)], 'f4'); st = tuple(int(stem[i:i+2], 16) for i in (0, 2, 4))+(255,)
    P = lambda t: (S+curve*S*np.sin(t*np.pi)*.12, S*2*(1-t*.985)-6)
    for k in range(leaflets):
        t = .07+.92*(k+.5)/leaflets; x, y = P(t); L = width*S*np.clip(np.sin((t*.90+.09)*np.pi), 0, 1)**.62*rng.uniform(.88, 1.06)
        for side in (-1, 1):
            a = np.radians(72-52*t+rng.normal(0, 3)); ex, ey = x+side*L*np.sin(a), y-L*np.cos(a); mx, my = x+side*L*.55*np.sin(a+.08), y-L*.55*np.cos(a+.08)
            ey += droop*L*.35; w = 15*gap*(1-.35*t); nx, ny = np.cos(a), side*np.sin(a); s = rng.uniform(.66, 1.12)*(.92 if side < 0 else 1.06)
            col = tuple(int(v) for v in np.clip(base*s*(1.+.10*rng.normal(size=3)*np.array([1, .3, .4])), 0, 255))+(255,)
            d.polygon([(x-nx*w*.5, y-ny*w*.5), (mx-nx*w*.62, my-ny*w*.62), (ex, ey), (mx+nx*w*.62, my+ny*w*.62), (x+nx*w*.5, y+ny*w*.5)], fill=col)
            d.line([(x, y), (mx, my), (ex, ey)], fill=tuple(int(v*.8) for v in col[:3])+(255,), width=2)
    d.line([P(t) for t in np.linspace(0, 1, 40)], fill=st, width=16); d.line([P(t) for t in np.linspace(0, .45, 20)], fill=st, width=26)
    return cv.resize((S, S), Image.LANCZOS)


def needles(seed):
    """Casuarina: thin drooping grey-green wands."""
    rng = np.random.default_rng(seed); cv = blank(); d = ImageDraw.Draw(cv)
    for t in range(230):
        f = t/229; a = rng.uniform(0, 2*np.pi); r = rng.uniform(0, .30)*S; x, y = S+r*np.cos(a), S+r*np.sin(a)-S*.10; h = a if rng.random() < .65 else rng.uniform(0, 2*np.pi)
        L = S*rng.uniform(.10, .26); vx, vy = np.cos(h), np.sin(h); pts = [(x, y)]
        for k in range(9):
            vy += .16; n = np.hypot(vx, vy); pts.append((pts[-1][0]+vx/n*L/9, pts[-1][1]+vy/n*L/9))
        g = (.52+.5*f)*rng.uniform(.85, 1.15); d.line(pts, fill=(int(98*g), int(110*g), int(76*g), 255), width=5, joint='curve')
    return crop(cv)


def petals(colour, n=5, heart='f2d24a', size=150, narrow=.62):
    im = Image.new('RGBA', (size, size)); d = ImageDraw.Draw(im); c = size/2; b = [int(colour[i:i+2], 16) for i in (0, 2, 4)]
    for k in range(n):
        a = 2*np.pi*k/n
        pts = [(c+r*c*np.cos(a+w*narrow), c+r*c*np.sin(a+w*narrow)) for r, w in ((.06, 0), (.55, -.72), (.93, -.42), (.98, 0), (.93, .42), (.55, .72))]
        d.polygon(pts, fill=tuple(int(v*(.80+.2*(k % 2))) for v in b)+(255,)); d.line([(c, c), pts[3]], fill=tuple(int(v*.7) for v in b)+(255,), width=2)
    d.ellipse([c-size*.07, c-size*.07, c+size*.07, c+size*.07], fill=tuple(int(heart[i:i+2], 16) for i in (0, 2, 4))+(255,))
    return im


def scatter(im, flower, count, seed, size, r=.40, shade=(.75, 1.15), clump=0):
    rng = np.random.default_rng(seed); cv = blank(); cv.alpha_composite(im, (S//2, S//2)); f = np.asarray(im)[..., 3]
    for _ in range(count):
        a, q = rng.uniform(0, 2*np.pi), r*S*np.sqrt(rng.uniform()); x, y = S+q*np.cos(a), S+q*np.sin(a)
        for _ in range(max(1, clump)):
            u, v = (x+rng.normal(0, size*.42), y+rng.normal(0, size*.30)) if clump else (x, y)
            if f[int(np.clip(v-S//2, 0, S-1)), int(np.clip(u-S//2, 0, S-1))] < 100: continue
            s = size*rng.uniform(.7, 1.1); g = tone(flower.resize((int(s), int(s*rng.uniform(.6, 1.))), Image.LANCZOS).rotate(rng.uniform(0, 360), Image.BICUBIC, expand=True), (rng.uniform(*shade),)*3)
            cv.alpha_composite(g, (int(u-g.width/2), int(v-g.height/2)))
    return crop(cv)


def bark(kind):
    s = source('bark_brown_02' if kind == 'bark' else 'palm_tree_bark')
    c = grade(s['c'], '76685a' if kind == 'bark' else '94897a', flat=.8, contrast=.95, sat=.55)
    return Image.fromarray((np.dstack([srgb(c), np.ones((N, N))])*255).astype('u1'), 'RGBA')


def card(name):
    L = lambda n, col: level(leafset(n), col)
    # greens measured on campus photos: hue 70 to 87, saturation .25 to .45
    if name == 'broad': return cluster(1, L('LeafSet022', '65723f'), 128, 19, n=9, squash=.95)
    if name == 'round': return cluster(2, L('LeafSet024', '707a45'), 104, 20, n=10)
    if name == 'glossy': return cluster(3, L('LeafSet018', '4c5b33'), 138, 18, n=8, squash=1.05)
    if name == 'pinnate': return cluster(4, L('LeafSet002', '69753d'), 112, 22, n=11, spread=48, squash=.95)
    if name == 'gulmohar':
        im = cluster(5, L('LeafSet002', '78844a'), 92, 24, n=12, spread=60, squash=.8)
        return scatter(im, petals('d8421f', 5, 'f0b03a'), 8, 9, 46, clump=6)
    if name == 'ashoka': return cluster(6, L('LeafSet013', '53653a'), 250, 17, n=8, spread=38, droop=6, squash=1.15)
    if name == 'needle': return needles(7)
    if name == 'bamboo': return cluster(8, L('LeafSet013', '939c55'), 210, 19, n=8, spread=40, droop=5, squash=.9)
    if name == 'coconut': return frond(9, 74, '7f8b4a', 1.0, .55, '9a8a4c')
    if name == 'areca': return frond(10, 40, '80914a', 1.0, .25, 'a8a24a', gap=2.4)
    if name == 'shrub': return cluster(11, L('LeafSet001', '6b783f'), 118, 19, n=8)
    if name == 'ixora': return scatter(cluster(12, L('LeafSet022', '5a6a3a'), 135, 17, n=7), petals('d9553a', 4, 'f2a04a', narrow=.5), 11, 5, 40, clump=16)
    if name == 'hibiscus': return scatter(cluster(13, L('LeafSet001', '5c6b3c'), 150, 17, n=7), petals('cf2436', 5, 'f3d86a', narrow=.80), 5, 6, 150, r=.34)
    if name == 'bougain': return scatter(cluster(14, L('LeafSet024', '64713f'), 105, 16, n=8), petals('c04684', 3, 'f4efd8', narrow=1.), 26, 7, 56, r=.44, clump=9)
    if name == 'hedge': return cluster(15, L('LeafSet024', '6a783d'), 92, 30, n=10, reach=.52)
    return bark(name)


def leaves():
    cards = []
    for k in CARDS:
        im = card(k); v = np.asarray(im).astype('f4')/255; a = v[..., 3]
        # spread leaf colour into the gaps, so mip levels never pick up black
        rgb_, w = v[..., :3]*a[..., None], a.copy(); fill = rgb_/np.maximum(w, 1e-3)[..., None]
        for r in (3, 9, 30, 120):
            m, b = blur(w, r), blur(rgb_, r); hole = np.clip(1-w*4, 0, 1)[..., None]
            fill = fill*(1-hole)+np.clip(b/np.maximum(m, 1e-4)[..., None], 0, 1)*hole
            rgb_, w = np.maximum(rgb_, 0), w
            if r < 120: rgb_ = fill*np.maximum(a, m*1.0)[..., None]; w = np.maximum(a, m*1.0)
        cards.append((Image.fromarray((np.clip(np.where(a[..., None] > .5, v[..., :3], fill), 0, 1)*255).astype('u1')), Image.fromarray((a*255).astype('u1'))))
        print('card', k, f'cover {(a > .5).mean():.2f}', flush=True)
    for px in (512, 256):
        d = OUT/f'leaf{px}'; d.mkdir(parents=True, exist_ok=True); total = 0
        for k, (c, a) in zip(CARDS, cards):
            s = Image.new('RGB', (px*2, px)); s.paste(c.resize((px, px), Image.LANCZOS)); s.paste(a.resize((px, px), Image.LANCZOS).convert('RGB'), (px, 0))
            s.save(d/(k+'.webp'), quality=78, method=6); total += (d/(k+'.webp')).stat().st_size
        print('leaves', px, total//1024, 'kB')
    sheet = Image.new('RGB', (6*300, 3*300), (150, 190, 230))
    for i, (c, a) in enumerate(cards): sheet.paste(c.resize((296, 296)), (i % 6*300, i//6*300), a.resize((296, 296)))
    sheet.save('E:/mitgame/tmp/gfx/leaves.jpg', quality=88)


def save(name, sizes=(1024, 512, 256)):
    c, n, r, ao = L[name][0]()
    c8 = Image.fromarray((srgb(c)*255+.5).astype('u1'))
    n = np.clip(n, -1, 1)
    quads = [n[..., 0]*.5+.5, n[..., 1]*.5+.5, np.broadcast_to(r, (N, N)), np.broadcast_to(ao, (N, N))]
    quads = [Image.fromarray((np.clip(q, 0, 1)*255+.5).astype('u1')) for q in quads]
    size = {}
    for px in sizes:
        d = OUT/str(px); d.mkdir(parents=True, exist_ok=True)
        q = {1024: 80, 512: 82, 256: 80}[px]
        c8.resize((px, px), Image.LANCZOS).save(d/(name+'_c.webp'), quality=q, method=6)
        half = max(256, px//2) if px > 256 else 128
        s = Image.new('L', (half*2, half*2))
        for k, im in enumerate(quads):
            s.paste(im.resize((half, half), Image.LANCZOS), (k % 2*half, k//2*half))
        s.convert('RGB').save(d/(name+'_n.webp'), quality=84 if px > 256 else 80, method=6)
        size[px] = [(d/f'{name}_{k}.webp').stat().st_size//1024 for k in 'cn']
    print(f'{name:13s}', size, flush=True)


def finish():
    meta = {}
    for k in MATS:
        if k in L:
            _, n, stoch, puddle = L[k]
            meta[k] = dict(repeat=n, stoch=stoch, puddle=puddle)
    (OUT/'layers.json').write_text(json.dumps(meta, separators=(',', ':')))
    names = {'scans': sorted(d.name for d in SRC.iterdir() if (d/'ok').exists() and d.name in USED_BY)}
    lines = ['Assets in the MIT Game world', '', 'Map data: (c) OpenStreetMap contributors, ODbL 1.0.', '',
             'Textures: made from CC0 scans, recoloured and repacked by tools/textures.py. No attribution is required; listed with thanks.']
    for s in names['scans']:
        lines.append(f'- {s}: '+('Poly Haven, https://polyhaven.com/a/'+s if s[0].islower() else 'ambientCG, https://ambientcg.com/a/'+s)+' (CC0 1.0)')
    lines += ['', 'Everything else in public/world/textures is procedural and made for this game.', '']
    old = CREDITS.read_text(encoding='utf8') if CREDITS.exists() else ''
    mark = '--- other assets ---'
    CREDITS.write_text('\n'.join(lines)+mark+(old.split(mark)[1] if mark in old else '\n'), encoding='utf8')


USED_BY = {'LeafSet001', 'LeafSet002', 'LeafSet013', 'LeafSet018', 'LeafSet022', 'LeafSet024', 'bark_brown_02', 'palm_tree_bark', 'Plaster001', 'concrete_wall_003', 'Concrete036', 'red_brick', 'Granite005A', 'Granite002B', 'brick_pavement', 'brick_pavement_03',
           'asphalt_04', 'cobblestone_floor_08', 'Grass004', 'red_laterite_soil_stones', 'forest_leaves_03', 'rubberized_track', 'wood_planks',
           'Fabric036', 'Marble012', 'sand_01', 'coral_fort_wall_01', 'clay_roof_tiles_03'}

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if '--leaves' in sys.argv or not (OUT/'leaf256/palm.webp').exists():
        leaves(); finish()
        if '--leaves' in sys.argv: sys.exit()
    if '--sheet' not in sys.argv:
        for k in args or [k for k in L if not (OUT/'256'/(k+'_n.webp')).exists()]:
            save(k)
        finish()
    names = args or list(L)
    w = 380 if len(names) > 6 else 760
    cols = 6 if len(names) > 6 else 2
    sh = Image.new('RGB', (cols*w, -(-len(names)//cols)*(w//2+14)))
    dr = ImageDraw.Draw(sh)
    for i, k in enumerate(names):
        x, y = i % cols*w, i//cols*(w//2+14)
        dr.text((x+2, y+1), f'{k}  {64/L[k][1]:.2f} m', fill='yellow')
        for j, s in enumerate('cn'):
            sh.paste(Image.open(OUT/'1024'/f'{k}_{s}.webp').resize((w//2-2, w//2-2)), (x+j*w//2, y+14))
    sh.save('E:/mitgame/tmp/gfx/sheet.jpg', quality=88)
