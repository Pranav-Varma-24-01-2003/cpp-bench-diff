#!/usr/bin/env python3
"""Deterministic randomized input generator for maximum subarray examples."""

import random
import sys


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    case_idx = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    rng = random.Random((seed * 1_000_003) ^ (case_idx * 9176))

    # Every 10th case forces all-negative arrays to expose edge-case bugs.
    if case_idx >= 0 and case_idx % 10 == 9:
        n = rng.randint(20, 200)
        vals = [rng.randint(-1000, -1) for _ in range(n)]
    else:
        n = rng.randint(3000, 4500)
        vals = [rng.randint(-1000, 1000) for _ in range(n)]

    print(n)
    print(" ".join(map(str, vals)))


if __name__ == "__main__":
    main()
