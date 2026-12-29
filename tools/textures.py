"""Build the game's texture arrays from CC0 scans (Poly Haven, ambientCG) and procedural layers.

  python tools/textures.py            build every layer that is missing
  python tools/textures.py brick ...  rebuild some layers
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
    ids, d, u, v = cells(5, 10, gap=(.045, .085), wobble=3.5, seed=11)
    rock = lum(s['c']); rock = rock/blur(rock, 60)
    pits = np.clip(fbm(3, 5, 3)-.9, 0, 1)
    t = pick(ids, 4, 3)
    base = hexlin('a4512f')*(1-t[..., :1]*.45)+hexlin('b9774a')*t[..., :1]*.45
    c = base*(.72+.5*t[..., 1:2])*np.clip(rock, .35, 1.8)[..., None]**.8*(1-.55*pits)[..., None]
    lichen = np.clip(fbm(15, 40, 6)-1.2, 0, 1)[..., None]
    c = c*(1-.6*lichen)+hexlin('4b4a3c')*.6*lichen
    mortar = np.clip(1-d/2.2, 0, 1)[..., None]
    c = c*(1-mortar)+hexlin('a89a86')*(.85+.12*fbm(5, 6))[..., None]*mortar
    h = np.clip(d/5, 0, 1)*4-pits*3
    return np.maximum(c, .004), normals(h, .9)+s['n']*.75*(1-mortar), np.clip(.88+.04*fbm(2, 9), 0, 1), cavity(h, 16, .12)*s['ao']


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
    c = hexlin('b0593a')*(1-.5*t[..., :1])+hexlin('8c3f2b')*.5*t[..., :1]
    c = c*(.80+.42*t[..., 1:2])*(g**.5)[..., None]*(1+.07*fbm(4, 18))[..., None]
    black = np.clip(fbm(55, 60, 6, aniso=(1, .55))-.55, 0, 1)[..., None]
    c = c*(1-.72*np.minimum(black, .9))+hexlin('2f2a25')*.72*np.minimum(black, .9)
    shade = np.clip(v/.10, 0, 1)
    ao = np.clip(.35+.65*shade, 0, 1)*np.clip(.72+.3*prof, .5, 1)
    c = c*(.45+.55*shade)[..., None]
    return c, normals(blur(h, .8), .55), np.clip(.78+.08*black[..., 0]+.03*fbm(9, 8), 0, 1), ao.astype('f4')


# layer: (builder, metres per repeat (64/n), hint: breakup 0 pattern / 1 stochastic, puddles, normal strength)
L = {
    'plaster':      (lambda: scan('Plaster001', NEUTRAL, flat=.9, contrast=.55, sat=.3, bump=.75, rough=(.78, .95)), 32, 1, 0),
    'plaster_old':  (lambda: scan('concrete_wall_003', 'ecece6', flat=.75, contrast=.62, sat=.55, bump=.9, rough=(.74, .95), px=140), 16, 1, 0),
    'concrete':     (lambda: scan('Concrete036', 'e8e8e6', flat=.7, contrast=.75, sat=.5, bump=1., rough=(.66, .94)), 16, 1, .8),
    'brick':        (lambda: scan('red_brick', '9c4a33', flat=.8, contrast=.92, sat=1.08, bump=1.1, rough=(.66, .93)), 46, 0, .15),
    'brick_dark':   (brick_dark, 32, 0, 0),
    'clay_tile':    (clay_tile, 32, 0, 0),
    'sheet_metal':  (sheet_metal, 32, 0, 0),
    'metal':        (metal, 64, 1, .3),
    'granite':      (lambda: scan('Granite005A', 'b4aaa2', flat=.8, contrast=1., sat=.7, rough=(.34, .52)), 64, 1, .7),
    'granite_dark': (lambda: scan('Granite002B', '4a3c38', flat=.8, contrast=.62, sat=.8, rough=(.26, .42)), 64, 1, .7),
    'plaza_stone':  (plaza_stone, 16, 1, 1),
    'paver_red':    (lambda: scan('brick_pavement', '86453d', flat=.6, contrast=.85, sat=.95, bump=1., rough=(.60, .88)), 32, 0, .8),
    'paver_grey':   (paver_grey, 26, 0, .8),
    'asphalt':      (lambda: scan('asphalt_04', '6b6a69', flat=.75, contrast=1.05, sat=.35, bump=1.2, rough=(.74, .96)), 16, 1, 1),
    'cobble':       (lambda: scan('cobblestone_floor_08', '8f877c', flat=.5, contrast=.9, sat=.8, rough=(.6, .9)), 32, 0, .6),
    'grass':        (lambda: scan('Grass004', '5f7a33', flat=.8, contrast=.85, sat=.85, bump=.9, rough=(.78, .96)), 32, 1, .4),
    'laterite':     (lambda: scan('red_laterite_soil_stones', '97543a', flat=.7, contrast=1., sat=1., bump=1.1, rough=(.78, .97)), 32, 1, .9),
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


USED_BY = {'Plaster001', 'concrete_wall_003', 'Concrete036', 'red_brick', 'Granite005A', 'Granite002B', 'brick_pavement', 'brick_pavement_03',
           'asphalt_04', 'cobblestone_floor_08', 'Grass004', 'red_laterite_soil_stones', 'forest_leaves_03', 'rubberized_track', 'wood_planks',
           'Fabric036', 'Marble012', 'sand_01', 'coral_fort_wall_01', 'clay_roof_tiles_03'}

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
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
