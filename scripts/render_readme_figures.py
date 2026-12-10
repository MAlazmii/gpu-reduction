"""Render the README timing figures from the checked-in A100 measurements."""

import argparse
import json
import math
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


RECORD_PATH = Path(__file__).resolve().parents[1] / "results" / "a100-validation.json"


def load_record():
    record = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    if not record["hardware"]["gpu"].startswith("NVIDIA A100"):
        raise ValueError("Expected measurements on an NVIDIA A100")
    return record


def gpu_samples(record, backend, field, count):
    run = next(row for row in record["measurements"]
               if row["raw"]["backend"] == backend and row["raw"]["n"] == count)
    raw = run["raw"]
    samples = raw["samples"]
    elapsed = [sample[field] for sample in samples]
    if len(samples) != 5 or any(not math.isfinite(value) or value <= 0 for value in elapsed):
        raise ValueError("Expected five finite, positive timings")
    if any(sample["sum"] != raw["expected"] or
           (backend == "cuda" and sample["transfer_sum"] != raw["expected"])
           for sample in samples):
        raise ValueError("A recorded sum failed the reference check")
    stats = run["summary"][field]
    if (min(elapsed), median(elapsed), max(elapsed)) != (stats["min"], stats["median"], stats["max"]):
        raise ValueError("The stored statistics disagree with the samples")
    return [value * 1000 for value in elapsed]


def draw_wide(record, output):
    count = 1_048_577
    if not record["hardware"]["gpu"].startswith("NVIDIA A100"):
        raise ValueError("The timing card labels the measured hardware as NVIDIA A100")
    series = [
        ("GPU resident", "cuda", "resident_seconds", "#046b92", "o"),
        ("GPU + transfers", "cuda", "transfer_seconds", "#ae501d", "s"),
        ("One CPU thread", "cpu", "cpu_seconds", "#385374", "D"),
    ]
    background, ink, muted = "#f0f5f8", "#172d43", "#425970"
    figure = plt.figure(figsize=(10, 5.4), dpi=100, facecolor=background)
    figure.text(.046, .852, "CUDA reduction on A100", color=ink, fontsize=34, weight="bold")
    figure.text(.048, .765, f"{count:,} values  ·  median time (ms)", color=muted, fontsize=20)

    axes = figure.add_axes([.303, .194, .529, .512], facecolor=background)
    axes.set_xscale("log")
    axes.set_xlim(.009, 6.1)
    axes.set_ylim(-.58, 2.6)
    axes.set_yticks([2, 1, 0], [label for label, *_ in series], fontsize=17, color=ink)
    axes.set_xticks([.01, .1, 1, 5], ["0.01", "0.1", "1", "5"], fontsize=14, color=muted)
    axes.tick_params(axis="both", which="both", length=0, pad=10)
    axes.minorticks_off()
    axes.grid(axis="x", linewidth=1, color="#b8c7d4")
    axes.set_axisbelow(True)
    for spine in axes.spines.values():
        spine.set_visible(False)

    for position, (_, backend, field, color, marker) in zip((2, 1, 0), series):
        samples = gpu_samples(record, backend, field, count)
        midpoint = median(samples)
        axes.hlines(position, .009, 6.1, color="#d5dfe8", linewidth=1)
        axes.hlines(position, min(samples), max(samples), color=color, linewidth=2)
        axes.scatter(samples, position + np.linspace(.16, .43, len(samples)),
                     color=color, s=29, alpha=.73, linewidths=0, zorder=3)
        axes.scatter(midpoint, position, color=color, marker=marker, s=132,
                     edgecolors=background, linewidths=1.1, zorder=4)
        axes.text(1.24, position, f"{midpoint:.3f}", transform=axes.get_yaxis_transform(),
                  ha="right", va="center", color=color, fontsize=19, weight="bold")

    figure.text(.048, .065, "Five measured repeats per path  ·  Logarithmic time axis",
                color=muted, fontsize=16)
    figure.savefig(output, facecolor=background, metadata={"Software": None})
    plt.close(figure)


