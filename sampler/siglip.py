#!/usr/bin/env python3
"""SigLIP similarity instrument for rotcrop — the third altitude.

Scores a rotcrop burst (manifest.json) by image-embedding cosine
similarity to the 0-degree baseline crop, instead of by words. The
text sampler (sample.py) asks a VLM to describe each crop; this
instrument asks an image encoder how close each crop *is* to the
baseline. Same burst, two witnesses: words and vectors.

Model: google/siglip-base-patch16-224 — SigLIP proper, Apache 2.0.
Runtime: ONNX Runtime, CPU only. The weights are the Xenova ONNX
export of that model, vision tower only (onnx/vision_model.onnx);
the pooled output (768-dim) is the image embedding — SigLIP has no
separate projection layer, so cosine between pooled outputs is the
model's own similarity. Preprocessing follows the model's
preprocessor_config.json beside the weights: resize to 224x224
(bicubic), rescale to [0, 1], normalize with mean/std 0.5.

The weights live outside the repo at
    <workspace>/siglip-lab/siglip-models/siglip-base-patch16-224/
(vision_model.onnx, config.json, preprocessor_config.json),
downloaded with curl from
huggingface.co/Xenova/siglip-base-patch16-224. The Python runtime
is the venv at <workspace>/siglip-lab/siglip-venv/ (onnxruntime,
numpy, Pillow); the system Python has none of those. This script
does not touch Ollama and does not need it.

Sanity check, run before any number is reported: the 0-degree crop
is embedded twice, and the cosine between the two embeddings must
be 1.0 within 1e-6. If it is not, the run fails — the encoder is
not deterministic on this box, and no similarity number can be
trusted.

Usage:
    <workspace>/siglip-lab/siglip-venv/bin/python siglip.py
        [--dir samples/out]
        [--model-path <vision_model.onnx>] [--out <report.json>]
        [--threads 2]

Output: similarity-report.json beside the manifest (default), with
the model header, per-angle cosine to the baseline, the mean/min/max,
and the sanity result. A short table is printed to stdout.
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

MODEL = "google/siglip-base-patch16-224"
MODEL_REPO = "Xenova/siglip-base-patch16-224"
MODEL_FORMAT = "ONNX vision tower (onnx/vision_model.onnx), fp32"
EMBED_DIM = 768
DEFAULT_IMAGE_SIZE = 224
DEFAULT_MEAN = (0.5, 0.5, 0.5)
DEFAULT_STD = (0.5, 0.5, 0.5)
SANITY_TOLERANCE = 1e-6


def sha16(path):
    """First 16 hex chars of the file's sha256."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load_preprocess(model_dir):
    """Image size / mean / std from preprocessor_config.json, else defaults."""
    cfg_path = Path(model_dir) / "preprocessor_config.json"
    size, mean, std = DEFAULT_IMAGE_SIZE, DEFAULT_MEAN, DEFAULT_STD
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text())
        s = cfg.get("size", {})
        size = s.get("height", s.get("width", DEFAULT_IMAGE_SIZE))
        mean = tuple(cfg.get("image_mean", DEFAULT_MEAN))
        std = tuple(cfg.get("image_std", DEFAULT_STD))
    return size, mean, std


def preprocess(image_path, size, mean, std):
    """Resize, rescale, normalize to a (1, 3, size, size) float32 array."""
    img = Image.open(image_path).convert("RGB")
    img = img.resize((size, size), Image.BICUBIC)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr = (arr - np.array(mean, dtype=np.float32)) / np.array(
        std, dtype=np.float32)
    return np.expand_dims(arr.transpose(2, 0, 1), axis=0).astype(np.float32)


def embed(session, pixel_values):
    """Pooled vision output (768-dim), L2-normalized."""
    out = session.run(["pooler_output"], {"pixel_values": pixel_values})[0][0]
    vec = np.asarray(out, dtype=np.float64)
    return vec / np.linalg.norm(vec)


