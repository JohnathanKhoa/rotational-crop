#!/usr/bin/env python3
"""Regenerate samples/sample.png — the corner-marked test image.

The markers are asymmetric on purpose, so rotation direction is visible in
the burst: red top-left, green top-right, blue bottom-right, black center dot.
Run from the repository root:

    python3 samples/make_sample.py

Requires Pillow (pip install pillow). The generated image is equivalent to
the sample.png shipped with the verified run; the PNG bytes may differ
slightly by encoder, the pixels do not.
"""

from PIL import Image, ImageDraw

img = Image.new("RGB", (800, 600), "white")
d = ImageDraw.Draw(img)
d.rectangle([40, 40, 200, 200], fill="red")                   # top-left marker
d.ellipse([600, 400, 760, 560], fill="blue")                  # bottom-right marker
d.polygon([(600, 40), (760, 40), (680, 180)], fill="green")   # top-right marker
d.rectangle([380, 280, 420, 320], fill="black")               # center dot
img.save("samples/sample.png")
print("sample saved:", img.size)
