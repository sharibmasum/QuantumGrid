# QAOA depth and warm-start sweep

QUAN-32 / OI-04 · PRD §5.1, FR-09, Gates P1-2 and P1-3

## Result (24 December 2026)

**The warm-started case14 sweep does not reproduce the hypothesized p=4–6 crossover over all four classical baselines.** The cold-start sweep does show a narrow local crossover at p=6: its mean cost is 140.54 versus 141.21 for random search, the strongest classical baseline in this experiment. This is a single-grid, noiseless simulator result across five seeds, not a reproduction of the literature's average-case MaxCut experiment or a general quantum-advantage claim.

## How the sweep works

`quantum/sweep.py:run_sweep()` takes a problem supplied by the caller, computes the exact optimum with `exact_best()`, and iterates through the Cartesian product of depths, budgets and seeds. Every step calls `qaoa_split()` and records the returned split's cost, relative gap to the exact optimum and elapsed simulator time. `plot_convergence()` plots mean gap against depth for each budget.

- **Cold start:** each depth independently initializes its QAOA angles from the run seed.
- **Warm start (INTERP):** the first depth is initialized randomly. At subsequent depths, `_interpolate_angles()` expands the previous optimized parameter vector using the INTERP strategy from [Zhou et al., *Quantum Approximate Optimization Algorithm: Performance, Mechanism, and Implementation on Near-Term Devices*, Appendix B.1](https://arxiv.org/abs/1812.01041). The previous depth's optimized beta and gamma vectors are interpolated independently, preserving their endpoints and inserting intermediate weighted values. The resulting vector initializes COBYLA at the next depth. In `run_sweep()` the chains are independent for each budget and seed.

Both strategies use the same mean-energy optimizer and final sampling procedure and are scored using the shared `baselines/cost.py:cost()` objective. The angle initialization is the only intended algorithmic difference between the two sweeps.

### Persistence and the gate checker

`run_sweep()` returns a DataFrame and writes one aggregate PRD §9.3 JSON record to `results/` with `sweep_over`, `values`, `warm_start` and `results`. It is useful for plotting but is not an individual gate-compatible record: `baselines/benchmark.py:load_results()` requires both `method` and `cost` at the top level.

For Gate P1-2, QUAN-32 adds `--warm-start` to `scripts/run_experiment.py`. Its `plan_steps()` runs classical methods first, once per seed, then QAOA depth by depth. The CLI reuses `_interpolate_angles()` and retains each seed's optimized parameters independently (budget and grid are fixed for each invocation). `run_and_save_method()` writes a separate JSON file for each completed step via `app/plots.py:save_result()`. Each file includes method, grid, seed, budget, depth for QAOA, noise, warm-start strategy, cost, gap, timestamp and wall-clock time. QAOA records also retain optimized parameters. Completed steps remain saved if a later run is interrupted.

The warm-start CLI requires consecutive depths beginning at p=1 and supports monolithic QAOA (case14), not the sequential case30 solver. `warm_start: true` labels the whole warm-start strategy, including its random-initialized p=1 anchor; the p=1 cold and warm runs should therefore agree for matching seeds. Classical records always have `warm_start: false`. The gate checker can distinguish the two QAOA strategies without changing its existing rules. See [gate checking](gate-checking.md).

## Reproducing the run

Source: the 80 individual JSON records generated on 2026-12-24 on the QUAN-32 branch, based on main commit `40a8f88`. The run used Python 3.12.3 under WSL, the repository's pinned dependencies, the original mean-energy optimizer (not CVaR), and noiseless simulation (not hardware). Numba was unavailable during the run.

| Setting | Value |
|---|---|
| Grid | IEEE case14 |
| Exact optimum | 134.04369424043762 |
| Seeds | 0, 1, 2, 3, 4 |
| Budget | 2,000 final QAOA shots / classical budget units per run |
| QAOA depths | p=1, 2, 3, 4, 5, 6 |
| Warm start | Off and on; five independent chains for the latter |
| Noise / hardware | Off / false for all records |
| Classical methods | Random, spectral, Kernighan–Lin, simulated annealing |
| Cold QAOA + classical run timestamps (UTC) | 2026-12-24 19:12:04–19:14:14 |
| Warm QAOA run timestamps (UTC) | 2026-12-24 20:21:46–20:23:31 |

Run from the repository root with the project environment activated. Time a single cold QAOA run before the main experiment:

```bash
time python scripts/run_experiment.py --grid case14 --method qaoa --depth 1 --budget 2000 --seed 0
```

The preliminary run took 63.791 seconds of total command wall-clock time; its individual JSON reported 1.394 seconds in the solver call. The command includes imports, power-flow/grid preparation, exact-optimum calculation and file I/O, which are outside the recorded solver-call timer. The preliminary result was not included in the 80-record comparison.

Start the main comparison with no JSON files directly under `results/`. Preserve previous runs in a separate subdirectory (the gate checker only scans top-level `*.json`):

```bash
archive="results/archive-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$archive"
mv results/*.json "$archive/"
```

If starting with an already empty results directory, skip the archive step. Run the following two commands without clearing results between them:

```bash
time python scripts/run_experiment.py --grid case14 --all --depths 1-6 --seeds 0-4 --budget 2000
time python scripts/run_experiment.py --grid case14 --method qaoa --depths 1-6 --seeds 0-4 --budget 2000 --warm-start
python baselines/benchmark.py --check-gates
```

The first command writes 20 classical and 30 cold QAOA records; the second writes 30 warm QAOA records. The classical methods are not depth-dependent, so they are measured only once per seed and their reference gaps apply to all depths. The measured warm-sweep command took 165.999 seconds in total, including setup and saving.

## Accuracy results

Gap is `(cost - exact_cost) / abs(exact_cost)`; smaller is better. Each cell below is the mean gap in percent ± **sample** standard deviation in percentage points (n=5, seeds 0–4, case14, 2,000 budget, noiseless simulation, mean-energy QAOA). The QAOA columns identify the initialization strategy; the classical columns have no depth or warm-start setting and repeat the same fixed reference results.

| Depth p | Cold QAOA | Warm QAOA | Random | Spectral | Kernighan–Lin | Annealing |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10.29 ± 10.10 | 10.29 ± 10.10 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |
| 2 | 12.37 ± 2.85 | 17.12 ± 19.60 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |
| 3 | 6.50 ± 10.15 | 18.79 ± 18.15 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |
| 4 | 19.53 ± 11.13 | 11.22 ± 10.29 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |
| 5 | 16.22 ± 13.49 | 18.63 ± 8.74 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |
| 6 | **4.85 ± 6.92** | 13.80 ± 2.50 | 5.35 ± 7.32 | 23.16 ± 0.00 | 52.99 ± 52.13 | 46.10 ± 20.36 |

The cold p=6 configuration has a 0.50 percentage-point lower mean gap than random search, equivalent to a 0.48% lower mean cost. The warm strategy improves on cold initialization at p=4, but not at p=2, 3, 5 or 6 on mean gap. Its best overall mean gap is at the random p=1 anchor (10.29%); among genuinely interpolated depths (p=2–6), the best is p=4 (11.22%). At p=6 the warm mean gap is 8.95 percentage points higher than cold, although its standard deviation is smaller. All five paired seeds had the same outcome at the p=1 anchor, and all five had worse cost with warm initialization at p=6.

The project's narrow numerical criterion (PRD §3) is met by the cold p=6 configuration, but five seeds on one grid and the observed dispersion do not establish statistical significance, a monotonic depth trend, or a generally reproducible advantage. PRD §5.1's cited [*Missing Puzzle Pieces in the Performance Landscape of QAOA*](https://quantum-journal.org/papers/q-2025-10-22-1892/) concerns average-case fixed-angle QAOA versus Goemans–Williamson on random regular MaxCut graphs in the large-graph regime. Our cost includes a load-balance penalty, uses a single case14 instance and compares different classical methods; it is a local test of the crossover hypothesis, not a direct replication of that study.

## Timing results and gates

Mean solver-call wall-clock time in seconds (same case14 run, five seeds per configuration, budget 2,000, noise off). QAOA times are **simulator times** only, not hardware timings or evidence of a speed advantage.

| Depth p | Cold QAOA (s) | Warm QAOA (s) |
|---:|---:|---:|
| 1 | 2.342 | 1.219 |
| 2 | 1.738 | 1.256 |
| 3 | 2.844 | 2.200 |
| 4 | 5.466 | 3.691 |
| 5 | 5.112 | 5.229 |
| 6 | 7.163 | 6.849 |

Classical mean wall-clock times under the same configuration (no depth or warm start): random 0.143 s, spectral 0.005 s, Kernighan–Lin 0.001 s, annealing 0.020 s. The best QAOA configuration according to the gate checker's mean gap criterion is cold p=6; the best warm configuration is p=1, whose time is also reported above so the warm-sweep result is not conflated with the overall best.

Gate checker output from the 80 saved records (verified using the real `--check-gates` entry point on Windows with import-only stubs for the unavailable grid and QAOA simulation dependencies; neither stub was invoked, and no result data was synthesized). The normal WSL command above reproduces this check without stubs:

| Gate | Status | Result |
|---|---|---|
| P1-1 fairness | PASS | All classical mean costs within 100x of the exact optimum. |
| P1-2 accuracy | PASS | Five warm-start seeds at every p=1–6; best warm strategy depth p=1, mean gap 10.3%. |
| P1-3 speed | PASS | Best overall QAOA: cold p=6, mean simulator time 7.163 s; all classical times present. |

Verdict (case14): `accuracy edge found`, cold QAOA p=6, budget 2,000, five seeds, mean cost 140.54 vs random search at the same budget and seeds, mean cost 141.21. This is the checker's single-instance numerical verdict, subject to the limitations above. P1-2 passing means the required warm sweep was measured, not that warm-starting produced an advantage. P1-4 remains manual; Phase 2 is not evaluated by this noiseless case14-only run.

To regenerate the statistics from the JSON records, using the same configuration grouping and seed deduplication as the checker:

```bash
python - <<'PY'
from statistics import stdev
from baselines.benchmark import load_results, summarize_results

for row in summarize_results(load_results()):
    if row['grid'] != 'case14' or row['budget'] != 2000 or row['noise'] or row['hardware']:
        continue
    records = row['records']
    assert sorted(r['seed'] for r in records) == list(range(5))
    sd = stdev(r['gap'] for r in records)
    print(f"{row['method']:14} p={str(row['depth']):4} warm={str(row['warm_start']):5} "
          f"gap={100*row['mean_gap']:.2f} +/- {100*sd:.2f} pp "
          f"cost={row['mean_cost']:.2f} time={row['mean_wall_clock_seconds']:.3f}s")
PY
```

## QUAN-46 handoff

Use this run to update PRD §4.3: P1-1, P1-2 and P1-3 pass; the warm-start crossover does not reproduce against the strongest classical baseline, while cold p=6 produces a small local accuracy edge by the existing checker. Preserve the single-instance, simulator-only and five-seed qualifications. No speed claim is supported, and CVaR, noisy execution and case30 are separate experiments.