def cosine(a, b):
    return float(np.dot(a, b))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="samples/out",
                    help="rotcrop output dir holding manifest.json")
    ap.add_argument("--model-path", default=None,
                    help="vision_model.onnx path (default: "
                         "~/workspace/siglip-lab/siglip-models/"
                         "siglip-base-patch16-224/vision_model.onnx)")
    ap.add_argument("--out", default=None,
                    help="report path (default: <dir>/similarity-report.json)")
    ap.add_argument("--threads", type=int, default=2,
                    help="ONNX Runtime intra-op threads")
    args = ap.parse_args()

    out_dir = Path(args.dir)
    manifest_path = out_dir / "manifest.json"
    if not manifest_path.exists():
        sys.exit("no manifest.json in %s" % out_dir)
    manifest = json.loads(manifest_path.read_text())
    if not isinstance(manifest, list) or not manifest:
        sys.exit("manifest.json is not a non-empty list")

    model_path = Path(args.model_path) if args.model_path else (
        Path.home() / "workspace" / "siglip-lab" / "siglip-models"
        / "siglip-base-patch16-224" / "vision_model.onnx")
    if not model_path.exists():
        sys.exit("no model at %s" % model_path)
    size, mean, std = load_preprocess(model_path.parent)

    t0 = time.time()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = args.threads
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(model_path), opts, providers=["CPUExecutionProvider"])
    load_seconds = round(time.time() - t0, 1)
    print("model %s (%s) loaded in %.1fs, %d threads"
          % (MODEL, MODEL_FORMAT, load_seconds, args.threads), flush=True)

    # Sanity check: embed the baseline crop twice. The cosine between
    # the two embeddings must be 1.0 within tolerance, or the encoder
    # is not deterministic here and nothing below can be trusted.
    baseline_entry = manifest[0]
    baseline_vec = embed(
        session,
        preprocess(out_dir / baseline_entry["outputFile"], size, mean, std))
    baseline_vec_again = embed(
        session,
        preprocess(out_dir / baseline_entry["outputFile"], size, mean, std))
    sanity_cosine = cosine(baseline_vec, baseline_vec_again)
    sanity_passed = abs(sanity_cosine - 1.0) <= SANITY_TOLERANCE
    print("sanity: baseline re-embedded, cosine %.9f — %s"
          % (sanity_cosine, "PASS" if sanity_passed else "FAIL"), flush=True)
    if not sanity_passed:
        sys.exit("sanity check failed: baseline re-embedding cosine %.9f "
                 "differs from 1.0 by more than %g"
                 % (sanity_cosine, SANITY_TOLERANCE))

    per_angle = []
    total_start = time.time()
    for entry in manifest:
        t1 = time.time()
        vec = embed(
            session,
            preprocess(out_dir / entry["outputFile"], size, mean, std))
        elapsed = round(time.time() - t1, 1)
        cos = cosine(vec, baseline_vec)
        per_angle.append({
            "angle": entry["angle"],
            "outputFile": entry["outputFile"],
            "cosineToBaseline": round(cos, 4),
            "elapsedSeconds": elapsed,
        })
        print("angle %3d  %5.1fs  cosine %.4f"
              % (entry["angle"], elapsed, cos), flush=True)
    runtime_seconds = round(time.time() - total_start, 1)

    cosines = [p["cosineToBaseline"] for p in per_angle]
    doc = {
        "model": MODEL,
        "modelRepo": MODEL_REPO,
        "modelFormat": MODEL_FORMAT,
        "modelPath": str(model_path),
        "modelSha256Prefix": sha16(model_path),
        "embedDim": EMBED_DIM,
        "imageSize": size,
        "imageMean": list(mean),
        "imageStd": list(std),
        "runtime": "ONNX Runtime CPU",
        "threads": args.threads,
        "baselineAngle": baseline_entry["angle"],
        "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "loadSeconds": load_seconds,
        "runtimeSeconds": runtime_seconds,
        "sanity": {
            "check": "baseline crop embedded twice; cosine must be 1.0",
            "baselineReEmbedCosine": round(sanity_cosine, 9),
            "tolerance": SANITY_TOLERANCE,
            "passed": sanity_passed,
        },
        "perAngle": per_angle,
        "summary": {
            "n": len(per_angle),
            "meanCosineToBaseline": round(sum(cosines) / len(cosines), 4),
            "minCosineToBaseline": round(min(cosines), 4),
            "maxCosineToBaseline": round(max(cosines), 4),
            "meanElapsedSeconds": round(
                sum(p["elapsedSeconds"] for p in per_angle) / len(per_angle), 1),
        },
    }
    out_path = Path(args.out) if args.out else out_dir / "similarity-report.json"
    out_path.write_text(json.dumps(doc, indent=2) + "\n")
    print("wrote %s" % out_path)
    print("summary: mean cosine %.4f, min %.4f, max %.4f, mean %.1fs/crop, "
          "runtime %.1fs" % (
              doc["summary"]["meanCosineToBaseline"],
              doc["summary"]["minCosineToBaseline"],
              doc["summary"]["maxCosineToBaseline"],
              doc["summary"]["meanElapsedSeconds"],
              runtime_seconds))


if __name__ == "__main__":
    main()
