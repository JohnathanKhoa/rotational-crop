# rotcrop

A small instrument for **rotational burst crops** — the rotation augmentation
used when training and evaluating vision models. Give it a static image; it
emits a deterministic burst of rotated crops, a manifest, and a static gallery
page for visual inspection.

Built as a portfolio piece for a computer-vision engineering application:
C# / .NET image work, no model, no server, no cloud.

## What it does

For each input image and each requested angle:

1. Take the center square of the input (side = min(width, height)).
2. Rotate it by the angle — positive angles rotate clockwise as displayed
   (ImageSharp's `Rotate` convention, verified against a corner-marked sample).
3. Crop the largest centered square that contains only observed pixels —
   side = `s / (sin a + cos a)`, where `a` is the angle reduced to [0, 90).
   No fill, no synthetic pixels; every output pixel was in the input.
4. Optionally resize to a uniform square size.

The crop is smallest at 45° (`s / √2`) and the whole square at multiples of
90°. The manifest records the crop box and size per angle, so the variation
is data, not a surprise.

## Usage

```
rotcrop --input <file|folder> [--angles 0,45,...] [--size N] [--out <dir>]
rotcrop --self-test
rotcrop --help
```

- `--input` — an image file, or a folder of images (`.png .jpg .jpeg .bmp .webp`).
- `--angles` — comma-separated degrees. Default: `0,45,90,135,180,225,270,315`.
- `--size` — resize every crop to this square size. Omit for native inscribed size.
- `--out` — output directory. Default `./rotcrop-out` (or `<folder>/rotcrop-out`).

## Outputs

- `<name>_a<angle>.png` — one crop per angle (e.g. `sample_a045.png`).
- `manifest.json` — one record per crop: source file, source SHA-256, angle,
  crop box (in output-image coordinates), output size, output file, output
  SHA-256. The manifest is deterministic: same inputs, same bytes (no
  timestamp), so it is provenance you can re-derive and diff.
- `index.html` — a static gallery page: one section per source image, a grid
  of its crops with angle and size under each. Plain HTML + CSS, no script.

## The math

The inscribed square is the one piece of math the instrument stands on, and
it checks itself: `rotcrop --self-test` asserts the size at 0/30/45/60/90/180/
270 degrees, that 45° is the minimum on [0, 90], and that negative angles
wrap to their positive equal. No test framework, no extra dependency.

## Build and run

```
dotnet build
dotnet run -- --input samples/sample.png --size 512 --out samples/out
```

Single-file executable (Windows):

```
dotnet publish -c Release -r win-x64 --self-contained -p:PublishSingleFile=true
```

## Dependencies

One: [SixLabors.ImageSharp](https://github.com/SixLabors/ImageSharp) 2.x,
pinned in the project file. The 2.x line is Apache 2.0 — no commercial-use
terms to trip over — and 2.1.13 carries the security fixes for the
vulnerability reported against 2.1.4. Pure managed code, no native
dependencies, so the same project builds on Windows, macOS, and Linux.

## Sampling the burst with SmolVLM2

`sampler/sample.py` (Python, standard library only) is the next altitude of
the instrument: it reads a rotcrop output directory's `manifest.json`, feeds
each crop to SmolVLM2 with one fixed prompt at temperature 0, and writes
`samples.json` beside the manifest — one record per crop (angle, file, model,
quant, projector, prompt and response verbatim) plus a stability listing that
compares each angle's response to the 0° baseline (same / different, listed
not scored — no semantic-similarity claim).

The model is [HuggingFaceTB/SmolVLM2-2.2B-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM2-2.2B-Instruct)
(2.2B vision-language model, Apache 2.0), run through Ollama as the local
model `smolvlm2-rotcrop`: the richardyoung Q4_K_M quant (1.0 GB) plus the
ggml-org mmproj Q8_0 vision projector — the quant ships no projector, so
without it Ollama serves the model text-only. See `sampler/Modelfile` for
the exact composition. Model weights are never in this repo.

```
ollama create smolvlm2-rotcrop -f sampler/Modelfile
python3 sampler/sample.py --dir samples/out
```

Sample run (Nov 29, 2026, on the 8 verified crops in `samples/out`):
literal-text stability against the 0° baseline was 1/8 — only the baseline
itself — but the subject was stable in all eight responses: the same black
square throughout. The square/diamond flip follows the rotation
geometrically (diamond at 45/135/225/315, square at 0/90/180/270), while
position words proved unreliable and completeness varied by angle. Temperature
0 is not byte-deterministic across runs (one word differed between the smoke
test and the run), so re-runs should be compared as text.

Metric experiment (Nov 29, 2026, `sampler/metric.py`): the same eight crops
were sampled a second time and scored on three measures — literal stability,
subject-identity stability (a square rotated 45° presents as a diamond, so
"black diamond" counts as the same object), and completeness (how many of
the four markers each response names). Literal stability was 1/8 in both
runs; subject identity was 8/8 in both. Run to run, 7/8 responses were
identical — the one change was a single word at 0° — and subject identity
matched 8/8. Completeness was 1.38/4 in both runs, identical. The reading:
literal text was the wrong metric; the subject is the signal, and temp-0
drift is small and confined to wording. Every run appends one dated line
to `sampler/runs.jsonl` — model, scores, timing, and an environment note —
so the measurement compounds instead of relying on memory.

Harder sample (Nov 29, 2026, `samples/make_sample_hard.py`): the same
four markers in the same positions, plus three occluders (yellow over the
red square, purple over the green triangle, orange over the blue circle)
and two distractors (a magenta diamond and a cyan bar). Subject identity
fell from 8/8 to 3/8 and completeness from 1.38/4 to 0.38/4 — in five of
eight angles the model retreats to a generic description naming no
subject, and at 45° it names the occluder as the subject. The easy
sample's 8/8 was the toy being too easy, not the model being robust.

SigLIP similarity instrument (Nov 29, 2026, `sampler/siglip.py`): a
second witness on the same bursts — instead of asking a VLM to describe
each crop, it embeds each crop with SigLIP
(`google/siglip-base-patch16-224`, Xenova ONNX export, vision tower
only, CPU) and scores cosine similarity to the 0° baseline. It runs a
burst in under 3 seconds. The easy burst scored mean 0.8673, the hard
burst mean 0.9571 — the hard image looks *more* like itself at every
angle than the easy one does, while its readable subject breaks (3/8
vs 8/8 in text). The embedding is a coarse global-appearance measure:
a 45° rotation of a sparse image changes the global layout more than
adding five shapes to a busy one. So cosine similarity measures
appearance stability, not subject identity, and its honest use is as
an appearance-stability control. Weights live outside the repo; see
the script header for the download path.

Medium sample (Nov 29, 2026, `samples/make_sample_medium.py`): the
hard sample minus the distractors — same markers, same three
occluders, no magenta diamond, no cyan bar. Run 1 scored subject
1/8, which looked like it landed below the hard sample's 3/8; run 2
scored 3/8, the same as hard. Run to run, literal text matched 4/8
and subject identity 6/8 — noisier than the easy sample's 7/8 — so
the 1/8 was run noise, not a real ordering: the occluders alone
break subject identity to the same level as occluders plus
distractors, and the distractors add nothing measurable. Run 2 also
ran in 19 seconds against run 1's 3m40s, warm model against cold
load. SigLIP on the medium burst: mean 0.9421, between easy
(0.8673) and hard (0.9571).

## What it is not

No model, no GUI, no video frames (static images only), no server, no cloud.
The burst is the instrument; what you train or evaluate on it is yours.
