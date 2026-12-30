"""Ships the clips: python pack.py -> clips.bin (moving, sitting, talking) and emotes.bin.
File: u32 header bytes, JSON header, int16 data. Clip: moving bones frames*4, still bones 4, pelvis frames*3 (leg lengths * 8192). Walks start with the left heel touching the ground."""
import json, struct, sys, numpy as np
from clips import *
import glb
G = lambda s, **k: dict(src=s, **k)
BASE = {
    'idle': G('idle-a'), 'idle2': G('idle-subtle'), 'fold': G('idle-foldarms'), 'listen': G('idle-listening'), 'talk': G('idle-talking'), 'phone': G('idle-talkingphone'),
    'walk': G('walk', gait=1), 'walkf': G('walk-female', gait=1), 'stroll': G('walk-relaxed', gait=1), 'text': G('texting-walk', gait=1), 'carry': G('walk-carry', gait=1), 'run': G('run-female', gait=1), 'jog': G('jog', gait=1), 'sprint': G('sprint', gait=1),
    'jump': G('jump-start'), 'air': G('jump-air'), 'land': G('jump-land'), 'sit': G('sitting-idle'), 'sittalk': G('sitting-talking'), 'sitwrite': G('sitting-writing'), 'sitground': G('sit-ground-idle'), 'drive': G('driving'), 'stumble': G('hit-knockback'), 'wave': G('greeting'), 'cheer': G('cheer-two-arms')}
EMOTES = {'clap': 'clapping', 'yes': 'yes', 'no': 'reject', 'salute': 'salute', 'victory': 'victory', 'fistpump': 'victory-fist-pump', 'angry': 'angry', 'confused': 'confused', 'dab': 'dab', 'cheer1': 'cheer-one-arms', 'throw': 'throw-ball', 'stretch': 'chest-open', 'tired': 'tired-hunched', 'eat': 'consume', 'headnod': 'head-nod',
    'pump': 'dance-arm-pump', 'roll': 'dance-body-roll', 'charleston': 'dance-charleston', 'hip': 'dance-reach-hip', 'dance': 'dance-simple', 'moonwalk': 'moonwalk', 'guitar': 'guitar-playing', 'drums': 'drumming', 'sing': 'singing', 'jacks': 'jumping-jacks', 'pushup': 'pushup', 'meditate': 'meditate', 'pray': 'pray', 'shiver': 'shiver', 'sleep': 'sleeping'}
I = BONES.index
def tracks(c, sex='male', bones=('foot_l', 'foot_r', 'ball_l', 'ball_r')):
    sk = skeleton(sex); return np.array([pose(c, sex, i, sk)[2][[I(b) for b in bones]] for i in range(len(c['q']))])
def write(path, table, fps=20):
    clips, data, at = [], [], 0
    for name, d in table.items():
        d = G(d) if isinstance(d, str) else d; c = convert(d['src'], fps=30 if d.get('gait') else fps); q, p = c['q'], c['p']; meta = {'name': name}
        if d.get('gait'):
            f = tracks(c); z = f[:-1, 0, 2] - f[:-1, 1, 2]; n = len(z); ac = np.array([np.abs(z - np.roll(z, k)).mean() for k in range(n)]) / np.abs(z).max(); half = ac[n // 2] < .12 and n > 24
            if half: q, p = q[:n // 2 + 1], p[:n // 2 + 1]; n //= 2
            k = int(np.argmax(z[:n])); q = np.concatenate([q[k:n], q[:k + 1]]); p = np.concatenate([p[k:n], p[:k + 1]]); c = dict(q=q, p=p, fps=c['fps']); v = gait(c); meta |= {'speed': round(v, 3), 'stride': round(v * n / c['fps'], 3)}
            for i in range(1, len(q)): q[i] *= np.where((q[i] * q[i - 1]).sum(1) < 0, -1, 1)[:, None]
        if name in ('sit', 'sittalk', 'sitwrite', 'drive'): b = tracks(c, bones=('pelvis', 'thigh_l', 'calf_l')); meta['hip'] = round(float(b[:, 1, 1].mean()), 4)
        still = np.abs(q - q[:1]).max((0, 2)) < .004; move = [i for i in range(len(BONES)) if not still[i]]; rest = [i for i in range(len(BONES)) if still[i]]
        blob = np.concatenate([np.round(q[:, move] * 32767).ravel(), np.round(q[0, rest] * 32767).ravel(), np.round(np.clip(p, -3.99, 3.99) * 8192).ravel()]).astype('<i2')
        meta |= {'frames': len(q), 'fps': round(c['fps'], 3), 'move': move, 'at': at}; at += len(blob); data.append(blob); clips.append(meta); print(name, {k: v for k, v in meta.items() if k not in ('name', 'move', 'at')}, len(move), 'bones', len(blob) * 2 // 1024, 'KB')
    h = json.dumps({'bones': len(BONES), 'clips': clips}, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4); open(path, 'wb').write(struct.pack('<I', len(h)) + h + np.concatenate(data).tobytes()); print(path, (len(h) + at * 2) // 1024, 'KB')
if __name__ == '__main__':
    what = sys.argv[1:] or ['clips', 'emotes']
    if 'clips' in what: write(glb.OUT + 'clips.bin', BASE)
    if 'emotes' in what: write(glb.OUT + 'emotes.bin', EMOTES)
