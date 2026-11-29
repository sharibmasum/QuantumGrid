"""baselines/benchmark.py

Side-by-side benchmark of the classical methods and QAOA against the exact
optimum from brute force. Primary output: gap = (C_best - C_opt) / C_opt.
"""
import argparse                  # --with-noise command line
import sys
import time                      # wall-clock timing per method
from pathlib import Path

import pandas as pd              # results table
import matplotlib.pyplot as plt  # bar chart

# Make the repo root importable when run as `python baselines/benchmark.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from baselines.cost import exact_best                      # noqa: E402  brute-force optimum
from baselines.heuristics import heuristic_split, METHODS  # noqa: E402  random, spectral, kernighan_lin, annealing
from grid.loader import load_grid                          # noqa: E402
from quantum.qaoa import qaoa_split                        # noqa: E402  QAOA sampler (simulated)

# exact_best() brute-forces 2^(n-1) splits: fine for case14, hopeless for case30.
MAX_EXACT_BUSES = 20


def run_benchmark(problem, seeds=(0, 1, 2, 3, 4), budget=1000, qaoa_depth=1,
                  with_noise=False) -> pd.DataFrame:
    """Run every method on `problem` for each seed; return a summary indexed by method.

    With with_noise=True, a "qaoa_noisy" row (the existing depolarizing + readout
    noise model) sits next to the noiseless "qaoa" row. Both use the same seed,
    depth and budget, so their gaps are directly comparable.

    Keep budget (1000) and len(seeds) (5) small until you've timed one pass:
    qaoa_split is called once per seed and is the slow part.
    """
    if problem["n_buses"] > MAX_EXACT_BUSES:
        raise ValueError(
            f"{problem['name']} has {problem['n_buses']} buses: brute force is infeasible, "
            "so there is no exact optimum to measure a gap against"
        )

    # Exact minimum cost from brute force; every gap is measured against this.
    exact_cost = exact_best(problem)["cost"]
    if exact_cost == 0:
        raise ValueError("exact optimum cost is 0; gap is undefined")

    rows = []  # one row per (method, seed) run

    for seed in seeds:
        # Four classical methods through the shared heuristic interface.
        for method in METHODS:
            t0 = time.perf_counter()
            r = heuristic_split(problem, method=method, budget=budget, seed=seed)
            rows.append({"method": method, "seed": seed, "cost": r["cost"],
                         "time_s": time.perf_counter() - t0})

        # QAOA is not in METHODS, so it gets its own call and its own row.
        t0 = time.perf_counter()
        r = qaoa_split(problem, depth=qaoa_depth, budget=budget, seed=seed)
        rows.append({"method": "qaoa", "seed": seed, "cost": r["cost"],
                     "time_s": time.perf_counter() - t0})

        # Same seed, depth and budget, now sampled through the noise model.
        if with_noise:
            t0 = time.perf_counter()
            r = qaoa_split(problem, depth=qaoa_depth, budget=budget, seed=seed, noisy=True)
            rows.append({"method": "qaoa_noisy", "seed": seed, "cost": r["cost"],
                         "time_s": time.perf_counter() - t0})

    df = pd.DataFrame(rows)

    # Scope doc's gap formula: 0 means the method found the optimum.
    df["gap"] = (df["cost"] - exact_cost) / abs(exact_cost)

    # A valid split can never beat the exact minimum; a negative gap is a bug.
    if (df["gap"] < -1e-9).any():
        bad = df.loc[df["gap"] < -1e-9, ["method", "seed", "gap"]]
        raise AssertionError(f"gap below zero, which should be impossible:\n{bad}")

    # One row per method; gap is the primary column. std_gap is NaN for one seed.
    return (
        df.groupby("method")
          .agg(mean_gap=("gap", "mean"),
               std_gap=("gap", "std"),
               mean_cost=("cost", "mean"),
               mean_time_s=("time_s", "mean"))
          .sort_values("mean_gap")
    )


def plot_benchmark(df: pd.DataFrame):
    """Bar chart: method on x-axis, mean gap with std-dev error bars."""
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(df.index, df["mean_gap"], yerr=df["std_gap"].fillna(0), capsize=4)
    ax.set_xlabel("Method")
    ax.set_ylabel("Mean gap to exact optimum (0 = optimal)")
    ax.set_title("Quantum Grid benchmark")
    fig.tight_layout()
    return fig


def main(argv=None):
    p = argparse.ArgumentParser(description="Benchmark classical methods and QAOA.")
    p.add_argument("--grid", default="case14")
    p.add_argument("--with-noise", action="store_true",
                   help="also run QAOA through the noise model and report both gaps")
    p.add_argument("--depth", type=int, default=1, help="QAOA layers")
    p.add_argument("--budget", type=int, default=1000)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    args = p.parse_args(argv)

    df = run_benchmark(load_grid(args.grid), seeds=tuple(args.seeds), budget=args.budget,
                       qaoa_depth=args.depth, with_noise=args.with_noise)
    print(df.to_string(float_format=lambda x: f"{x:.4f}"))
    return df


if __name__ == "__main__":
    main()