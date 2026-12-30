"""Pictures and numbers of finished sounds, because nobody listens here: python tools/audio/look.py out.png name[:variant] ...
   Each strip: waveform, spectrogram 60 Hz to 16 kHz (log), loudness curve. Reads what the browser reads: the MP3 files."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import signal
import dsp
from dsp import SR, N, lufs
from build import OUT, INDEX, hit
def decode(f):
    ch = int(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=channels', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 1)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'f32le', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<f4').reshape(-1, ch).T.astype(float)
cache = {}
def get(name, index):
    name, _, k = name.partition(':'); k = int(k or 0)
    for b in index['banks'].values():
        if name in b['sounds']:
            if b['f'] not in cache: cache[b['f']] = decode(OUT + b['f'])
            x = cache[b['f']]; off = np.argmax(np.abs(x[0, :N(.25)]) > .3) / SR - b['mark']; s = b['sounds'][name]; at, sec = s['s'][k % len(s['s'])]
            return x[:, N(at + off):N(at + off + sec)] * s['g'][k % len(s['g'])], None
    e = index['loops'].get(name) or index['music'][name]; x = decode(OUT + e['f']) * e['g']; p = N(e['pad'])
    return x[:, p:p + N(e['len'])], e
def picture(x, w=560, h=150):
    m = x.mean(0) if len(x) > 1 else x[0]; nper = 2048 if len(m) > 40000 else 512; hop = max(1, len(m) // w)
    m2 = np.pad(m, nper // 2); f, t, S = signal.spectrogram(m2, SR, nperseg=nper, noverlap=max(0, nper - hop) if hop < nper else 0, nfft=4096, mode='psd')
    S = 10 * np.log10(S + 1e-14); F = np.geomspace(16000, 60, h); fi = np.interp(F, f, np.arange(len(f))); ti = np.linspace(0, S.shape[1] - 1, w).astype(int)
    lo = np.floor(fi).astype(int); fr = (fi - lo)[:, None]; Z = S[lo][:, ti] * (1 - fr) + S[np.minimum(lo + 1, len(f) - 1)][:, ti] * fr
    top = Z.max(); v = np.clip((Z - top + 70) / 70, 0, 1); rgb = np.stack([np.clip(v * 2.2 - .5, 0, 1), np.clip(v * 1.8 - .8, 0, 1) + .15 * v, np.clip(np.sin(v * 3) * .8, 0, 1)], -1)
    return Image.fromarray((rgb * 255).astype('uint8'))
def strip(name, x, e, w=560):
    im = Image.new('RGB', (w + 40, 262), (16, 16, 20)); d = ImageDraw.Draw(im); im.paste(picture(x, w), (36, 74))
    m = x.mean(0); k = max(1, len(m) // w); q = m[:k * w].reshape(-1, k) if len(m) >= w else m[:, None]; top = np.abs(m).max() + 1e-9
    for i, row in enumerate(q[:w]): d.line([(36 + i, 46 - row.max() / top * 22), (36 + i, 46 - row.min() / top * 22)], fill=(120, 200, 160))
    c = lufs(x, False); lo = -60; pts = [(36 + i / max(1, len(c) - 1) * w, 228 + (1 - (max(lo, v) - lo) / 50) * 30) for i, v in enumerate(c)]
    if len(pts) > 1: d.line(pts, fill=(240, 180, 90))
    for f in (100, 300, 1000, 3000, 10000): y = 74 + np.log(16000 / f) / np.log(16000 / 60) * 150; d.text((2, y - 5), f'{f / 1000:g}k' if f >= 1000 else str(f), fill=(150, 150, 150))
    P = np.abs(np.fft.rfft(m)) ** 2; f = np.fft.rfftfreq(len(m), 1 / SR); cen = (P * f).sum() / P.sum(); seam = ''
    if e and e['pad']:
        s = np.concatenate([m[-N(.05):], m[:N(.05)]]); j = np.abs(np.diff(s)); mid = len(s) // 2; seam = f'  seam {j[mid - 3:mid + 3].max() / (np.percentile(j, 95) + 1e-12):.2f}'
    d.text((36, 4), f'{name}  {x.shape[1] / SR:.2f}s  {"st" if len(x) > 1 else "mono"}  LUFS {lufs(x):.1f}  hit {hit(x):.1f}  peak {20 * np.log10(np.abs(x).max() + 1e-9):.1f} dB  centroid {cen:.0f} Hz{seam}', fill=(230, 230, 230)); return im
if __name__ == '__main__':
    index = json.load(open(INDEX)); out, *names = sys.argv[1:]; ims = [strip(n, *get(n, index)) for n in names]; cols = 1 if len(ims) < 3 else 2 if len(ims) < 7 else 3
    W, H = ims[0].size; sheet = Image.new('RGB', (W * cols, H * -(-len(ims) // cols)))
    for i, im in enumerate(ims): sheet.paste(im, (i % cols * W, i // cols * H))
    sheet.save(out)
