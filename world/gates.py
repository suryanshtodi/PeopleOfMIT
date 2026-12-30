"""Campus gates 1, 2, 3, 4, 5 and 8. Positions from the April 2025 aerial and the map; no dated photo of a numbered gate exists.

Pillars and booth follow the owner's Block 5 road photo, the three name walls follow signs seen in a 2026 campus tour. Which
sign stands at which gate is a guess. Barriers stand open: everybody can walk and ride through.
"""
from math import cos, radians, sin
import place
from build import piece
from plaza import pot, real, tube

YELLOW, WHITE, FASCIA = 'e2b04a', 'f3f2ec', 'd9dad4'
BRONZE, GREEN = 'b98a3e', '1f4a38'
# number: road centre (e, n), direction into the campus, half width to the pillars left and right
GATES = {1: ((-189.9, 618.3), 5.2, 6.1, 6.3), 2: ((-6.4, 52.2), 101.8, 6., 5.8), 3: ((-204.5, -63.1), 4.7, 5.3, 3.8),
         4: ((-269.6, -283.6), -31.8, 4., 4.), 5: ((-272., -512.6), -23.3, 4.2, 4.4), 8: ((90.6, 787.), -82.1, 5., 3.6)}


class Site:
    """Frame on the road: +y goes into the campus, x to the right, z = 0 on the road surface."""
    def __init__(self, p, n):
        (self.e, self.n), self.deg, self.left, self.right = GATES[n]
        self.p, self.z = p, place.ground(self.e, self.n)
        self.c, self.s = cos(radians(self.deg-90)), sin(radians(self.deg-90))

    def g(self, x, y):
        return place.ground(self.e+x*self.c-y*self.s, self.n+x*self.s+y*self.c)-self.z

    def frame(self):
        o = self.p.origin
        return self.p.at(self.e-o[0], self.n-o[1], self.z-o[2], self.deg-90)


def pillar(s, x, y=0., h=2.6):
    p, g = s.p, s.g(x, y)
    p.box(x-.36, x+.36, y-.36, y+.36, g-.4, g+.3, 'plaster_old', 'b98f3c', skip='b')
    p.box(x-.3, x+.3, y-.3, y+.3, g+.3, g+h, 'plaster_old', YELLOW, skip='tb')
    p.box(x-.38, x+.38, y-.38, y+.38, g+h, g+h+.12, 'plaster', WHITE)
    if p.lod < 2:
        p.lathe([(.05, g+h+.12), (.05, g+h+.2), (.15, g+h+.26), (.18, g+h+.38), (.13, g+h+.5), (0, g+h+.55)], 'glow', 'fff0cf', 10 if p.lod == 0 else 6, x, y)
        p.light(x, y, g+h+.4, 'wall', 'ffe0a8', .8)
    p.block([(x-.36, y-.36), (x+.36, y-.36), (x+.36, y+.36), (x-.36, y+.36)], g-.4, g+h)


