"""Build world pieces and link them into the manifest and the shared collision data.

  python world/build.py ab3 ab4        build two pieces and relink
  python world/build.py @hostels       build one module
  python world/build.py --all          build everything (uses 3 processes)
  python world/build.py --link         relink only
  python world/build.py --list
"""
import base64, gzip, hashlib, importlib, json, os, struct, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import place
from kit import Piece

OUT = place.ROOT/'public/world/pieces'
META = HERE/'.meta'
PIECES = {}
# One owner per module. A missing or broken module never stops the others from linking.
MODULES = ['plaza', 'dining', 'academic', 'workshops', 'hostels', 'towers', 'techshop', 'sports', 'temple', 'gates',
           'annexes', 'streets', 'interiors']
_module = ''
BROKEN = set()                                      # modules that failed to import: keep what they built before


def piece(name, at, ranges=(110, 320, 1500), group=''):
    """Register fn(p, lod). `at` is a place name or (e, n, z). ranges: distance where lod 0, 1, 2 stop showing.

    Use ranges=(45,) for small things and interiors: only lod 0 is built, and it vanishes past 45 m.
    """
    def add(fn):
        if name in PIECES:
            raise ValueError('duplicate piece '+name)
        if isinstance(at, str):
            b = place.get(at)
            c = b['poly'].centroid
            origin = (round(c.x, 2), round(c.y, 2), b['base'])
        else:
            origin = tuple(at) if len(at) == 3 else (*at, round(place.ground(*at), 3))
        PIECES[name] = dict(fn=fn, origin=origin, ranges=ranges, group=group or _module, module=_module)
        return fn
    return add


def load():
    global _module
    sys.modules.setdefault('build', sys.modules[__name__])
    for m in MODULES:
        if (HERE/(m+'.py')).exists():
            _module = m
            try:
                importlib.import_module(m)
            except Exception:
                BROKEN.add(m); print('!! module', m, 'failed to import'); traceback.print_exc()


def pack(p, path):
    """Quantise, weld and gzip one level of detail. Format is documented in CONTRACT.md."""
    arrays, lo, hi = {}, np.full(3, 1e9), np.full(3, -1e9)
    for g, v in p.v.items():
        a = np.frombuffer(v, 'f4').reshape(-1, 8)
        pos = np.stack([a[:, 0]+p.origin[0], a[:, 2]+p.origin[2], -a[:, 1]-p.origin[1]], 1).astype('f8')
        nor = np.stack([a[:, 3], a[:, 5], -a[:, 4]], 1)
        arrays[g] = (pos, nor, a[:, 6:8], np.frombuffer(p.c[g], 'u1').reshape(-1, 5), np.frombuffer(p.i[g], 'u4'))
        lo, hi = np.minimum(lo, pos.min(0)), np.maximum(hi, pos.max(0))
    scale = float((hi-lo).max()) or 1.
    body, groups, tris = bytearray(), [], 0
    for g, (pos, nor, uv, col, ix) in arrays.items():
        rows = np.zeros(len(pos), dtype=[('p', '<u2', 3), ('l', '<u2'), ('n', 'i1', 4), ('t', '<i2', 2), ('c', 'u1', 4)])
        rows['p'] = np.rint((pos-lo)/scale*65535)
        rows['l'] = col[:, 0]
        rows['n'][:, :3] = np.rint(nor*127)
        rows['t'] = np.clip(np.rint(uv*256), -32768, 32767)
        rows['c'] = col[:, 1:]
        uniq, inv = np.unique(rows.view('V20'), return_inverse=True)
        tri = inv.reshape(-1)[ix].reshape(-1, 3)
        tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
        uniq = uniq.view(rows.dtype)
        wide = len(uniq) > 65535
        parts = [uniq['p'], uniq['l'], uniq['n'], uniq['t'], uniq['c'], tri.astype('<u4' if wide else '<u2')]
        parts[0] = np.concatenate([uniq['p'], uniq['l'][:, None]], 1)
        del parts[1]
        off = []
        for q in parts:
            off.append(len(body))
            body += np.ascontiguousarray(q).tobytes()
            body += bytes(-len(body) % 4)
        groups.append(dict(g=g, nv=len(uniq), ni=int(tri.size), wide=wide, off=off))
        tris += len(tri)
    head = json.dumps(dict(o=[round(float(x), 4) for x in lo], s=round(scale, 6), groups=groups), separators=(',', ':')).encode()
    head += b' '*(-len(head) % 4)
    raw = b'MIT1'+struct.pack('<I', len(head))+head+bytes(body)
    data = gzip.compress(raw, 9, mtime=0)
    path.write_bytes(data)
    return dict(f=path.name, h=hashlib.sha1(data).hexdigest()[:8], b=len(data), t=tris), lo, hi


