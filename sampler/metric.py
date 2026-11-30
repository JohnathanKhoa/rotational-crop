#!/usr/bin/env python3
"""Metric scorer for the rotcrop sampler — the second altitude.

Scores a samples file (the output of sample.py) on three measures, all
listed, not argued:

1. Literal stability: response text identical to the 0-degree baseline
   after lower-casing and stripping punctuation (the MVP's own measure).
2. Subject-identity stability: does the response name the center object
   — the black square — that is present in every crop? A square rotated
   45 degrees presents as a diamond, so "black diamond" counts as the
   same object, not a different subject. This is the looser comparison
   the first run called for: wording wobbles, the subject should hold.
3. Completeness: how many of the four markers in the sample image the
   response names (black square/diamond, red square, green triangle,
   blue circle). The sample image holds all four; the 0-degree crop
   shows all four.

Also compares two runs angle by angle (literal same / subject same),
which is the temp-0 drift measurement: temperature 0 plus a fixed seed
reduces variance but does not guarantee byte-identical output.

Every scored run appends one line to runs.jsonl beside this script:
run id, sample name, timestamp, model, prompt, temperature, seed, the
three scores, mean seconds per crop, and an environment note (server
state, binary provenance). That log is the schedule measurement — one
dated line per run, compounding over time, so admission and eviction
decisions in the lab (which runs get kept, which get re-run) leave a
trace instead of relying on memory.

Usage:
    python3 metric.py samples-run1.json
    python3 metric.py samples-run1.json samples-run2.json \\
        --run-id run2 --env-note "binary reinstalled from local tar; server restarted"
"""

import argparse
import json
import re
import string
import sys
import time
from pathlib import Path

# The four markers in the sample image (samples/make_sample.py):
# red square top-left, green triangle top-right, blue circle
# bottom-right, small black square at the center — the rotation
# center, so it is present in every crop.
MARKERS = [
    ("black square", ["black square", "black diamond"]),
    ("red square", ["red square"]),
    ("green triangle", ["green triangle"]),
    ("blue circle", ["blue circle"]),
]
CENTER_ALIASES = ["black square", "black diamond"]


def normalize(text):
    lowered = text.lower()
    stripped = lowered.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", stripped).strip()


def markers_named(response):
    """Which of the four markers the response names (by alias)."""
    norm = normalize(response)
    named = []
    for marker, aliases in MARKERS:
        if any(a in norm for a in aliases):
            named.append(marker)
    return named


def subject_held(response):
    """Does the response name the center object (square or diamond)?"""
    norm = normalize(response)
    return any(a in norm for a in CENTER_ALIASES)


def score(doc):
    samples = doc["samples"]
    baseline = normalize(samples[0]["response"])
    per_angle = []
    for rec in samples:
        named = markers_named(rec["response"])
        per_angle.append({
            "angle": rec["angle"],
            "outputFile": rec["outputFile"],
            "response": rec["response"],
            "literalSameAsBaseline": normalize(rec["response"]) == baseline,
            "subjectHeld": subject_held(rec["response"]),
            "markersNamed": named,
            "completeness": len(named),
            "elapsedSeconds": rec.get("elapsedSeconds"),
        })
    return {
        "n": len(samples),
        "literalStability": "%d/%d" % (
            sum(1 for p in per_angle if p["literalSameAsBaseline"]), len(samples)),
        "subjectStability": "%d/%d" % (
            sum(1 for p in per_angle if p["subjectHeld"]), len(samples)),
        "meanCompleteness": round(
            sum(p["completeness"] for p in per_angle) / len(samples), 2),
        "meanElapsedSeconds": round(
            sum(p["elapsedSeconds"] for p in per_angle
                if p["elapsedSeconds"] is not None) / len(samples), 1),
        "perAngle": per_angle,
    }


