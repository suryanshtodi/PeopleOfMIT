"""Hard limits for what ships: seams, clicks at both ends, clipping, silence, sizes, names. python tools/audio/check.py"""
import json, os, re, sys
import numpy as np
from dsp import SR, N, lufs
from build import OUT, INDEX, hit
from look import decode, get
index = json.load(open(INDEX)); bad = []; worst = 0
for kind in ('loops', 'music'):
    for name, e in index[kind].items():
        x, _ = get(name, index); peak = np.abs(x).max()
        if peak > .9: bad.append(f'{name}: peak {peak:.2f} at its game level')
        if e['pad']:
            y = decode(OUT + e['f']) * e['g']; p, n = N(e['pad']), N(.012); w = np.arange(1, n + 1) / n; x[:, -n:] += (y[:, p - n:p] - x[:, -n:]) * w      # as mixer.js does
        if e['pad']:                                       # bend of the wave at the seam against the sharpest bends anywhere else
            s = np.concatenate([x, x[:, :2000]], 1); d = np.abs(np.diff(s, 2, axis=1)).max(0); at = x.shape[1]; ratio = d[at - 8:at + 8].max() / np.percentile(d, 99.9); worst = max(worst, ratio)
            a, b = lufs(x[:, -N(.5):]), lufs(x[:, :N(.5)])
            if ratio > 1: bad.append(f'{name}: click at the seam {ratio:.2f}')
            if kind == 'loops' and abs(a - b) > 6 and name not in ('frogs', 'palms', 'drone'): bad.append(f'{name}: level jumps {a - b:.1f} dB over the seam')
for bank in index['banks'].values():
    for name, s in bank['sounds'].items():
        for k in range(len(s['s'])):
            x, _ = get(f'{name}:{k}', index); top = np.abs(x).max()
            if top < 1e-3: bad.append(f'{name}:{k} is silent')
            if max(np.abs(x[0, :3]).max(), np.abs(x[0, -20:]).max()) > .12 * top: bad.append(f'{name}:{k} does not start or end in silence')
used = set()
for folder, _, files in os.walk(os.path.join(os.path.dirname(__file__), '../../game')):
    for f in files:
        if f.endswith('.js'): text = open(os.path.join(folder, f), encoding='utf8').read(); used |= set(re.findall(r"(?:\bsound|mixer\.play)\('([a-z][\w-]*\w)'", text)) | set(re.findall(r"emit\('sound', \{name: '([\w-]+)'", text))
names = {n for b in index['banks'].values() for n in b['sounds']} | {'win', 'lose'}
missing = used - names
total = sum(v['b'] for k in index for v in index[k].values()) + os.path.getsize(INDEX); stray = set(f for f in os.listdir(OUT) if f.endswith('.mp3')) - {v['f'] for k in index for v in index[k].values()}
first = index['banks']['first']['b'] + os.path.getsize(INDEX)
if first > 400e3: bad.append('first part over 400 kB')
if total > 4.1e6: bad.append('over 4 MB')
print(f'{len(names)} names, {total / 1e6:.2f} MB, first part {first / 1000:.0f} kB, worst seam {worst:.2f} (1 = as sharp as the sharpest 0.1 % of the sound itself)')
print('asked for but unknown:', sorted(missing), 'stray files:', sorted(stray)); print('\n'.join(bad) or 'no faults'); sys.exit(bool(bad or missing))