def make(name):
    t0 = time.time()
    d = PIECES[name]
    OUT.mkdir(parents=True, exist_ok=True); META.mkdir(exist_ok=True)
    lods, lo, hi, meta = [], None, None, None
    for lod in range(len(d['ranges'])):
        p = Piece(name, d['origin'], lod)
        with p.at(*d['origin']):
            d['fn'](p, lod)
        if not p.v:
            if lod == 0:
                raise ValueError(name+' produced no geometry')
            break
        info, a, b = pack(p, OUT/f'{name}.{lod}.mesh')
        lods.append(info)
        if lod == 0:
            lo, hi = a, b
            meta = dict(walks=p.walks, blocks=p.blocks, lights=p.lights, spots=p.spots, signs=p.signs)
    (META/(name+'.json')).write_text(json.dumps(dict(n=name, group=d['group'], module=d['module'], ranges=d['ranges'][:len(lods)],
        min=[round(float(v), 2) for v in lo], max=[round(float(v), 2) for v in hi], lods=lods, **meta)), encoding='utf8')
    return f"{name:26s} tris {' / '.join(str(l['t']) for l in lods):24s} kB {' / '.join(str(l['b']//1024) for l in lods):16s} {time.time()-t0:.1f}s"


def _job(name):
    if not PIECES:
        load()
    try:
        return make(name), True
    except Exception:
        return f'!! {name}\n'+traceback.format_exc(), False


def link():
    """Merge every built piece. Safe to run while other builders link too."""
    lock = META/'.lock'
    for _ in range(300):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except FileExistsError:
            if time.time()-lock.stat().st_mtime > 60:
                lock.unlink(missing_ok=True)
            time.sleep(.1)
    try:
        pieces, lights, spots, signs, walks, blocks, seen = [], [], [], [], [], [], set()
        for f in sorted(META.glob('*.json')):
            m = json.loads(f.read_text(encoding='utf8'))
            if PIECES and m['n'] not in PIECES and m['module'] not in BROKEN and (HERE/(m['module']+'.py')).exists():
                f.unlink(); continue                    # renamed or deleted piece
            i = len(pieces)
            pieces.append({k: m[k] for k in ('n', 'group', 'ranges', 'min', 'max', 'lods')})
            lights += [dict(l, i=i) for l in m['lights']]
            signs += [dict(s, i=i) for s in m['signs']]
            for s in m['spots']:
                if s['id'] in seen:
                    raise ValueError('duplicate spot id '+s['id'])
                seen.add(s['id']); spots.append(s)
            walks += m['walks']; blocks += m['blocks']
        def write(path, text):
            tmp = path.with_suffix(path.suffix+'.tmp')
            tmp.write_text(text, encoding='utf8'); os.replace(tmp, path)
        write(place.ROOT/'public/world/world.json', json.dumps(dict(credit=place.CREDIT,
            pieces=pieces, lights=lights, signs=signs, spots=spots), separators=(',', ':')))
        # floats: [kind 0, n, (e, n, z) * n] for walks, [kind 1, n, z0, z1, (e, n) * n] for blocks
        out = []
        for w in walks:
            out += [0, len(w)]+[v for q in w for v in q]
        for b in blocks:
            out += [1, len(b['p']), b['z0'], b['z1']]+[v for q in b['p'] for v in q]
        write(place.ROOT/'shared/solids-data.mjs', '// Generated by world/build.py\nexport const solids="'
              + base64.b64encode(np.asarray(out, '<f4').tobytes()).decode()+'";\n')
        write(place.ROOT/'shared/spots-data.mjs', '// Generated by world/build.py\nexport const spots='
              + json.dumps(spots, separators=(',', ':'))+';\n')
        near = sum(p['lods'][0]['t'] for p in pieces)
        size = sum(l['b'] for p in pieces for l in p['lods'])
        print(f'linked {len(pieces)} pieces, {near} near triangles, {size/1e6:.1f} MB, {len(walks)} floors, {len(blocks)} solids, {len(spots)} spots, {len(signs)} signs')
    finally:
        lock.unlink(missing_ok=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    load()
    if '--list' in args:
        for k, d in PIECES.items(): print(k, d['module'], d['origin'])
        sys.exit()
    names = list(PIECES) if '--all' in args else []
    for a in args:
        if a.startswith('@'): names += [k for k, d in PIECES.items() if d['module'] == a[1:]]
        elif not a.startswith('-'):
            if a not in PIECES: sys.exit('unknown piece '+a)
            names.append(a)
    ok = True
    if len(names) > 3:
        with ProcessPoolExecutor(3) as pool:
            for text, good in pool.map(_job, names):
                print(text, flush=True); ok &= good
    else:
        for n in names:
            text, good = _job(n); print(text, flush=True); ok &= good
    link()
    sys.exit(0 if ok else 1)
