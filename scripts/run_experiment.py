"""Run a grid-splitting experiment and save the result to results/.

Examples from the repository root:
    python scripts/run_experiment.py --grid case14 --method spectral
    python scripts/run_experiment.py --method qaoa --depth 2 --budget 1000
    python scripts/run_experiment.py --all

Sweeps (LC-03): each depth/seed step is saved to results/ as soon as it
finishes, so a Live view watching results/ can update while the sweep runs.
    python scripts/run_experiment.py --method qaoa --depths 1-6 --seeds 0-4
    python scripts/run_experiment.py --method qaoa --depths 1-6 --seeds 0-4 --warm-start
    python scripts/run_experiment.py --all --seeds 0-4 --depths 1,2,3
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Make the repo root importable when this file is run as a script.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.plots import save_result  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from baselines.heuristics import METHODS, heuristic_split  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.qaoa import MAX_MONOLITHIC_QUBITS, qaoa_split  # noqa: E402
from quantum.sweep import _interpolate_angles  # noqa: E402

# Computing the exact optimum is practical only for smaller grids.
MAX_EXACT_BUSES = 20

ALL_METHODS = list(METHODS) + ["qaoa"]


def _int_list(text):
    """Parse '1-6', '0,2,5' or a mix like '1-3,6' into a list of ints."""
    values = []
    for part in text.split(","):
        lo, _, hi = part.strip().partition("-")
        values.extend(range(int(lo), int(hi) + 1) if hi else [int(lo)])
    return values


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Run one grid-splitting experiment."
    )
    parser.add_argument("--grid", default="case14")

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--method", choices=ALL_METHODS)
    group.add_argument(
        "--all",
        action="store_true",
        help="run every classical method plus QAOA and print a table",
    )

    parser.add_argument("--depth", type=int, default=1, help="QAOA layers (qaoa only)")
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--depths", type=_int_list, default=None,
                        help="sweep QAOA over these depths, e.g. 1-6 or 1,2,4 (overrides --depth)")
    parser.add_argument("--seeds", type=_int_list, default=None,
                        help="sweep over these seeds, e.g. 0-4 or 0,1,7 (overrides --seed)")
    parser.add_argument("--warm-start", action="store_true",
                        help="initialize QAOA depths after p=1 from the previous depth's optimized angles")
    args = parser.parse_args(argv)

    if args.budget < 1:
        parser.error("--budget must be positive")

    if args.seed < 0:
        parser.error("--seed must be nonnegative")

    if args.warm_start:
        if not args.all and args.method != "qaoa":
            parser.error("--warm-start requires --method qaoa or --all")
        depths = args.depths if args.depths is not None else [args.depth]
        if not depths or depths != list(range(1, len(depths) + 1)):
            parser.error("--warm-start requires consecutive ascending depths starting at p=1")
        if args.seeds is not None and (not args.seeds or any(s < 0 for s in args.seeds)):
            parser.error("--warm-start requires at least one nonnegative seed")

    return args


def run_method(problem, method, args, depth=None, seed=None, *, initial_params=None):
    depth = args.depth if depth is None else depth
    seed = args.seed if seed is None else seed
    if method == "qaoa":
        return qaoa_split(problem, depth=depth, budget=args.budget, seed=seed,
                          initial_params=initial_params)
    return heuristic_split(problem, method=method, budget=args.budget, seed=seed)


def plan_steps(methods, args):
    """Every (method, depth, seed) step to run, in order.

    Classical methods run once per seed (depth doesn't apply) and go first,
    so their reference numbers exist before the slower QAOA steps start.
    QAOA steps are ordered depth by depth, so each depth completes in turn.
    """
    seeds = args.seeds or [args.seed]
    depths = args.depths or [args.depth]
    steps = [(m, None, s) for m in methods if m != "qaoa" for s in seeds]
    if "qaoa" in methods:
        steps += [("qaoa", d, s) for d in depths for s in seeds]
    return steps


def run_and_save_method(problem, method, args, exact_cost, depth=None, seed=None,
                        *, initial_params=None, warm_start=False):
    """Run one method/depth/seed step, record its gap, and save the result.

    depth/seed default to args.depth/args.seed (single-run callers, e.g. the
    Streamlit live view, can omit them); a sweep passes each step's own values.
    warm_start identifies the sweep strategy, including its randomly initialized p=1.
    """
    t0 = time.perf_counter()
    result = run_method(problem, method, args, depth=depth, seed=seed,
                        initial_params=initial_params)
    wall_clock = time.perf_counter() - t0

    gap = None
    if exact_cost is not None and exact_cost != 0:
        gap = (result["cost"] - exact_cost) / abs(exact_cost)

    result["exact_cost"] = exact_cost
    result["gap"] = gap
    # Fill in the PRD §9.2 fields a method's own result doesn't carry, so
    # each file says what produced it. Never overwrites a method's fields.
    result.setdefault("method", method)
    result.setdefault("grid", args.grid)
    result.setdefault("budget", args.budget)
    result.setdefault("noise", False)
    result["warm_start"] = bool(warm_start and method == "qaoa")
    result.setdefault("wall_clock_seconds", wall_clock)  # simulator time (NFR-04)
    result.setdefault("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    # Saved now, one file per step, so results/ shows progress mid-sweep.
    path = save_result(result)
    return result, path


def main(argv=None):
    args = parse_args(argv)
    problem = load_grid(args.grid)
    if args.warm_start and problem["n_buses"] > MAX_MONOLITHIC_QUBITS:
        raise SystemExit("--warm-start is only supported by monolithic QAOA (e.g. case14)")

    exact_cost = None
    if problem["n_buses"] <= MAX_EXACT_BUSES:
        exact_cost = exact_best(problem)["cost"]

    methods = ALL_METHODS if args.all else [args.method]
    sweeping = args.depths is not None or args.seeds is not None
    steps = plan_steps(methods, args)
    rows = []
    # One independent INTERP chain per seed; the grid and budget are fixed per invocation.
    optimal_params = {}
    for i, (method, depth, seed) in enumerate(steps, start=1):
        warm_start = args.warm_start and method == "qaoa"
        initial_params = None
        if warm_start and depth > 1:
            initial_params = _interpolate_angles(optimal_params[depth - 1, seed])
        result, path = run_and_save_method(
            problem, method, args, exact_cost, depth=depth, seed=seed,
            initial_params=initial_params, warm_start=warm_start,
        )
        if warm_start:
            optimal_params[depth, seed] = result["optimal_params"]
        gap = result["gap"]
        gap_str = f"{gap:.4f}" if gap is not None else "n/a"
        if sweeping:
            depth_str = f" depth={depth}" if depth is not None else ""
            print(f"[{i}/{len(steps)}] method={method}{depth_str} seed={seed} "
                  f"cost={result['cost']:.3f} gap={gap_str} saved={path}", flush=True)
        else:
            print(f"method={method} cost={result['cost']:.3f} gap={gap_str} saved={path}")
        rows.append((method, result["cost"], gap_str, path))

    if args.all:
        print()
        print(f"{'method':<15}{'cost':>12}{'gap':>10}  saved")
        for method, cost, gap_str, path in rows:
            print(f"{method:<15}{cost:>12.3f}{gap_str:>10}  {path}")
        if exact_cost is not None:
            print(f"{'exact':<15}{exact_cost:>12.3f}")

    return rows


if __name__ == "__main__":
    # save_result() writes to a relative results/ directory.
    os.chdir(REPO_ROOT)
    main()