def booth(s, n, x, y, w=2., d=2., roof='flat', turn=0.):
    """White glazed guard booth, the window to the road at local -x of its own frame turned by turn degrees."""
    p, g = s.p, s.g(x, y)
    with p.at(x, y, g, turn):
        a, b = w/2, d/2
        p.box(-a-.25, a+.25, -b-.25, b+.25, -.4, .12, 'concrete', 'b5b1a6', skip='b')
        p.box(-a, a, -b, b, .12, 1., 'plaster', WHITE, skip='tb')
        p.box(-a+.03, a-.03, -b+.03, b-.03, 1., 2.3, 'glass', '7f979c', skip='tb')
        p.box(-a, a, -b, b, 2.3, 2.6, 'plaster', WHITE, skip='tb')
        if p.lod < 2:
            for i in (-1, 1):
                for j in (-1, 1):
                    p.box(i*a-.07, i*a+.07, j*b-.07, j*b+.07, .12, 2.6, 'plaster', WHITE, skip='tb')
            for i in (-1, 1):
                p.box(i*a-.045, i*a+.045, -.035, .035, 1., 2.3, 'metal', FASCIA, skip='tb'); p.box(-.035, .035, i*b-.045, i*b+.045, 1., 2.3, 'metal', FASCIA, skip='tb')
            p.box(-a-.12, -a, -b+.15, b-.15, .96, 1.02, 'granite', '6a6762')          # sill for the visitor book
        if p.lod == 0:
            p.box(-a-.09, -a-.02, -.2, .12, 1.02, 1.05, 'paint', '2f4f7a'); p.box(.1, .85, b, b+.03, .14, 2.2, 'metal', 'cfd3d3', skip='s')
            p.cyl(.74, b+.05, 1.1, 1.2, .02, 'metal', '55595b', 6)
        if roof == 'flat':
            p.box(-a-.35, a+.35, -b-.35, b+.35, 2.6, 2.8, 'plaster_old', FASCIA, top=('concrete', '9c9d99'))
        else:                                                       # blue sheet on a low slope
            q = [(-a-.45, -b-.7, 2.58), (a+.45, -b-.7, 2.58), (a+.45, b+.4, 3.0), (-a-.45, b+.4, 3.0)]
            p.face(q, 'sheet_metal', '2f6fae'); p.face([(u, v, z-.05) for u, v, z in q[::-1]], 'sheet_metal', 'b9c2c6')
            for u, v in (((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b))):
                z = lambda t: 2.75+(t[1]+b)*.33
                p.face([(*u, 2.6), (*v, 2.6), (*v, z(v)), (*u, z(u))], 'plaster', WHITE)
        p.sign(f'GATE {n}', 0, -b-(.36 if roof == 'flat' else .02), 2.7 if roof == 'flat' else 2.45, 1.3, .17, 'letters', '20394a', FASCIA)
        tube(p, 0, 0, 2.55, 1., 0, .5)
        p.block([(-a, -b), (a, -b), (a, b), (-a, b)], -.4, 2.8)
        p.spot(f'gate-{n}-booth', 'info', -a-.75, 0, -g+s.g(x-(a+.75)*cos(radians(turn)), y-(a+.75)*sin(radians(turn))), 0, label=f'Gate {n} security')


def boom(s, x, L, way, y=0.):
    """Open barrier: cabinet beside the lane, striped arm standing almost upright. way is the side of the lane it closes."""
    p, g = s.p, s.g(x, y)
    p.box(x-.17, x+.17, y-.2, y+.2, g, g+1.02, 'paint', 'd9731f', skip='b'); p.box(x-.19, x+.19, y-.22, y+.22, g+1.02, g+1.08, 'paint', '3a3d3f', skip='b')
    n, a = 8, radians(82)
    dx, dz = way*cos(a), sin(a)
    if p.lod < 2:
        for k in range(-1, n):
            u, v = L*k/n, L*(k+1)/n
            p.tube([(x+dx*u, y-.26, g+.92+dz*u), (x+dx*v, y-.26, g+.92+dz*v)], .045 if k >= 0 else .08, 'paint', '3a3d3f' if k < 0 else 'c8262c' if k % 2 else WHITE, 6)
    p.block([(x-.2, y-.3), (x+.2, y-.3), (x+.2, y+.22), (x-.2, y+.22)], g-.2, g+1.1)


def wing(s, x0, x1, y0=0., y1=0., h=1.1, mesh=True):
    """Low block wall with a white coping and mesh above, stepping with the ground."""
    p, n = s.p, max(1, round(abs(x1-x0)/2.6))
    for k in range(n):
        a, b = (x0+(x1-x0)*k/n, y0+(y1-y0)*k/n), (x0+(x1-x0)*(k+1)/n, y0+(y1-y0)*(k+1)/n)
        if a[0] > b[0]:
            a, b = b, a
        lo, top = min(s.g(*a), s.g(*b)), max(s.g(*a), s.g(*b))+h
        with p.along(a, b) as L:
            p.box(0, L, -.11, .11, lo-.5, top, 'stone_wall', 'ffffff', skip='tb')
            p.box(0, L, -.16, .16, top, top+.09, 'plaster_old', FASCIA, skip='b')
        p.block_line(a, b, .3, lo-.5, top+(1.3 if mesh else .1))
        if mesh:
            p.fence(a, b, top+.05, 1.25, '1f6b45', '6f8f7d', 2.6, collide=False)


