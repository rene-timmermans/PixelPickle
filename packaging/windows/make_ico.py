"""Combine the shipped PNG icons into one Windows .ico (16 to 256 pixels).
Usage: python make_ico.py <pixelpickle/data/icons> <output.ico>"""
import os
import sys

from PIL import Image

src, out = sys.argv[1], sys.argv[2]
sizes = [16, 24, 32, 48, 64, 128, 256]
big = Image.open(os.path.join(src, "pixelpickle-256.png")).convert("RGBA")
big.save(out, format="ICO", sizes=[(s, s) for s in sizes],
         append_images=[Image.open(p).convert("RGBA") for s in (16, 32, 48, 64, 128)
                        if os.path.exists(p := os.path.join(src, f"pixelpickle-{s}.png"))])
print(out)
