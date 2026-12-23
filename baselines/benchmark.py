"""baselines/benchmark.py

Side-by-side benchmark of the classical methods and QAOA against the exact
optimum from brute force. Primary output: gap = (C_best - C_opt) / C_opt.
"""
import argparse                  # CLI: --with-noise, --check-gates
import json                      # reading results/*.json
import re                        # timestamp in result filenames
import sys
import time                      # wall-clock timing per method
from pathlib import Path

# Make the repo root importable when run as `python baselines/benchmark.py`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import pandas as pd              # results table
import matplotlib.pyplot as plt  # bar chart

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


# ---------------------------------------------------------------------------
# Gate checking: LC-01 / QUAN-42 (PRD §3, §7 FR-13, §12)
#
# This is the ONE implementation of PRD §3's definition of advantage and of
# the §12 gates. Anything else that says whether there is an advantage (for
# example the dashboard's verdict indicator, DS-04) must call check_gates()
# and verdict() rather than reimplement them. See docs/gate-checking.md.
#
# Usage:
#     python baselines/benchmark.py --check-gates
#     python baselines/benchmark.py --check-gates --results-dir path/to/results
# ---------------------------------------------------------------------------

RESULTS_DIR = _REPO_ROOT / "results"

MIN_SEEDS = 5                   # PRD §3: reproduced across >= 5 seeds
MAX_FAIR_RATIO = 100.0          # Gate P1-1: no method lands > 100x off optimal
P1_DEPTHS = tuple(range(1, 7))  # Gate P1-2: p = 1..6
SPEED_FACTOR = 0.5              # PRD §3(b) "meaningfully lower": <= half the wall-clock
CLASSICAL_METHODS = tuple(METHODS)
FAIRNESS_GRID = "case14"        # Gate P1-1 is measured where an exact optimum exists

# Gate statuses. NO DATA and MANUAL exist so the checker never prints a PASS or
# FAIL it cannot back with result files (PRD §7 NFR-08).
PASS, FAIL, NO_DATA, MANUAL = "PASS", "FAIL", "NO DATA", "MANUAL"

# Verdicts (PRD §6.6, FR-18).
NOT_ENOUGH_DATA = "not enough data yet"
NO_ADVANTAGE = "no advantage found"
ACCURACY_EDGE = "accuracy edge found"
SPEED_EDGE = "speed edge found"

_FILENAME_TS = re.compile(r"_(\d{8}T\d{6})_")
_CONFIG_FIELDS = ("method", "grid", "depth", "budget", "noise", "warm_start", "hardware",
                  "objective")


def normalize_record(raw: dict, source: str = "") -> dict:
    """Map one result dict (as written by save_result) onto the PRD §9.2 fields.

    Only fills in names and defaults; never changes a cost or a gap. Fields an
    older result file lacks become None, except `noise`/`warm_start`/`hardware`,
    which default to False, and `objective`, which defaults to "mean".
    """
    gap = raw.get("gap_to_optimal", raw.get("gap"))
    exact = raw.get("exact_cost")
    if gap is None and exact:
        gap = (raw["cost"] - exact) / abs(exact)
    match = _FILENAME_TS.search(source)
    timestamp = raw.get("timestamp") or (match.group(1) if match else "")
    return {
        "method": raw["method"],
        "grid": raw.get("grid"),
        "seed": raw.get("seed"),
        "depth": raw.get("depth") if raw["method"] == "qaoa" else None,
        "budget": raw.get("budget"),
        "noise": bool(raw.get("noise", False)),
        "warm_start": bool(raw.get("warm_start", False)),
        "hardware": bool(raw.get("hardware", False)),
        "objective": raw.get("objective", "mean"),
        "optimizer_shots": raw.get("optimizer_shots"),
        "cost": float(raw["cost"]),
        "gap": None if gap is None else float(gap),
        "wall_clock_seconds": raw.get("wall_clock_seconds", raw.get("time_s")),
        "split": raw.get("split"),
        # Digits only, so "2026-11-24T00:50:50Z" and "20261117T184447" sort together.
        "timestamp": re.sub(r"\D", "", str(timestamp)),
        "source": raw.get("source", source),
    }


