#!/usr/bin/env python3
"""Regenerate samples/sample-hard.png — the harder test image.

Same canvas (800x600, white) and the same four markers in the same
positions as make_sample.py, so the metric stays comparable across
samples: red top-left, green top-right, blue bottom-right, black
center dot. The difference is the confounds, drawn after the markers
so they occlude:

- yellow rectangle over the red square's lower-right part
- purple ellipse over the green triangle's lower vertex
- orange ellipse over the blue circle's left part
- magenta diamond bottom-left and cyan bar top-center as distractors
  (shapes that are not markers — the model may name them instead)

The black center square is untouched: it is the rotation center, it is
present in every crop, and subject identity is measured against it.

Run from the repository root:

    python3 samples/make_sample_hard.py

Requires Pillow (pip install pillow).
"""

from PIL import Image, ImageDraw

img = Image.new("RGB", (800, 600), "white")
d = ImageDraw.Draw(img)

# The four markers — same positions as make_sample.py.
d.rectangle([40, 40, 200, 200], fill="red")                   # top-left marker
d.ellipse([600, 400, 760, 560], fill="blue")                  # bottom-right marker
d.polygon([(600, 40), (760, 40), (680, 180)], fill="green")   # top-right marker
d.rectangle([380, 280, 420, 320], fill="black")               # center dot

# Occluders — drawn after the markers, so they cover part of them.
d.rectangle([120, 100, 320, 260], fill="yellow")              # over red square
d.ellipse([560, 120, 720, 280], fill="purple")                # over green triangle
d.ellipse([520, 380, 680, 540], fill="orange")                # over blue circle

# Distractors — not markers; the model may name them instead.
d.polygon([(170, 420), (220, 470), (170, 520), (120, 470)],
          fill="magenta")                                     # bottom-left diamond
d.rectangle([300, 60, 500, 100], fill="cyan")                 # top-center bar

img.save("samples/sample-hard.png")
print("hard sample saved:", img.size)
