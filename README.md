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

## What it is not

No model, no GUI, no video frames (static images only), no server, no cloud.
The burst is the instrument; what you train or evaluate on it is yours.
