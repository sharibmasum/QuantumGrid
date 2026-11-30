import argparse
import itertools
import os
import sys
from pathlib import Path
from time import perf_counter

import pandas as pd
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parent.parent
if __name__ == "__main__" and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.plots import save_result
from baselines.cost import exact_best
from grid.loader import load_grid
from quantum.qaoa import qaoa_split

DEFAULT_DEPTHS = tuple(range(1, 7))
DEFAULT_BUDGET = 2000


def run_sweep(
    problem, depths=DEFAULT_DEPTHS, budgets=(DEFAULT_BUDGET,), seeds=(0, 1, 2)
) -> pd.DataFrame:
    """Return one row per depth, shot budget and seed, and save a §9.3 JSON record."""
    exact_cost = exact_best(problem)["cost"]

    if exact_cost == 0:
        raise ValueError("Exact cost cannot be zero when calculating the gap.")

    depths = tuple(depths)
    rows = []
    for depth, budget, seed in itertools.product(depths, budgets, seeds):
        started = perf_counter()
        r = qaoa_split(problem, depth=depth, budget=budget, seed=seed)
        elapsed = perf_counter() - started
        gap = (r["cost"] - exact_cost) / abs(exact_cost)
        rows.append({"depth": depth, "budget": budget, "seed": seed,
                     "cost": r["cost"], "gap": gap, "wall_clock_seconds": elapsed})

    save_result({
        "grid": problem["name"],
        "sweep_over": "depth",
        "values": list(depths),
        "warm_start": False,
        "results": [
            {
                "depth": row["depth"],
                "budget": row["budget"],
                "seed": row["seed"],
                "gap_to_optimal": row["gap"],
                "wall_clock_seconds": row["wall_clock_seconds"],
            }
            for row in rows
        ],
    })
    return pd.DataFrame(
        rows, columns=["depth", "budget", "seed", "cost", "gap", "wall_clock_seconds"]
    )


def plot_convergence(df: pd.DataFrame):
    fig, ax = plt.subplots()
    for budget, group in df.groupby("budget"):
        means = group.groupby("depth")["gap"].mean()
        ax.plot(means.index, means.values, marker="o", label=f"budget={budget}")
    ax.set_xlabel("QAOA depth (p)")
    ax.set_ylabel("mean gap to exact_best")
    ax.legend()
    return fig


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sweep QAOA depths on case14.")
    parser.add_argument("--depths", default="1-6", help="inclusive depth range (e.g. 1-6)")
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="shots per run")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    try:
        first, last = map(int, args.depths.split("-"))
    except ValueError:
        parser.error("--depths requires an inclusive range such as 1-6")
    if not 1 <= first <= last:
        parser.error("--depths requires a positive, ascending range")
    if args.budget < 1:
        parser.error("--budget must be positive")
    if args.seed < 0:
        parser.error("--seed must be nonnegative")

    rows = run_sweep(
        load_grid("case14"), range(first, last + 1), (args.budget,), (args.seed,)
    )
    print(rows.rename(columns={"gap": "gap_to_optimal"}).to_string(index=False))


if __name__ == "__main__":
    os.chdir(REPO_ROOT)
    main()
