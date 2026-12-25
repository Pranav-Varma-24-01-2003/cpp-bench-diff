#!/usr/bin/env python3
"""cpp-bench-diff: Differential fuzzer & latency regression gate for C++ optimizations."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import shlex
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class LatencyStats:
    runs: int
    min_ms: float
    mean_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float


@dataclass
class BenchmarkReport:
    baseline: str
    candidate: str
    cases: int
    seed: int
    mismatches: int
    first_counterexample: Optional[str]
    baseline_latency: LatencyStats
    candidate_latency: LatencyStats
    speedup_p50: float
    speedup_mean: float
    regression_pct_p50: float
    status: str
    failure_reason: Optional[str] = None


def percentile(sorted_values: List[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (p / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    weight = rank - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def summarize_latencies(samples_ms: List[float]) -> LatencyStats:
    ordered = sorted(samples_ms)
    mean_val = sum(ordered) / len(ordered) if ordered else 0.0
    return LatencyStats(
        runs=len(ordered),
        min_ms=round(ordered[0], 4) if ordered else 0.0,
        mean_ms=round(mean_val, 4),
        p50_ms=round(percentile(ordered, 50), 4),
        p95_ms=round(percentile(ordered, 95), 4),
        p99_ms=round(percentile(ordered, 99), 4),
        max_ms=round(ordered[-1], 4) if ordered else 0.0,
    )


def normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def compile_cpp(source: Path, out_bin: Path, compiler: str, flags: List[str]) -> None:
    cmd = [compiler, *flags, str(source), "-o", str(out_bin)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Compilation failed for {source}:\nCommand: {' '.join(cmd)}\n{proc.stderr}"
        )


def generate_input(generator: Path, seed: int, case_index: int) -> str:
    if generator.suffix == ".py":
        cmd = [sys.executable, str(generator), str(seed), str(case_index)]
    else:
        cmd = [str(generator), str(seed), str(case_index)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Generator failed on case {case_index} (seed={seed}):\n{proc.stderr}"
        )
    return proc.stdout


def run_binary(binary: Path, stdin_data: str, timeout_s: float) -> tuple[str, float]:
    start = time.perf_counter_ns()
    proc = subprocess.run(
        [str(binary)],
        input=stdin_data,
        capture_output=True,
        text=True,
        timeout=timeout_s,
    )
    elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000.0
    if proc.returncode != 0:
        raise RuntimeError(
            f"Runtime error in {binary.name} (exit {proc.returncode}):\n{proc.stderr}"
        )
    return proc.stdout, elapsed_ms


def format_markdown(report: BenchmarkReport) -> str:
    badge = "PASS" if report.status == "PASS" else "FAIL"
    b = report.baseline_latency
    c = report.candidate_latency
    speed_str = f"{report.speedup_p50:.2f}x"
    reg_str = f"{report.regression_pct_p50:+.2f}%"

    lines = [
        f"## `cpp-bench-diff` Report — **{badge}**",
        "",
        f"- **Baseline:** `{report.baseline}`",
        f"- **Candidate:** `{report.candidate}`",
        f"- **Test cases:** `{report.cases}` (seed `{report.seed}`)",
        f"- **Correctness mismatches:** `{report.mismatches}`",
        "",
        "| Metric | Baseline (ms) | Candidate (ms) | Delta |",
        "| :--- | ---: | ---: | ---: |",
        f"| **p50 (median)** | {b.p50_ms:.3f} | {c.p50_ms:.3f} | **{speed_str}** ({reg_str}) |",
        f"| **mean** | {b.mean_ms:.3f} | {c.mean_ms:.3f} | {report.speedup_mean:.2f}x |",
        f"| **p95** | {b.p95_ms:.3f} | {c.p95_ms:.3f} | — |",
        f"| **p99** | {b.p99_ms:.3f} | {c.p99_ms:.3f} | — |",
        f"| **min / max** | {b.min_ms:.3f} / {b.max_ms:.3f} | {c.min_ms:.3f} / {c.max_ms:.3f} | — |",
        "",
    ]

    if report.failure_reason:
        lines.extend([f"> **Failure reason:** {report.failure_reason}", ""])

    if report.first_counterexample:
        lines.extend(
            [
                f"Counterexample saved to `{report.first_counterexample}`.",
                "",
            ]
        )

    return "\n".join(lines)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Differential fuzzer & latency regression gate for C++ optimizations."
    )
    parser.add_argument("--baseline", required=True, help="Path to baseline C++ file.")
    parser.add_argument("--candidate", required=True, help="Path to candidate C++ file.")
    parser.add_argument(
        "--generator",
        required=True,
        help="Path to input generator (.py script or executable taking <seed> <case_index>).",
    )
    parser.add_argument("--cases", type=int, default=50, help="Number of test cases (default: 50).")
    parser.add_argument("--warmup", type=int, default=3, help="Warmup cases before timing (default: 3).")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42).")
    parser.add_argument("--compiler", default="g++", help="C++ compiler (default: g++).")
    parser.add_argument(
        "--flags",
        default="-O2 -std=c++17",
        help="Compiler flags (default: '-O2 -std=c++17').",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Per-case timeout in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--max-regression",
        type=float,
        default=None,
        help="Fail if candidate p50 latency is slower than baseline by more than this percent.",
    )
    parser.add_argument(
        "--min-speedup",
        type=float,
        default=None,
        help="Fail if candidate p50 speedup (baseline / candidate) is below this ratio.",
    )
    parser.add_argument(
        "--counterexample",
        default="counterexample.txt",
        help="Path to save the first failing input (default: counterexample.txt).",
    )
    parser.add_argument("--markdown", default=None, help="Optional path to write Markdown report.")
    parser.add_argument("--json", default=None, help="Optional path to write JSON report.")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    baseline_src = Path(args.baseline)
    candidate_src = Path(args.candidate)
    generator_path = Path(args.generator)
    flags = shlex.split(args.flags)
    exe_suffix = ".exe" if os.name == "nt" else ""

    for p in (baseline_src, candidate_src, generator_path):
        if not p.exists():
            print(f"Error: file not found: {p}", file=sys.stderr)
            return 2

    with tempfile.TemporaryDirectory(prefix="cpp_bench_diff_") as tmp:
        tmp_dir = Path(tmp)
        base_bin = tmp_dir / f"baseline{exe_suffix}"
        cand_bin = tmp_dir / f"candidate{exe_suffix}"

        compile_cpp(baseline_src, base_bin, args.compiler, flags)
        compile_cpp(candidate_src, cand_bin, args.compiler, flags)

        # Warmup runs (not recorded in latency stats)
        for w in range(max(0, args.warmup)):
            sample = generate_input(generator_path, args.seed, -(w + 1))
            run_binary(base_bin, sample, args.timeout)
            run_binary(cand_bin, sample, args.timeout)

        base_times: List[float] = []
        cand_times: List[float] = []
        mismatches = 0
        counterexample_file: Optional[str] = None
        rng = random.Random(args.seed)

        for i in range(args.cases):
            data = generate_input(generator_path, args.seed, i)
            # Randomize execution order per case to avoid systematic cache bias
            if rng.random() < 0.5:
                base_out, base_ms = run_binary(base_bin, data, args.timeout)
                cand_out, cand_ms = run_binary(cand_bin, data, args.timeout)
            else:
                cand_out, cand_ms = run_binary(cand_bin, data, args.timeout)
                base_out, base_ms = run_binary(base_bin, data, args.timeout)

            base_times.append(base_ms)
            cand_times.append(cand_ms)

            if normalize_output(base_out) != normalize_output(cand_out):
                mismatches += 1
                if counterexample_file is None:
                    ce_path = Path(args.counterexample)
                    ce_path.write_text(
                        f"=== CASE {i} (seed={args.seed}) ===\n"
                        f"--- INPUT ---\n{data}\n"
                        f"--- BASELINE OUTPUT ---\n{base_out}\n"
                        f"--- CANDIDATE OUTPUT ---\n{cand_out}\n",
                        encoding="utf-8",
                    )
                    counterexample_file = str(ce_path)
                    break

    base_stats = summarize_latencies(base_times)
    cand_stats = summarize_latencies(cand_times)

    speedup_p50 = (base_stats.p50_ms / cand_stats.p50_ms) if cand_stats.p50_ms > 0 else 1.0
    speedup_mean = (base_stats.mean_ms / cand_stats.mean_ms) if cand_stats.mean_ms > 0 else 1.0
    regression_pct_p50 = (
        ((cand_stats.p50_ms - base_stats.p50_ms) / base_stats.p50_ms) * 100.0
        if base_stats.p50_ms > 0
        else 0.0
    )

    status = "PASS"
    failure_reason = None

    if mismatches > 0:
        status = "FAIL"
        failure_reason = "Correctness mismatch detected between baseline and candidate."
    elif args.max_regression is not None and regression_pct_p50 > args.max_regression:
        status = "FAIL"
        failure_reason = (
            f"Candidate p50 regressed by {regression_pct_p50:.2f}% "
            f"(limit: {args.max_regression:.2f}%)."
        )
    elif args.min_speedup is not None and speedup_p50 < args.min_speedup:
        status = "FAIL"
        failure_reason = (
            f"Candidate p50 speedup {speedup_p50:.2f}x is below minimum "
            f"{args.min_speedup:.2f}x."
        )

    report = BenchmarkReport(
        baseline=str(baseline_src),
        candidate=str(candidate_src),
        cases=len(base_times),
        seed=args.seed,
        mismatches=mismatches,
        first_counterexample=counterexample_file,
        baseline_latency=base_stats,
        candidate_latency=cand_stats,
        speedup_p50=round(speedup_p50, 3),
        speedup_mean=round(speedup_mean, 3),
        regression_pct_p50=round(regression_pct_p50, 2),
        status=status,
        failure_reason=failure_reason,
    )

    md = format_markdown(report)
    print(md)

    if args.markdown:
        Path(args.markdown).write_text(md, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")

    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