def welcome(p, x, y, z):
    """Red-brown panel on a cream wall, a raised band at its foot."""
    p.box(x-3.6, x+3.6, y-.14, y+.14, z-.5, z+2.7, 'plaster_old', 'eadba6', skip='b'); p.box(x-3.75, x+3.75, y-.25, y+.25, z-.5, z+.4, 'stone_wall', 'ffffff', skip='b')
    p.box(x-3.66, x+3.66, y-.2, y+.2, z+2.7, z+2.8, 'plaster_old', WHITE)
    p.box(x-3.1, x+3.1, y-.2, y-.14, z+.75, z+2.4, 'paint', '7e3a2f', skip='n')
    p.sign('Welcome to', x, y-.215, z+2.1, 2.2, .24, 'painted', 'f4efe2', '7e3a2f')
    p.sign('MANIPAL INSTITUTE OF TECHNOLOGY', x, y-.215, z+1.62, 5.7, .33, 'letters', 'ffffff', '7e3a2f')
    p.sign('MANIPAL', x, y-.215, z+1.12, 2., .28, 'letters', 'ffffff', '7e3a2f')
    p.block([(x-3.75, y-.25), (x+3.75, y-.25), (x+3.75, y+.25), (x-3.75, y+.25)], z-.5, z+2.8)
    p.light(x, y-1.6, z+.5, 'wall', 'ffe6c0', 1.)


def plaque(p, x, y, z):
    """Dark green plaque in a white frame with cream slats on a block wall."""
    p.box(x-3.5, x+3.5, y-.15, y+.15, z-.5, z+2., 'paver_grey', 'b9b6ae', skip='b'); p.box(x-3.6, x+3.6, y-.22, y+.22, z+2., z+2.1, 'plaster_old', WHITE)
    for a, b, c, d in ((-3.1, 3.1, .3, .42), (-3.1, 3.1, 1.62, 1.74), (-3.1, -2.98, .42, 1.62), (2.98, 3.1, .42, 1.62)):
        p.box(x+a, x+b, y-.24, y-.15, z+c, z+d, 'plaster', WHITE, skip='n')
    if p.lod == 0:
        for k in range(15):                                         # slanted slats above and below the plaque
            for c, d in ((.42, .62), (1.42, 1.62)):
                u = x-2.85+k*.4
                p.face([(u, y-.2, z+c), (u+.14, y-.2, z+c), (u+.26, y-.2, z+d), (u+.12, y-.2, z+d)], 'plaster', 'e9dcae')
    p.box(x-2.7, x+2.7, y-.26, y-.15, z+.62, z+1.42, 'granite_dark', GREEN, skip='n')
    p.sign('MANIPAL INSTITUTE OF TECHNOLOGY', x, y-.275, z+1.02, 5., .3, 'letters', 'd8d3c2', GREEN)
    p.block([(x-3.6, y-.25), (x+3.6, y-.25), (x+3.6, y+.22), (x-3.6, y+.22)], z-.5, z+2.1)
    p.light(x, y-1.6, z+.4, 'wall', 'ffe6c0', .8)


def bronze(p, x, y, z):
    """Split grey stone with bronze letters."""
    p.box(x-3.2, x+3.2, y-.22, y+.22, z-.5, z+2.5, 'paver_grey', 'c4c3bd', skip='b', top=('concrete', 'a9a8a2'))
    p.sign('MIT', x-.9, y-.235, z+1.72, 2.6, .72, 'letters', BRONZE, 'a3a29b'); p.sign('MANIPAL', x-.3, y-.235, z+.98, 3.8, .42, 'letters', BRONZE, 'a3a29b')
    p.block([(x-3.2, y-.22), (x+3.2, y-.22), (x+3.2, y+.22), (x-3.2, y+.22)], z-.5, z+2.5)
    p.light(x, y-1.6, z+.4, 'wall', 'ffe6c0', .8)


