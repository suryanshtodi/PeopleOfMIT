"""Loudness and spectrogram of the scenes recorded by scene.mjs: python tools/audio/scene.py out.png name ..."""
import sys
import numpy as np
from PIL import Image
from dsp import SR, lufs
from look import strip
from build import hit
out, *names = sys.argv[1:]; ims = []
for n in names:
    x = np.fromfile(f'E:/mitgame/tmp/audio/scenes/{n}.f32', '<f4').reshape(-1, 2).T.astype(float); x = x[:, :x.shape[1] - 2000]
    c = lufs(x, False); jump = np.abs(np.diff(x[0])).max()
    print(f'{n:17s} LUFS {lufs(x):6.1f}  quietest {np.percentile(c, 5):6.1f}  loudest {c.max():6.1f}  hit {hit(x):6.1f}  peak {20 * np.log10(np.abs(x).max() + 1e-9):6.1f} dB  step {jump:.3f}')
    ims.append(strip(n, x, None))
cols = 1 if len(ims) < 3 else 2 if len(ims) < 7 else 3; W, H = ims[0].size; sheet = Image.new('RGB', (W * cols, H * -(-len(ims) // cols)))
for i, im in enumerate(ims): sheet.paste(im, (i % cols * W, i // cols * H))
sheet.save(out)
