"""Old workshop belt south of AB3: sheds, saw-tooth halls and the machine shop interior."""
from shapely.geometry import Polygon
from build import piece
from academic import campus, solid
import place

SHEDS = {  # piece: (place name or rectangle, roof tint)
    'workshop-1': ('Workshop 1', '8d9089'), 'workshop-2': ('Workshop 2', '818065'),
    'workshop-3': ('Workshop 3', '7d8577'), 'workshop-4': ('Workshop 4', '7f7a6d'),
    'shed-444': ('Annex 408570444', '5d4a40'), 'shed-434': ('Annex 408570434', '6d463c'),
    'shed-864': (place.rect(56, 375, 9, 26, 0), '5d4a40'), 'shed-860': (place.rect(54, 424, 12, 28, 8), '625a52'),
    'shed-931': (place.rect(83, 423, 28, 29, 0), 'b9bcb6'), 'shed-537': (place.rect(86, 383, 28, 34, 0), 'b9bcb6'),
}
for _n, (_at, _roof) in SHEDS.items():
    def _make(at=_at, roof=_roof):
        poly = place.get(at)['poly'] if isinstance(at, str) else at

        def fn(p, lod):
            with campus(p):
                p.shell(poly, -1.5, 4.2, 'plaster_old', 'e6dec9', lambda i, a, b, L: p.bays(L, 0, 1, 4, 3.2, 1.6, 1.4) if L > 5 else ())
                p.roof_pitched(poly, 4.2, 18, .6, 'sheet_metal', roof)
                solid(p, poly, -1.5, 4.2)
        return fn
    c = None if isinstance(_at, str) else _at.centroid
    piece(_n, _at if c is None else (round(c.x, 2), round(c.y, 2)))(_make())