def board(p, x, y, z, text):
    """Plain blue name board on two posts."""
    for u in (-.95, .95):
        p.box(x+u-.04, x+u+.04, y-.04, y+.04, z-.3, z+2.5, 'metal', '8a8f92', skip='b')
    p.box(x-1.15, x+1.15, y-.09, y-.04, z+1.55, z+2.5, 'paint', '1f4c7c'); p.sign(text, x, y-.1, z+2.18, 2., .3, 'painted', 'ffffff', '1f4c7c')
    p.sign('MIT MANIPAL', x, y-.1, z+1.8, 1.5, .16, 'painted', 'ffffff', '1f4c7c')
    p.block([(x-1.15, y-.1), (x+1.15, y-.1), (x+1.15, y+.05), (x-1.15, y+.05)], z-.3, z+2.5)


def gate(n, w, fence=(7., 7.), arms=(1, 1)):
    """Pillars, two open barriers for a lane of width w, wall ends of the given length."""
    def wrap(extra):
        (e, north), *_ = GATES[n]
        @piece(f'gate-{n}', (e, north, round(place.ground(e, north), 2)), (110, 320, 1000))
        def build(p, lod):
            real(p)
            s = Site(p, n)
            with s.frame():
                pillar(s, -s.left); pillar(s, s.right)
                for side, x, L in ((-1, -s.left, fence[0]), (1, s.right, fence[1])):
                    if L:
                        wing(s, x+side*.3, x+side*(.3+L), 0, 0)
                    if arms[side > 0]:
                        boom(s, side*(w/2+.42), w/2+.1, -side, .9)
                extra(p, s)
        return extra
    return wrap


@gate(1, 7., (9., 1.4))
def gate1(p, s):
    booth(s, 1, -7.6, 2.4, turn=180.)
    welcome(p, 11.6, -.5, s.g(11.6, -.5))
    for x in (8.4, 14.8):
        pot(p, x, -1.2, s.g(x, -1.2), int(x))


@gate(2, 7., (0, 3.))
def gate2(p, s):
    booth(s, 2, -9.7, .4, 4.6, 3., 'blue', 90.)
    if p.lod < 2:                                                   # slatted bench on the brick strip
        for y in (-5.2, -8.):
            g = s.g(-9.2, y)
            for q in (-.55, .55):
                p.box(-9.42, -8.98, y+q-.05, y+q+.05, g, g+.42, 'concrete', 'b0aca0', skip='b')
            p.box(-9.45, -8.95, y-.8, y+.8, g+.42, g+.48, 'wood', '7a5236'); p.block([(-9.45, y-.8), (-8.95, y-.8), (-8.95, y+.8), (-9.45, y+.8)], g, g+.48)
            for k, q in enumerate((-.4, .4)):
                p.spot(f'gate-2-bench{"ab"[y < -6]}{k+1}', 'seat', -9.2, y+q, g+.48, 0)


@gate(3, 6., (3., 7.))
def gate3(p, s):
    booth(s, 3, 5.6, 2.6)
    board(p, 5.6, -.9, s.g(5.6, -.9), 'GATE 3')


@gate(4, 6., (3.5, 0))
def gate4(p, s):
    booth(s, 4, 6.8, 1.2, 4., 3.)
    bronze(p, 12.6, -.6, s.g(12.6, -.6))


@gate(5, 7., (0, 1.2))
def gate5(p, s):
    booth(s, 5, -5.9, 1.5, 2.6, 2.6, turn=180.)
    plaque(p, 9.6, -.4, s.g(9.6, -.4))


@gate(8, 5.4, (6., 5.))
def gate8(p, s):
    booth(s, 8, 5.2, 2.4)
    board(p, 5.6, -1., s.g(5.6, -1.), 'GATE 8')