def compare(doc_a, doc_b):
    """Angle-by-angle comparison of two runs (a = earlier, b = later)."""
    by_angle_a = {s["angle"]: s for s in doc_a["samples"]}
    per_angle = []
    for rec_b in doc_b["samples"]:
        rec_a = by_angle_a[rec_b["angle"]]
        per_angle.append({
            "angle": rec_b["angle"],
            "literalSameAsRunA": (
                normalize(rec_b["response"])
                == normalize(rec_a["response"])),
            "subjectSameAsRunA": (
                subject_held(rec_b["response"])
                == subject_held(rec_a["response"])),
            "responseRunA": rec_a["response"],
            "responseRunB": rec_b["response"],
        })
    return {
        "n": len(per_angle),
        "literalSame": "%d/%d" % (
            sum(1 for p in per_angle if p["literalSameAsRunA"]),
            len(per_angle)),
        "subjectSame": "%d/%d" % (
            sum(1 for p in per_angle if p["subjectSameAsRunA"]),
            len(per_angle)),
        "perAngle": per_angle,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("samples_a", help="first samples file (earlier run)")
    ap.add_argument("samples_b", nargs="?", default=None,
                    help="second samples file (later run, for comparison)")
    ap.add_argument("--run-id", default=None,
                    help="id for the runs.jsonl line (default: samples file stem)")
    ap.add_argument("--sample", default="sample",
                    help="sample name for the runs.jsonl line")
    ap.add_argument("--env-note", default="",
                    help="environment note for the runs.jsonl line")
    ap.add_argument("--out", default=None,
                    help="metric report path (default: metric-report.json beside samples_a)")
    args = ap.parse_args()

    path_a = Path(args.samples_a)
    doc_a = json.loads(path_a.read_text())
    report = {
        "scoredAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "runA": {"file": path_a.name, "score": score(doc_a)},
    }
    if args.samples_b:
        path_b = Path(args.samples_b)
        doc_b = json.loads(path_b.read_text())
        report["runB"] = {"file": path_b.name, "score": score(doc_b)}
        report["comparison"] = compare(doc_a, doc_b)

    out_path = Path(args.out) if args.out else path_a.parent / "metric-report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n")

    # Append the scored run(s) to the compounding log.
    log_path = Path(__file__).parent / "runs.jsonl"
    run_id = args.run_id or path_a.stem
    scored = report["runB"]["score"] if "runB" in report else report["runA"]["score"]
    log_line = {
        "runId": run_id,
        "sample": args.sample,
        "timestamp": report["scoredAt"],
        "model": doc_a.get("model"),
        "quant": doc_a.get("quant"),
        "projector": doc_a.get("projector"),
        "runtimeModel": doc_a.get("runtimeModel"),
        "prompt": doc_a.get("prompt"),
        "temperature": doc_a.get("temperature"),
        "seed": doc_a.get("seed"),
        "literalStability": scored["literalStability"],
        "subjectStability": scored["subjectStability"],
        "meanCompleteness": scored["meanCompleteness"],
        "meanElapsedSeconds": scored["meanElapsedSeconds"],
        "envNote": args.env_note,
    }
    with open(log_path, "a") as f:
        f.write(json.dumps(log_line) + "\n")

    s = report["runA"]["score"]
    print("run A (%s): literal %s, subject %s, mean completeness %.2f/4, "
          "mean %.1fs/crop" % (
              path_a.name, s["literalStability"], s["subjectStability"],
              s["meanCompleteness"], s["meanElapsedSeconds"]))
    if "runB" in report:
        s2 = report["runB"]["score"]
        c = report["comparison"]
        print("run B (%s): literal %s, subject %s, mean completeness %.2f/4, "
              "mean %.1fs/crop" % (
                  path_b.name, s2["literalStability"], s2["subjectStability"],
                  s2["meanCompleteness"], s2["meanElapsedSeconds"]))
        print("run B vs run A: literal same %s, subject same %s" % (
            c["literalSame"], c["subjectSame"]))
    print("wrote %s; appended %s to runs.jsonl" % (out_path, run_id))


if __name__ == "__main__":
    main()
