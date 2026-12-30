"""Writes one wearable or body part as a GLB with quantised attributes (KHR_mesh_quantization) and three detail levels sharing one vertex buffer."""
import json, struct, subprocess, os, numpy as np
TMP = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people'); OUT = 'E:/Hobby Projects/PeopleOfMIT/public/models/people/'
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP + '/lod', exist_ok=True)
def levels(jobs):
    """jobs: {name: dict(pos, nor, uv, tri, targets, lock?)} -> {name: (kept vertex ids in new order, [index arrays])}"""
    files = []
    for name, j in jobs.items():
        n = len(j['pos']); f = f'{TMP}/lod/{name}'; open(f + '.bin', 'wb').write(np.concatenate([j['pos'].ravel(), j['nor'].ravel(), j['uv'].ravel()]).astype('<f4').tobytes() + j['tri'].astype('<u4').tobytes())
        q = dict(bin=f + '.bin', n=n, tris=len(j['tri']), targets=j['targets'], out=f + '.out.json', nw=j.get('nw', .35), strict=j.get('strict', False))
        if 'lock' in j: open(f + '.lock', 'wb').write(j['lock'].astype('u1').tobytes()); q['lock'] = f + '.lock'
        if 'edge' in j: open(f + '.edge', 'wb').write(j['edge'].astype('u1').tobytes()); q['edge'] = f + '.edge'
        json.dump(q, open(f + '.json', 'w')); files.append(f + '.json')
    subprocess.run(['node', 'lod.mjs', *files], cwd=TMP + '/node', check=True); out = {}
    for name in jobs:
        r = json.load(open(f'{TMP}/lod/{name}.out.json')); m = np.array(r['map']); ids = np.full(r['keep'], -1); ids[m[m >= 0]] = np.nonzero(m >= 0)[0]; out[name] = (ids, [np.array(l, int) for l in r['levels']])
    return out

class Glb:
    def __init__(s): s.bin = bytearray(); s.views = []; s.acc = []; s.meshes = []; s.nodes = []; s.extras = {}
    def add(s, data, stride=None, target=None):
        while len(s.bin) % 4: s.bin.append(0)
        s.views.append({'buffer': 0, 'byteOffset': len(s.bin), 'byteLength': len(data), **({'byteStride': stride} if stride else {}), **({'target': target} if target else {})}); s.bin += data; return len(s.views) - 1
    def accessor(s, view, offset, comp, count, typ, norm=False, **kw): s.acc.append({'bufferView': view, 'byteOffset': offset, 'componentType': comp, 'count': count, 'type': typ, **({'normalized': True} if norm else {}), **kw}); return len(s.acc) - 1
    def save(s, path):
        j = {'asset': {'version': '2.0', 'generator': 'tools/people'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'], 'buffers': [{'byteLength': len(s.bin)}], 'bufferViews': s.views, 'accessors': s.acc, 'meshes': s.meshes, 'nodes': s.nodes, 'scenes': [{'nodes': list(range(len(s.nodes)))}], 'scene': 0, 'extras': s.extras}
        t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4); b = bytes(s.bin) + b'\0' * (-len(s.bin) % 4)
        open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(t) + len(b)) + struct.pack('<II', len(t), 0x4E4F534A) + t + struct.pack('<II', len(b), 0x004E4942) + b); return 28 + len(t) + len(b)

def quant_weights(W, keep=4):
    """Dense (n, bones) -> indices and bytes that add up to 255."""
    o = np.argsort(-W, 1)[:, :keep]; w = np.take_along_axis(W, o, 1); w = w / np.maximum(w.sum(1, keepdims=True), 1e-9) * 255; b = np.floor(w); rest = (255 - b.sum(1)).astype(int); r = np.argsort(-(w - b), 1)
    for k in range(keep): b[np.arange(len(b)), r[:, k]] += rest > k
    o[b == 0] = 0; return o.astype('u1'), b.astype('u1')

def part(g, name, p, idx, extras=None):
    """p: pos, nor, uv, W (dense weights), kind (n), builds [(n,3)...], layers {name: (dpos, dnor)}; idx from levels()."""
    ids, lv = idx; pos = p['pos'][ids]; n = len(ids); lo = pos.min(0); size = float((pos.max(0) - lo).max()); q = np.round((pos - lo) / size * 65535).astype('<u2'); kind = (p['kind'][ids] if 'kind' in p else np.zeros(n)).astype('<u2'); nor = np.round(p['nor'][ids] * 127).astype('i1'); uv = np.round(np.clip(p['uv'][ids], 0, 1) * 65535).astype('<u2'); jo, we = quant_weights(p['W'][ids])
    B = [b[ids] for b in p.get('builds', [])]; bs = max([np.abs(b).max() for b in B] + [1e-6]); cols = [q, kind[:, None], np.pad(nor, ((0, 0), (0, 1))), uv, jo, we] + [np.pad(np.round(b / bs * 127).astype('i1'), ((0, 0), (0, 1))) for b in B]
    stride = sum(c.shape[1] * c.dtype.itemsize for c in cols); row = np.zeros((n, stride), 'u1'); at = 0; off = []
    for c in cols: w = c.shape[1] * c.dtype.itemsize; row[:, at:at + w] = np.ascontiguousarray(c).view('u1').reshape(n, w); off.append(at); at += w
    v = g.add(row.tobytes(), stride, 34962); A = {'POSITION': g.accessor(v, off[0], 5123, n, 'VEC3', True, min=(q.min(0) / 65535).tolist(), max=(q.max(0) / 65535).tolist()), '_KIND': g.accessor(v, off[1], 5123, n, 'SCALAR'), 'NORMAL': g.accessor(v, off[2], 5120, n, 'VEC3', True), 'TEXCOORD_0': g.accessor(v, off[3], 5123, n, 'VEC2', True), 'JOINTS_0': g.accessor(v, off[4], 5121, n, 'VEC4'), 'WEIGHTS_0': g.accessor(v, off[5], 5121, n, 'VEC4', True)}
    for i in range(len(B)): A[f'_BUILD_{i}'] = g.accessor(v, off[6 + i], 5120, n, 'VEC3', True)
    ex = dict(extras or {}); ex['build'] = bs
    if p.get('layers'):
        L = p['layers']; dp = np.stack([a[ids] for a, _ in L.values()]); dn = np.stack([b[ids] for _, b in L.values()]); ps = float(np.abs(dp).max()); ns = float(np.abs(dn).max()); d = np.zeros((len(L), n, 2, 4), 'i1'); d[:, :, 0, :3] = np.round(dp / ps * 127); d[:, :, 1, :3] = np.round(dn / ns * 127)
        ex['layers'] = {'names': list(L), 'pos': ps, 'nor': ns, 'accessor': g.accessor(g.add(d.tobytes()), 0, 5120, len(L) * n * 2, 'VEC4', True)}
    prims = []
    for l in lv: wide = n > 65535; prims.append({'attributes': A, 'indices': g.accessor(g.add(l.astype('<u4' if wide else '<u2').tobytes(), None, 34963), 0, 5125 if wide else 5123, len(l), 'SCALAR')})
    for k, pr in enumerate(prims): g.meshes.append({'name': f'{name}.{k}', 'primitives': [pr], **({'extras': ex} if k == 0 else {})})
    g.nodes.append({'name': name, 'mesh': len(g.meshes) - len(prims), 'translation': lo.tolist(), 'scale': [size] * 3}); return g