def draw_mobile(record, output):
    count = 1_048_577
    background, ink, muted = "#eff5f8", "#142f43", "#455c6d"
    series = (
        ("GPU resident", "cuda", "resident_seconds", "#00709a", "o"),
        ("GPU + transfers", "cuda", "transfer_seconds", "#a1401c", "s"),
        ("One CPU thread", "cpu", "cpu_seconds", "#35495e", "D"),
    )

    figure = plt.figure(figsize=(7.2, 5.3), dpi=100, facecolor=background)
    figure.text(.058, .890, "NVIDIA A100 reduction", color=ink, fontsize=30, weight="bold")
    figure.text(.060, .818, f"{count:,} values · Five repeats per path", color=muted, fontsize=18)

    axes = figure.add_axes([.073, .170, .851, .606], facecolor=background)
    axes.set_xscale("log")
    axes.set_xlim(.009, 7)
    axes.set_ylim(-.16, 2.87)
    axes.set_yticks([])
    axes.set_xticks([.01, .1, 1, 5], ["0.01", "0.1", "1", "5"], fontsize=17, color=muted)
    axes.minorticks_off()
    axes.tick_params(axis="x", length=0, pad=8)
    axes.grid(axis="x", linewidth=1, color="#c1d0db")
    axes.set_axisbelow(True)
    for spine in axes.spines.values():
        spine.set_visible(False)

    for position, (label, backend, field, color, marker) in zip((2, 1, 0), series):
        samples = gpu_samples(record, backend, field, count)
        midpoint = median(samples)
        text_transform = axes.get_yaxis_transform()
        axes.text(0, position + .52, label, transform=text_transform,
                  color=ink, fontsize=20, weight="medium", va="center")
        axes.text(1, position + .52, f"{midpoint:.3f} ms", transform=text_transform,
                  color=color, fontsize=23, weight="bold", va="center", ha="right")
        axes.hlines(position + .06, .009, 7, color="#d1dce5", linewidth=1)
        axes.hlines(position + .06, min(samples), max(samples), color=color, linewidth=2)
        axes.scatter(samples, position + np.linspace(.15, .28, len(samples)),
                     color=color, s=27, alpha=.65, linewidths=0, zorder=3)
        axes.scatter(midpoint, position + .06, color=color, marker=marker, s=98,
                     edgecolors=background, linewidths=1, zorder=4)

    figure.text(.061, .048, "Elapsed time (ms, log scale) · Bold values are medians",
                color=muted, fontsize=15)
    figure.savefig(output, metadata={"Software": None})
    plt.close(figure)


def draw_readme(record, output):
    count = 1_048_577
    paper, ink, muted = "#f8fafc", "#182f43", "#465b70"
    series = (
        ("GPU resident", "cuda", "resident_seconds", "#005e7c", "o"),
        ("GPU + transfers", "cuda", "transfer_seconds", "#99421f", "s"),
        ("One CPU thread", "cpu", "cpu_seconds", "#3e5368", "D"),
    )
    figure = plt.figure(figsize=(9, 6.75), dpi=100, facecolor=paper)
    figure.text(.075, .900, "A100 reduction timings", fontsize=33, color=ink, weight="bold")
    figure.text(.077, .823, f"{count:,} values · Five repeats per path", fontsize=21, color=muted)

    axes = figure.add_axes([.081, .164, .840, .579], facecolor=paper)
    axes.set_xscale("log")
    axes.set_xlim(.009, 7)
    axes.set_ylim(-.13, 2.86)
    axes.set_xticks([.01, .1, 1, 5], ["0.01", "0.1", "1", "5"], fontsize=21, color=muted)
    axes.set_yticks([])
    axes.minorticks_off()
    axes.tick_params(axis="x", length=0, pad=9)
    axes.grid(axis="x", color="#d4dfe7", linewidth=1.2)
    axes.set_axisbelow(True)
    for spine in axes.spines.values():
        spine.set_visible(False)

    for row, (label, backend, field, color, marker) in zip((2, 1, 0), series):
        samples = gpu_samples(record, backend, field, count)
        value = median(samples)
        transform = axes.get_yaxis_transform()
        axes.text(0, row + .59, label, transform=transform, color=ink, fontsize=23, va="center")
        axes.text(1, row + .59, f"{value:.3f} ms", transform=transform,
                  color=color, fontsize=25, weight="bold", va="center", ha="right")
        axes.hlines(row + .06, .009, 7, color="#dbe4ec", linewidth=1)
        axes.hlines(row + .06, min(samples), max(samples), color=color, linewidth=2)
        axes.scatter(samples, row + np.linspace(.13, .34, len(samples)),
                     color=color, s=37, alpha=.80, linewidths=0, zorder=3)
        axes.scatter(value, row + .06, color=color, marker=marker, s=132,
                     edgecolors=paper, linewidths=1, zorder=4)

    figure.text(.50, .049, "Elapsed time (ms, log scale) · Bold values are medians",
                ha="center", color=muted, fontsize=19)
    figure.savefig(output, facecolor=paper, metadata={"Software": None})
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path, help="New directory for the three PNGs")
    args = parser.parse_args()
    data = load_record()
    try:
        args.output_directory.mkdir(parents=True)
    except FileExistsError:
        parser.error(f"output directory already exists: {args.output_directory}")
    with plt.style.context("default"):
        draw_wide(data, args.output_directory / "a100-transfer-cost.png")
        draw_mobile(data, args.output_directory / "a100-transfer-cost-mobile.png")
        draw_readme(data, args.output_directory / "a100-readme.png")


if __name__ == "__main__":
    main()
