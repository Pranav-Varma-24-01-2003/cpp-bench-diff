# `cpp-bench-diff`

[![CI](https://github.com/Pranav-Varma-24-01-2003/cpp-bench-diff/actions/workflows/ci.yml/badge.svg)](https://github.com/Pranav-Varma-24-01-2003/cpp-bench-diff/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-17%2B-00599C?logo=cplusplus&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-22c55e)

**A zero-dependency differential fuzzer and latency regression gate for C++ optimizations.**

---

## Why I built this

When optimizing C++ code (manually or with AI coding tools), two silent failures happen constantly:
1. **Subtle correctness bugs** on rare edge cases (e.g., all-negative inputs, integer overflows, off-by-one bounds).
2. **Hidden performance regressions** that pass unit tests without anyone noticing.

`cpp-bench-diff` compiles both a **baseline** (reference) and a **candidate** (optimized) C++ file, runs randomized **differential fuzzing** in randomized execution order (to reduce cache bias), measures **p50 / p95 / p99 latency**, saves the first failing counterexample on mismatch, and exits non-zero if accuracy or latency fails your CI gate.

---

## Features

- **Zero pip dependencies** — pure Python 3 stdlib + `g++`.
- **Differential fuzzing** — deterministic RNG seed so every failure is 100% reproducible.
- **Counterexample capture** — writes the exact failing input, baseline output, and candidate output to `counterexample.txt`.
- **Latency percentiles** — `min`, `mean`, `p50`, `p95`, `p99`, `max`, plus speedup ratio and regression delta.
- **Bias reduction** — warmup runs + randomized baseline/candidate execution order per case.
- **CI-ready** — exports Markdown (`--markdown`) and JSON (`--json`) reports and ships as a reusable **GitHub Composite Action** (`action.yml`).

---

## Quickstart

```bash
git clone https://github.com/Pranav-Varma-24-01-2003/cpp-bench-diff.git
cd cpp-bench-diff

python cpp_bench_diff.py \
  --baseline examples/subarray_brute.cpp \
  --candidate examples/subarray_opt.cpp \
  --generator examples/gen_subarray.py \
  --cases 30 \
  --seed 42 \
  --min-speedup 1.1 \
  --markdown bench-report.md
```

### Real Benchmark Output (`examples/subarray_brute.cpp` vs `examples/subarray_opt.cpp`)

> Measured locally with `g++ 8.1.0 -O2 -std=c++17`, `30` randomized cases (`n` up to 4500, end-to-end wall-clock including process startup):

| Metric | Baseline (ms) | Candidate (ms) | Delta |
| :--- | ---: | ---: | ---: |
| **p50 (median)** | 13.294 | 9.644 | **1.38x** (-27.46%) |
| **mean** | 13.487 | 9.918 | 1.36x |
| **p95** | 16.165 | 10.887 | — |
| **p99** | 20.823 | 15.520 | — |
| **min / max** | 8.211 / 22.527 | 8.239 / 17.280 | — |

### Catching a Buggy Optimization

```bash
python cpp_bench_diff.py \
  --baseline examples/subarray_brute.cpp \
  --candidate examples/subarray_buggy.cpp \
  --generator examples/gen_subarray.py \
  --cases 20
```
Exits with code `1` and saves the exact all-negative counterexample to `counterexample.txt`.

---

## Use as a GitHub Action

```yaml
- name: Verify C++ optimization
  uses: Pranav-Varma-24-01-2003/cpp-bench-diff@main
  with:
    baseline: path/to/baseline.cpp
    candidate: path/to/candidate.cpp
    generator: path/to/generator.py
    cases: "50"
    max-regression: "5"
    markdown: bench-report.md
```

---

## Run Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

[MIT](LICENSE)
