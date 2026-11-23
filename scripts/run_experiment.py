"""One command that runs a full experiment end to end.

Loads a grid, runs one method (classical heuristic or QAOA), scores it
against the exact optimum when the grid is small enough, and saves the
result to results/.

Examples (run from anywhere):
    python scripts/run_experiment.py --grid case14 --method spectral
    python scripts/run_experiment.py --method qaoa --depth 2 --budget 1000
    python scripts/run_experiment.py --all
"""

import argparse
import os
import sys
from pathlib import Path

# Make the repo root importable when run as `python scripts/run_experiment.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.plots import save_result  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from baselines.heuristics import METHODS, heuristic_split  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.qaoa import qaoa_split  # noqa: E402

# exact_best() brute-forces 2^(n-1) splits: fine for case14 (~8k),
# hopeless for case30 (~500M). Skip the gap above this size.
MAX_EXACT_BUSES = 20

ALL_METHODS = list(METHODS) + ["qaoa"]


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Run one grid-splitting experiment.")
    p.add_argument("--grid", default="case14")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--method", choices=ALL_METHODS)
    group.add_argument("--all", action="store_true",
                       help="run every classical method plus QAOA and print a table")
    p.add_argument("--depth", type=int, default=1, help="QAOA layers (qaoa only)")
    p.add_argument("--budget", type=int, default=1000)
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args(argv)


def run_method(problem, method, args):
    if method == "qaoa":
        return qaoa_split(problem, depth=args.depth, budget=args.budget, seed=args.seed)
    return heuristic_split(problem, method=method, budget=args.budget, seed=args.seed)


def main(argv=None):
    args = parse_args(argv)
    problem = load_grid(args.grid)

    exact_cost = None
    if problem["n_buses"] <= MAX_EXACT_BUSES:
        exact_cost = exact_best(problem)["cost"]

    methods = ALL_METHODS if args.all else [args.method]
    rows = []
    for method in methods:
        result = run_method(problem, method, args)
        gap = None
        if exact_cost is not None and exact_cost != 0:
            gap = (result["cost"] - exact_cost) / abs(exact_cost)
        result["exact_cost"] = exact_cost
        result["gap"] = gap
        path = save_result(result)
        gap_str = f"{gap:.4f}" if gap is not None else "n/a"
        print(f"method={method} cost={result['cost']:.3f} gap={gap_str} saved={path}")
        rows.append((method, result["cost"], gap_str, path))

    if args.all:
        print()
        print(f"{'method':<15}{'cost':>12}{'gap':>10}  saved")
        for method, c, gap_str, path in rows:
            print(f"{method:<15}{c:>12.3f}{gap_str:>10}  {path}")
        if exact_cost is not None:
            print(f"{'exact':<15}{exact_cost:>12.3f}")

    return rows


if __name__ == "__main__":
    # save_result() writes to a relative results/ dir; anchor it at the repo root.
    os.chdir(REPO_ROOT)
    main()
