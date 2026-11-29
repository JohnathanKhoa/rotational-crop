#!/usr/bin/env python3
"""SmolVLM2 sampler for rotcrop — the next altitude of the instrument.

Reads a rotcrop output directory (manifest.json), feeds each crop to
SmolVLM2 with one fixed prompt at temperature 0, and writes samples.json
beside the manifest: one record per crop plus a stability summary that
compares each angle's response to the 0-degree baseline (same / different,
listed, not scored — no semantic-similarity claim in the MVP).

Variance across angles is the confound; stability is the signal.

Model: HuggingFaceTB/SmolVLM2-2.2B-Instruct, Apache 2.0.
Runtime: Ollama (HTTP API). The Ollama model used here is the local
`smolvlm2-rotcrop`: the richardyoung Q4_K_M quant (the language weights)
plus the ggml-org mmproj Q8_0 vision projector — the quant repo ships
no projector, and without it Ollama serves the model text-only.
See Modelfile in this directory for the exact composition.

Usage:
    python3 sample.py [--dir samples/out] [--model smolvlm2-rotcrop]
                      [--prompt "..."] [--temperature 0] [--seed 0]
                      [--ollama-url http://localhost:11434]

Notes on determinism: temperature 0 plus a fixed seed reduces variance,
but byte-identical output across runs is not guaranteed by llama.cpp
sampling. The seed is recorded per record; re-runs should be compared
as text, not assumed identical.
"""

import argparse
import base64
import json
import re
import string
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = "HuggingFaceTB/SmolVLM2-2.2B-Instruct"
QUANT = "Q4_K_M"
PROJECTOR = "ggml-org mmproj Q8_0"
RUNTIME_MODEL = "smolvlm2-rotcrop"
DEFAULT_PROMPT = (
    "Describe this image in one sentence, naming the main subject "
    "and its orientation."
)


def normalize(text):
    """Lower-case and strip punctuation/extra whitespace for comparison."""
    lowered = text.lower()
    stripped = lowered.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", stripped).strip()


def call_ollama(ollama_url, model, prompt, image_b64, temperature, seed):
    payload = {
        "model": model,
        "prompt": prompt,
        "images": [image_b64],
        "stream": False,
        "options": {"temperature": temperature, "seed": seed},
    }
    req = urllib.request.Request(
        ollama_url.rstrip("/") + "/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=900) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(
            "Ollama HTTP %s: %s" % (e.code, e.read().decode()[:500])
        ) from e


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="samples/out",
                    help="rotcrop output dir holding manifest.json")
    ap.add_argument("--model", default=RUNTIME_MODEL,
                    help="Ollama model name")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT,
                    help="fixed prompt sent for every crop")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ollama-url", default="http://localhost:11434")
    ap.add_argument("--out", default=None,
                    help="output path (default: <dir>/samples.json)")
    args = ap.parse_args()

    out_dir = Path(args.dir)
    manifest_path = out_dir / "manifest.json"
    if not manifest_path.exists():
        sys.exit("no manifest.json in %s" % out_dir)
    manifest = json.loads(manifest_path.read_text())
    if not isinstance(manifest, list) or not manifest:
        sys.exit("manifest.json is not a non-empty list")

    records = []
    for entry in manifest:
        image_path = out_dir / entry["outputFile"]
        image_b64 = base64.b64encode(image_path.read_bytes()).decode()
        t0 = time.time()
        result = call_ollama(
            args.ollama_url, args.model, args.prompt, image_b64,
            args.temperature, args.seed,
        )
        elapsed = round(time.time() - t0, 1)
        response = (result.get("response") or "").strip()
        records.append({
            "angle": entry["angle"],
            "outputFile": entry["outputFile"],
            "model": MODEL,
            "quant": QUANT,
            "projector": PROJECTOR,
            "runtimeModel": args.model,
            "prompt": args.prompt,
            "response": response,
            "temperature": args.temperature,
            "seed": args.seed,
            "elapsedSeconds": elapsed,
        })
        print("angle %3d  %5.1fs  %s" % (entry["angle"], elapsed, response),
              flush=True)

    # Stability summary: each angle vs the 0-degree baseline, after
    # lower-casing and stripping punctuation. Listed, not scored.
    baseline = normalize(records[0]["response"])
    stability = []
    for rec in records:
        stability.append({
            "angle": rec["angle"],
            "outputFile": rec["outputFile"],
            "sameAsBaseline": normalize(rec["response"]) == baseline,
        })

    doc = {
        "model": MODEL,
        "quant": QUANT,
        "projector": PROJECTOR,
        "runtimeModel": args.model,
        "prompt": args.prompt,
        "temperature": args.temperature,
        "seed": args.seed,
        "baselineAngle": records[0]["angle"],
        "samples": records,
        "stability": stability,
    }
    out_path = Path(args.out) if args.out else out_dir / "samples.json"
    out_path.write_text(json.dumps(doc, indent=2) + "\n")
    print("wrote %s (%d samples)" % (out_path, len(records)))
    n_same = sum(1 for s in stability if s["sameAsBaseline"])
    print("stability: %d/%d same as baseline (angle %d)"
          % (n_same, len(stability), records[0]["angle"]))


if __name__ == "__main__":
    main()
