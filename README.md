# GPU Reduction

On an NVIDIA A100, the median time to sum 1,048,577 values was 0.025 ms
once the array was on the GPU and 0.846 ms with transfers included. Each
median comes from five repetitions in the same recorded experiment.

[CUDA source](src/cuda.cu) · [A100 validation](docs/validation.md) · [Raw timings](results/a100-validation.json)

<picture>
  <source media="(max-width: 767px)" srcset="docs/images/a100-transfer-cost-mobile.png">
  <img src="docs/images/a100-transfer-cost.png" alt="A100 dot plot on a logarithmic time axis. Median times for 1,048,577 values were 0.025 ms for resident data, 0.846 ms with transfers, and 4.161 ms on one CPU thread.">
</picture>

Small dots show individual repetitions, large markers show medians, and
horizontal lines show the observed ranges.

I wrote a single-threaded C++17 reference and a CUDA implementation to
measure those costs separately. Both sum float32 arrays into a float64
accumulator and check the answer against an analytical reference.

The [6 November 2026 A100 run](docs/validation.md) passed the CUDA tests,
all four Compute Sanitizer tools and benchmark reproduction. See the
[A100 measurement record](results/a100-validation.json) for raw timings and tested
source fingerprints. The [Linux CPU checks on `main`](https://github.com/MAlazmii/gpu-reduction/actions/workflows/cpu-validation.yml?query=branch%3Amain)
cover GCC and Clang. [Stable release v0.1.1](https://github.com/MAlazmii/gpu-reduction/releases/tag/v0.1.1).

## Recorded A100 results

<details>
<summary>Compare timings across all three input sizes</summary>

![A100 elapsed-time panels for three input sizes showing CPU, resident GPU and transfer-inclusive GPU timings on a shared logarithmic scale](docs/images/a100-timings.png)

Each panel uses the same elapsed-time scale as the others. The host CPU model,
clock controls and contention conditions remain unknown, so the comparison
applies to this experiment.

</details>

### Reproduce the figures

From the repository root, install the optional plotting dependencies on Python
3.11 or later. Both renderers read the [saved A100 measurements](results/a100-validation.json).

```sh
python3 -m pip install -r requirements-plot.txt
python3 scripts/render_readme_figures.py figures-readme
python3 scripts/plot_results.py figures-all-sizes
```

The first renderer writes the desktop and mobile lead PNGs. The second writes
the three-size PNG and SVG. Each checks the recorded summaries against the five
samples and requires a new output directory. Rendering the figures requires no GPU.

## Run the CPU reference

Requires a C++17 compiler, Make and Python 3.9+; no Python packages required.

```sh
make CXX=c++ test
./build/reduce_cpu 65537 cancellation 5
python3 scripts/benchmark.py results/local-example --backend cpu
```

On the author's Mac, use `CXX=/usr/bin/clang++` if an unrelated compiler earlier
on PATH has a different architecture. CPU tests do not require CUDA.

The example must report `"expected":100032768`, `"validation":"pass"` and five
samples with `"sum":100032768`. Timings vary; tiny cases may measure zero clock ticks.

## Build and validate on NVIDIA hardware

Requires a compatible NVIDIA GPU/driver and CUDA Toolkit with `nvcc` and
`compute-sanitizer`. For the verified CUDA 13/A100 configuration, target the
A100's compute capability 8.0 explicitly. See [validation](docs/validation.md)
for the recorded compiler and driver versions.

```sh
make CXX=g++ test
make CUDA_ARCH=sm_80 test-cuda gpu-sanitize
python3 scripts/benchmark.py results/local-gpu-example --backend both --repeats 5
```

For older Volta GPUs, the CUDA 12.0 compilation check used `CUDA_ARCH=sm_70`.
CUDA 13 removed offline compilation for Volta. Choose a target supported by
your device and toolkit.

`CXX` controls the CPU build. When CUDA requires a particular compatible host
compiler, pass `-ccbin` through `NVCCFLAGS`. For example, with GNU C++ 13 installed:

```sh
make CUDA_ARCH=sm_80 NVCCFLAGS='-O3 -std=c++17 -lineinfo -ccbin=g++-13' test-cuda gpu-sanitize
```

Use `NVCC=/path/to/nvcc` to select a toolkit installation. The CUDA tests and
sanitizer require a working CUDA device and report failures if one is missing.

## Input and result contract

- CPU: `reduce_cpu N PATTERN REPEATS`
- CUDA: `reduce_cuda N PATTERN REPEATS [THREADS]`
- `N`: 1–16,777,216; `REPEATS`: 1–100.
- Patterns: `ones`, `alternating`, `ramp`, `cancellation`.
- CUDA block size: 64, 128, 256 or 512; default 256.

Every run prints one JSON record with configuration, analytical expectation,
validation status, raw samples and backend/device metadata. Errors go to stderr
and produce a nonzero exit. Inputs are generated deterministically; no downloaded
dataset or random seed is needed. See [numerical contract](docs/numerics.md).

## How the GPU path works

```mermaid
flowchart LR
    H[Host float32 array] -->|Upload| D[Device input]
    D --> B[Grid-stride loading and float64 block sums]
    B --> R[Reduce partial sums in disjoint scratch buffers]
    R -->|Download one float64 scalar| V[Independent analytical check]
```

Every thread participates in block synchronization, including threads beyond the
array tail. Up to 1,024 blocks write separate partial sums; subsequent passes
reduce them to one scalar. The original device input stays intact for repetitions.

## What the timings mean

| Measurement | Includes | Excludes |
|---|---|---|
| CPU | Single-thread reduction, host steady clock | Generation, allocation, validation |
| CUDA resident | All reduction passes, CUDA event interval | Upload and scalar download |
| CUDA with transfers | Pageable-host upload, reduction, blocking scalar download | Context/buffer setup, input generation, validation |

Both paths warm up before repeated measurements. This is an educational custom
kernel, not a claim to beat CUB or a tuned multithread CPU reduction. Float64
throughput varies by GPU. The recorded A100 measurements are a bounded first run, not evidence of peak
bandwidth or a general speedup; bottleneck attribution still needs profiling. See [measurement protocol](docs/benchmarking.md).

Benchmark folders must be new. They preserve raw stdout/stderr, validation logs,
compiler commands, source/binary hashes and min/median/max timings. The
report shows whether a run finished, failed or was interrupted. The GitHub
workflow exercises the CPU path. The GPU evidence comes from the recorded
A100 experiment above.

## Provenance and license

[MIT licensed](LICENSE). This project was written separately from the university
coursework. No archived source, assessment solutions, reports or historical GPU
measurements were copied. Original archives remain private and unchanged.
See [provenance](docs/provenance.md) and [contribution guidance](CONTRIBUTING.md).
