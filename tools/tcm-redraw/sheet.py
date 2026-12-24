#!/usr/bin/env python3
"""Contact sheet: sheet.py OUT.png W img1 img2 ... (2 columns, each scaled to W px wide)"""
import sys
from PIL import Image
out, W, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f).convert('RGB') for f in files]
ims = [im.resize((W, int(im.height * W / im.width))) for im in ims]
cols = 2
rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
H = sum(max(i.height for i in r) for r in rows)
sheet = Image.new('RGB', (W * cols + 10, H + 10 * len(rows)), 'white')
y = 0
for r in rows:
    x = 0
    for im in r:
        sheet.paste(im, (x, y)); x += W + 10
    y += max(i.height for i in r) + 10
sheet.save(out)
