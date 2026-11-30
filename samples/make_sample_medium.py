#!/usr/bin/env python3
"""Regenerate samples/sample-medium.png — the medium test image.

Same canvas (800x600, white) and the same four markers in the same
positions as make_sample.py and make_sample_hard.py, so the metric
stays comparable across samples: red top-left, green top-right, blue
bottom-right, black center dot. The difference from the hard sample
is what is left OUT: the same three occluders, drawn after the
markers so they occlude, and NO distractors.

- yellow rectangle over the red square's lower-right part
- purple ellipse over the green triangle's lower vertex
- orange ellipse over the blue circle's left part

The black center square is untouched: it is the rotation center, it is
present in every crop, and subject identity is measured against it.

This is the middle rung between the easy sample (no confounds,
subject 8/8) and the hard sample (occluders + distractors, subject
3/8): it asks whether the occluders alone break subject identity,
or whether the distractors did the breaking.

Run from the repository root:

    python3 samples/make_sample_medium.py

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
# Same three as make_sample_hard.py. No distractors.
d.rectangle([120, 100, 320, 260], fill="yellow")              # over red square
d.ellipse([560, 120, 720, 280], fill="purple")                # over green triangle
d.ellipse([520, 380, 680, 540], fill="orange")                # over blue circle

img.save("samples/sample-medium.png")
print("medium sample saved:", img.size)
