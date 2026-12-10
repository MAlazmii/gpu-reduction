#!/usr/bin/env python3
"""Plot recorded A100 measurements. Requires matplotlib; never overwrites outputs.
Usage: python3 scripts/plot_results.py NEW_DIRECTORY
"""
from io import StringIO
import json
import math
from pathlib import Path
import statistics
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: plot_results.py NEW_DIRECTORY')
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    record = json.loads((ROOT / 'results/a100-validation.json').read_text())
    series = [('cpu', 'cpu_seconds', 'CPU · one thread', '#505c67'),
              ('cuda', 'resident_seconds', 'GPU resident', '#126498'),
              ('cuda', 'transfer_seconds', 'GPU + transfers', '#a24921')]
    sizes = record['checks']['benchmark']['sizes']
    values = {}
    for backend, field, _, _ in series:
        rows = []
        for n in sizes:
            run = next(r for r in record['measurements'] if r['raw']['backend'] == backend and r['raw']['n'] == n)
            samples = [s[field] for s in run['raw']['samples']]
            if len(samples) != 5 or any(not math.isfinite(v) or v <= 0 for v in samples):
                raise ValueError('Expected five strictly positive measured samples')
            actual = (min(samples), statistics.median(samples), max(samples))
            saved = run['summary'][field]
            if actual != (saved['min'], saved['median'], saved['max']):
                raise ValueError('Stored summary does not match raw data')
            if any(s['sum'] != run['raw']['expected'] or
                   (backend == 'cuda' and s['transfer_sum'] != run['raw']['expected'])
                   for s in run['raw']['samples']):
                raise ValueError('Numerically invalid measurement')
            rows.append([v * 1000 for v in samples])
        values[field] = rows

    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 12,
                         'svg.hashsalt': 'gpu-reduction-a100-v3'})
    bg, ink, muted = '#ffffff', '#20272d', '#495660'
    fig, axes = plt.subplots(1, len(sizes), squeeze=False, sharex=True, sharey=True,
                             figsize=(12, 5.2), facecolor=bg)
    fig.subplots_adjust(left=.173, right=.969, top=.711, bottom=.273, wspace=.15)
    fig.text(.041, .919, 'Reduction time by array length', color=ink, fontsize=27, weight='bold')
    fig.text(.041, .848, 'NVIDIA A100 40 GB  /  6 November 2026  /  five repetitions per size',
             color=muted, fontsize=11, fontfamily='DejaVu Sans Mono')

    elapsed = [value for rows in values.values() for samples in rows for value in samples]
    lo = min(.008, min(elapsed) * .8)
    hi = max(8, max(elapsed) * 1.2)
    for i, (ax, size) in enumerate(zip(axes[0], sizes)):
        ax.set_xscale('log')
        ax.set_xlim(lo, hi)
        ax.set_ylim(-.56, 2.56)
        ax.set_yticks([2, 1, 0], [label for _, _, label, _ in series])
        ax.set_xticks([.01, .1, 1, 5], ['0.01', '0.1', '1', '5'])
        ax.tick_params(axis='both', which='both', colors=muted, length=0, pad=7)
        ax.tick_params(axis='y', labelleft=i == 0)
        ax.minorticks_off()
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(axis='x', color='#d9e0e5', linewidth=.8)
        ax.set_axisbelow(True)
        ax.set_title(f'{size:,} values', loc='left', fontsize=15, pad=12, color=ink)

        for j, (_, field, _, color) in enumerate(series):
            y = 2 - j
            samples = values[field][i]
            median = statistics.median(samples)
            ax.axhline(y, linewidth=.8, color='#e9edf0', zorder=0)
            ax.hlines(y, min(samples), max(samples), linewidth=2.2, color=color, zorder=2)
            # Offset repeats vertically so even equal values remain visible.
            ax.scatter(samples, [y + .17 + k * .053 for k in range(len(samples))],
                       s=19, color=color, alpha=.7, linewidths=0, zorder=3)
            ax.scatter(median, y, marker=('o', 's', '^')[j], s=67,
                       color=color, edgecolors=bg, linewidths=.85, zorder=4)

    fig.supxlabel('Elapsed time (ms, log scale)', x=.57, y=.174, color=ink, fontsize=12)
    fig.text(.041, .111, 'Small dots: individual repetitions   /   Large markers: median   /   Line: min–max',
             color=ink, fontsize=10)
    fig.text(.041, .067, 'Float32 inputs, float64 sums. Setup and allocation excluded. Transfers use pageable host memory.',
             color=muted, fontsize=9.5)
    fig.text(.041, .028, 'Source: results/a100-validation.json / 71a3fe7. CPU model, clocks and contention were unrecorded.',
             color=muted, fontsize=9.5)
    fig.savefig(output / 'a100-timings.png', dpi=170, facecolor=bg)
    svg = StringIO()
    fig.savefig(svg, format='svg', facecolor=bg, metadata={'Date': None})
    with (output / 'a100-timings.svg').open('x', encoding='utf-8') as file:
        file.write('\n'.join(line.rstrip() for line in svg.getvalue().splitlines()) + '\n')
    plt.close(fig)
    print(output / 'a100-timings.png')


if __name__ == '__main__':
    main()