def load_results(results_dir=RESULTS_DIR) -> list[dict]:
    """Read every results/*.json file into a normalized record."""
    records = []
    for path in sorted(Path(results_dir).glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            print(f"warning: skipping unreadable result file {path}", file=sys.stderr)
            continue
        if isinstance(raw, dict) and "method" in raw and "cost" in raw:
            records.append(normalize_record(raw, source=path.name))
    return records


def summarize_results(records: list[dict]) -> list[dict]:
    """One row per configuration (method, grid, depth, budget, noise, warm_start,
    hardware, objective), keeping only the newest record for each seed.

    A mean is None when any record in the group lacks that field, so a partial
    number is never reported as if it covered every seed.
    """
    latest = {}
    for r in records:
        if r["seed"] is None:
            continue
        key = tuple(r[f] for f in _CONFIG_FIELDS) + (r["seed"],)
        if key not in latest or (r["timestamp"], r["source"]) > (
                latest[key]["timestamp"], latest[key]["source"]):
            latest[key] = r

    groups = {}
    for r in latest.values():
        groups.setdefault(tuple(r[f] for f in _CONFIG_FIELDS), []).append(r)

    def _mean(values):
        return None if any(v is None for v in values) else sum(values) / len(values)

    rows = []
    for key, rs in groups.items():
        rows.append({
            **dict(zip(_CONFIG_FIELDS, key)),
            "n_seeds": len(rs),
            "mean_cost": _mean([r["cost"] for r in rs]),
            "mean_gap": _mean([r["gap"] for r in rs]),
            "mean_wall_clock_seconds": _mean([r["wall_clock_seconds"] for r in rs]),
            "records": rs,
        })
    rows.sort(key=lambda row: tuple(str(row[f]) for f in _CONFIG_FIELDS))
    return rows


def _as_rows(records, results_dir):
    if records is None:
        records = load_results(results_dir)
    else:
        records = [normalize_record(r) for r in records]
    return summarize_results(records)


def _powered(rows, method, grid, **match):
    """Configurations of `method` on `grid` with >= MIN_SEEDS seeds."""
    return [r for r in rows
            if r["method"] == method and r["grid"] == grid and r["n_seeds"] >= MIN_SEEDS
            and all(r[k] == v for k, v in match.items())]


def _best_qaoa(rows, grid):
    """Best-performing noiseless simulator QAOA configuration on `grid` (lowest mean gap)."""
    candidates = [r for r in _powered(rows, "qaoa", grid, noise=False, hardware=False)
                  if r["mean_gap"] is not None]
    return min(candidates, key=lambda r: r["mean_gap"], default=None)


def _describe(row):
    parts = [row["method"]]
    if row["depth"] is not None:
        parts.append(f"p={row['depth']}")
    if row["method"] == "qaoa":
        parts.append(f"objective={row['objective']}")
    parts.append(f"budget={row['budget']}")
    if row["warm_start"]:
        parts.append("warm-start")
    if row["noise"]:
        parts.append("noisy")
    if row["hardware"]:
        parts.append("hardware")
    return " ".join(parts) + f" ({row['n_seeds']} seeds)"


# -- the gates (PRD §12) ------------------------------------------------------

def _gate_p1_1(rows):
    grid = FAIRNESS_GRID
    worst = {}
    for m in CLASSICAL_METHODS:
        ratios = [1 + r["mean_gap"] for r in rows
                  if r["method"] == m and r["grid"] == grid and r["mean_gap"] is not None]
        if ratios:
            worst[m] = max(ratios)
    missing = [m for m in CLASSICAL_METHODS if m not in worst]
    if missing:
        return NO_DATA, f"no {grid} results with a gap for: {', '.join(missing)}"
    off = {m: x for m, x in worst.items() if x > MAX_FAIR_RATIO}
    note = " (that every method is scored by cost() itself is EW-03's test)"
    if off:
        return FAIL, ("lands >100x off the optimum on " + grid + ": "
                      + ", ".join(f"{m} {x:,.0f}x" for m, x in off.items()) + note)
    return PASS, (f"every classical method within 100x of the {grid} optimum: "
                  + ", ".join(f"{m} {x:,.1f}x" for m, x in worst.items()) + note)


def _gate_p1_2(rows):
    grid = FAIRNESS_GRID
    qaoa = [r for r in _powered(rows, "qaoa", grid, noise=False, hardware=False)
            if r["mean_gap"] is not None]
    warm = {r["depth"] for r in qaoa if r["warm_start"]}
    cold = {r["depth"] for r in qaoa if not r["warm_start"]}
    missing = [p for p in P1_DEPTHS if p not in warm]
    if missing:
        detail = (f"warm-started QAOA on {grid} with >= {MIN_SEEDS} seeds missing for "
                  f"p={','.join(map(str, missing))}")
        if cold:
            detail += f"; measured without warm start: p={','.join(map(str, sorted(cold)))}"
        return NO_DATA, detail
    best = min((r for r in qaoa if r["warm_start"]), key=lambda r: r["mean_gap"])
    return PASS, (f"measured at p=1..6 with warm starts; best: {_describe(best)}, "
                  f"mean gap {best['mean_gap']:.1%}. Report the result in PRD §4.3")


def _gate_p1_3(rows):
    grid = FAIRNESS_GRID
    best = _best_qaoa(rows, grid)
    if best is None:
        return NO_DATA, f"no noiseless QAOA configuration on {grid} with >= {MIN_SEEDS} seeds"
    if best["mean_wall_clock_seconds"] is None:
        return NO_DATA, f"best QAOA configuration ({_describe(best)}) has no wall-clock recorded"
    times, missing = {}, []
    for m in CLASSICAL_METHODS:
        timed = [r for r in _powered(rows, m, grid) if r["mean_wall_clock_seconds"] is not None]
        if timed:
            times[m] = min(timed, key=lambda r: r["mean_cost"])["mean_wall_clock_seconds"]
        else:
            missing.append(m)
    if missing:
        return NO_DATA, (f"no wall-clock with >= {MIN_SEEDS} seeds on {grid} for: "
                         + ", ".join(missing))
    listing = ", ".join(f"{m} {t:.3f}s" for m, t in times.items())
    return PASS, (f"simulator time, not a speed claim (NFR-04): {_describe(best)} "
                  f"{best['mean_wall_clock_seconds']:.3f}s; {listing}")


def _gate_p1_4(rows):
    return MANUAL, ("must be shown live in the dashboard's Live view (FR-15..18); "
                    "result files can't show that")


def _gate_p2_1(rows):
    grid = FAIRNESS_GRID
    best = _best_qaoa(rows, grid)
    if best is None:
        return NO_DATA, f"no best Phase 1 QAOA configuration on {grid} yet"
    noisy = [r for r in _powered(rows, "qaoa", grid, noise=True, hardware=False,
                                 depth=best["depth"], budget=best["budget"],
                                 warm_start=best["warm_start"], objective=best["objective"])
             if r["mean_gap"] is not None]
    if not noisy:
        return NO_DATA, f"no noisy run with >= {MIN_SEEDS} seeds matching {_describe(best)}"
    return PASS, (f"{_describe(best)}: noiseless gap {best['mean_gap']:.1%}, "
                  f"noisy gap {noisy[0]['mean_gap']:.1%}")


def _valid_split(split, n_buses):
    if not isinstance(split, list) or len(split) != n_buses:
        return False
    labels = set(split)
    return len(labels) == 2 and (labels == {-1, 1} or labels == {0, 1})


def _gate_p2_2(rows):
    grid = "case30"
    recs = [rec for r in rows if r["method"] == "qaoa" and r["grid"] == grid
            for rec in r["records"]]
    if not recs:
        return NO_DATA, f"no QAOA results on {grid}"
    from grid.loader import load_grid  # only needed here; runs a power flow
    n_buses = load_grid(grid)["n_buses"]
    bad = [rec["source"] or f"seed {rec['seed']}" for rec in recs
           if not _valid_split(rec["split"], n_buses)]
    if bad:
        return FAIL, f"{len(bad)} of {len(recs)} {grid} QAOA results have an invalid split: {', '.join(bad[:3])}"
    return PASS, (f"{len(recs)} {grid} QAOA results, all valid two-zone splits "
                  "(the correctness tests are KT-03's)")


def _gate_p2_3(rows, fair):
    grid = "case30"
    missing = [m for m in CLASSICAL_METHODS if not _powered(rows, m, grid)]
    if not _powered(rows, "qaoa", grid, noise=False):
        missing.append("qaoa (noiseless)")
    if not _powered(rows, "qaoa", grid, noise=True):
        missing.append("qaoa (noisy)")
    if missing:
        return NO_DATA, f"no {grid} results with >= {MIN_SEEDS} seeds for: {', '.join(missing)}"
    v = _verdict(rows, grid, fair)
    return MANUAL, f"data present; verdict on {grid}: {v['verdict']}. Update PRD §4.3"


def _gate_p2_4(rows):
    hw = [r for r in rows if r["method"] == "qaoa" and r["hardware"]]
    if not hw:
        return NO_DATA, "no hardware-measured QAOA results"
    return MANUAL, (f"{sum(r['n_seeds'] for r in hw)} hardware-measured QAOA results; compare "
                    "against the same simulator configuration and label it (FR-14, NFR-04)")


# -- PRD §3's definition of advantage ------------------------------------------

def _verdict(rows, grid, fair):
    qaoa = [r for r in _powered(rows, "qaoa", grid) if r["budget"] is not None]
    if not qaoa:
        return {"verdict": NOT_ENOUGH_DATA, "grid": grid,
                "reason": f"no QAOA configuration on {grid} with >= {MIN_SEEDS} seeds and a recorded budget"}

    edges, compared = [], []
    for q in qaoa:
        # CVaR spends extra shots during optimization. Do not claim an edge
        # against a baseline that only matches the final-sampling budget.
        # Use the greatest total budget across the configuration's seeds.
        comparison_budget = q["budget"]
        if q["objective"] == "cvar":
            optimizer_shots = [r["optimizer_shots"] for r in q["records"]]
            if any(shots is None for shots in optimizer_shots):
                continue
            comparison_budget += max(optimizer_shots)
        # PRD §3: compare against every classical baseline at an equal-or-higher
        # budget (QAOA at an equal-or-lower budget), each with >= MIN_SEEDS seeds.
        baselines = {}
        for m in CLASSICAL_METHODS:
            ok = [r for r in _powered(rows, m, grid)
                  if r["budget"] is not None and r["budget"] >= comparison_budget]
            if ok:
                baselines[m] = min(ok, key=lambda r: r["mean_cost"])
        if len(baselines) < len(CLASSICAL_METHODS):
            continue
        best_cls = min(baselines.values(), key=lambda r: r["mean_cost"])
        compared.append((q, best_cls))

        if q["mean_cost"] < best_cls["mean_cost"]:
            edges.append((ACCURACY_EDGE, q, best_cls))
        # Speed (PRD §3b) only from hardware time: simulator time can't support
        # a speed claim (PRD §5.2, Gate P1-3, NFR-04).
        walls = [b["mean_wall_clock_seconds"] for b in baselines.values()]
        if (q["hardware"] and q["mean_cost"] <= best_cls["mean_cost"]
                and q["mean_wall_clock_seconds"] is not None and None not in walls
                and q["mean_wall_clock_seconds"] <= SPEED_FACTOR * min(walls)):
            edges.append((SPEED_EDGE, q, best_cls))

    if not compared:
        return {"verdict": NOT_ENOUGH_DATA, "grid": grid,
                "reason": (f"not every classical method has >= {MIN_SEEDS} seeds on {grid} at a "
                           "recorded budget >= QAOA's total budget (including CVaR optimizer shots)")}
    # Report QAOA's best comparable configuration, not whichever was checked first.
    edges.sort(key=lambda e: (e[0] != ACCURACY_EDGE, e[1]["mean_cost"]))
    if not edges:
        q, b = min(compared, key=lambda c: c[0]["mean_cost"])
        return {"verdict": NO_ADVANTAGE, "grid": grid,
                "reason": (f"QAOA does not beat every classical baseline at equal budget, "
                           f"e.g. {_describe(q)} mean cost {q['mean_cost']:.2f} vs "
                           f"{_describe(b)} {b['mean_cost']:.2f}")}
    if not fair:
        kind, q, b = edges[0]
        return {"verdict": NO_ADVANTAGE, "grid": grid,
                "reason": (f"{_describe(q)} would be an {kind.split()[0]} edge over {_describe(b)}, "
                           "but Gate P1-1 (fair baselines) has not passed, so PRD §3 doesn't allow the claim")}
    kind, q, b = edges[0]
    return {"verdict": kind, "grid": grid,
            "reason": (f"{_describe(q)} mean cost {q['mean_cost']:.2f} vs best classical "
                       f"{_describe(b)} {b['mean_cost']:.2f}")}


def check_gates(records=None, results_dir=RESULTS_DIR) -> list[dict]:
    """Check every PRD §12 gate against a result set.

    `records` is a list of result dicts (as save_result writes them); if None,
    every results/*.json under `results_dir` is read. Returns one dict per
    gate: {"gate", "name", "status", "detail"}, with status one of PASS, FAIL,
    NO DATA (not enough results to decide) or MANUAL (can't be decided from
    result files alone).
    """
    rows = _as_rows(records, results_dir)
    p1_1 = _gate_p1_1(rows)
    fair = p1_1[0] == PASS
    gates = [
        ("P1-1", "fairness", p1_1),
        ("P1-2", "accuracy (depth sweep)", _gate_p1_2(rows)),
        ("P1-3", "speed (honest framing)", _gate_p1_3(rows)),
        ("P1-4", "visualization", _gate_p1_4(rows)),
        ("P2-1", "noise realism", _gate_p2_1(rows)),
        ("P2-2", "scale (case30)", _gate_p2_2(rows)),
        ("P2-3", "advantage re-asked at scale", _gate_p2_3(rows, fair)),
        ("P2-4", "hardware (stretch)", _gate_p2_4(rows)),
    ]
    return [{"gate": g, "name": n, "status": s, "detail": d} for g, n, (s, d) in gates]


def verdict(records=None, results_dir=RESULTS_DIR, grid="case14") -> dict:
    """PRD §3's advantage verdict for `grid`: {"verdict", "reason", "grid"}.

    "verdict" is one of NOT_ENOUGH_DATA, NO_ADVANTAGE, ACCURACY_EDGE, SPEED_EDGE.
    This is what the dashboard's verdict indicator (DS-04, FR-18) should call.
    """
    rows = _as_rows(records, results_dir)
    fair = _gate_p1_1(rows)[0] == PASS
    return _verdict(rows, grid, fair)


def print_gate_report(records=None, results_dir=RESULTS_DIR, grid="case14") -> list[dict]:
    """Print one pass/fail line per gate, then the verdict. Returns the gate list."""
    if records is None:
        records = load_results(results_dir)
        print(f"Gate check: {len(records)} result files in {results_dir}")
    else:
        print(f"Gate check: {len(records)} results")
    gates = check_gates(records)
    for g in gates:
        print(f"  [{g['status']:<7}] {g['gate']} {g['name']}: {g['detail']}")
    v = verdict(records, grid=grid)
    print(f"Verdict ({v['grid']}): {v['verdict']}: {v['reason']}")
    return gates


def main(argv=None):
    p = argparse.ArgumentParser(description="QuantumGrid benchmark utilities.")
    p.add_argument("--grid", default="case14", help="grid to benchmark, or to compute the verdict for")
    p.add_argument("--with-noise", action="store_true",
                   help="also run QAOA through the noise model and report both gaps")
    p.add_argument("--depth", type=int, default=1, help="QAOA layers")
    p.add_argument("--budget", type=int, default=1000)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    p.add_argument("--check-gates", action="store_true",
                   help="report which PRD §12 gates the saved results pass or fail, "
                        "instead of running a benchmark")
    p.add_argument("--results-dir", default=str(RESULTS_DIR),
                   help="directory of result JSON files, for --check-gates (default: results/)")
    args = p.parse_args(argv)

    if args.check_gates:
        return print_gate_report(results_dir=args.results_dir, grid=args.grid)

    df = run_benchmark(load_grid(args.grid), seeds=tuple(args.seeds), budget=args.budget,
                       qaoa_depth=args.depth, with_noise=args.with_noise)
    print(df.to_string(float_format=lambda x: f"{x:.4f}"))
    return df


if __name__ == "__main__":
    main()
