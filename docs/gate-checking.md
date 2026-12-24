# Gate checking (`--check-gates`)

LC-01 / QUAN-42 · PRD §3, §7 FR-13, §12

`baselines/benchmark.py` holds the project's **one** implementation of PRD §3's
definition of advantage and of the PRD §12 gates. Anything that says whether QAOA has an
advantage, including the dashboard's verdict indicator (DS-04, FR-18), must call these
functions instead of re-deriving the rules.

## Running it

```bash
python baselines/benchmark.py --check-gates                      # reads results/*.json
python baselines/benchmark.py --check-gates --results-dir some/dir
python baselines/benchmark.py --check-gates --grid case30        # verdict for case30
```

It prints one line per gate, then the verdict:

```
  [FAIL   ] P1-1 fairness: lands >100x off the optimum on case14: spectral 500x, ...
  [NO DATA] P1-2 accuracy (depth sweep): warm-started QAOA on case14 with >= 5 seeds missing for p=1,...
  ...
Verdict (case14): not enough data yet: ...
```

## Calling it from code

```python
from baselines.benchmark import check_gates, verdict

check_gates()                 # list of {"gate", "name", "status", "detail"}
verdict()                     # {"verdict", "reason", "grid"}
check_gates(records=[...])    # or pass result dicts directly (the shape save_result writes)
```

`verdict()["verdict"]` is always one of `not enough data yet`, `no advantage found`,
`accuracy edge found` or `speed edge found` (the constants `NOT_ENOUGH_DATA`,
`NO_ADVANTAGE`, `ACCURACY_EDGE`, `SPEED_EDGE`).

## Statuses

| Status | Meaning |
|---|---|
| `PASS` | The result files meet the gate's condition. |
| `FAIL` | The result files show the condition is not met. |
| `NO DATA` | Not enough results to decide (for example fewer than 5 seeds, or a needed field isn't recorded). Never treated as a pass. |
| `MANUAL` | Can't be decided from result files at all (P1-4 live demo, P2-3 PRD update, P2-4 hardware comparison). |

## How results are read

- Every `results/*.json` file with a `method` and `cost` is read. Older field names are
  accepted (`gap` for `gap_to_optimal`, `time_s` for `wall_clock_seconds`). Files that
  predate `noise`, `warm_start` or `hardware` count as `false` (PRD §9.2).
- Results are grouped by configuration: method, grid, depth, budget, noise, warm start,
  hardware. If one seed was run more than once, only the newest file counts (by its
  `timestamp`, or the timestamp in its filename).
- A configuration needs **at least 5 seeds** (PRD §3) before it counts toward any accuracy
  or speed decision.

### Producing depth-sweep records (QUAN-32)

Run the experiment CLI to save one gate-compatible JSON record per method, depth
and seed as each step completes:

```bash
python scripts/run_experiment.py --grid case14 --all --depths 1-6 --seeds 0-4 --budget 2000
python scripts/run_experiment.py --grid case14 --method qaoa --depths 1-6 --seeds 0-4 --budget 2000 --warm-start
python baselines/benchmark.py --check-gates
```

The first command runs classical baselines and cold-start QAOA; the second adds
the warm-start QAOA records. `--warm-start` uses a separate INTERP chain for each
seed, with consecutive depths starting at p=1. The p=1 run is randomly initialized
but is labelled `warm_start: true` as the first step of the warm-start sweep;
subsequent depths reuse interpolated optimized angles. Classical records and cold
QAOA records have `warm_start: false`. Warm starts are not supported by the
sequential case30 solver.

The aggregate records produced by `quantum/sweep.py` alone are still not individual
gate-checker inputs. Use the experiment CLI above for P1-2 and P1-3 measurements.

## The gates

| Gate | What is checked |
|---|---|
| P1-1 fairness | On case14, every classical method's mean cost is within 100x of the exact optimum. Whether each method is actually scored through `cost()` is EW-03's regression test, not this check. |
| P1-2 accuracy | Warm-started (`warm_start: true`), noiseless QAOA on case14 has at least 5 seeds at every depth p=1..6. A pass means it was measured. The result goes into PRD §4.3. |
| P1-3 speed | The best noiseless QAOA configuration on case14 and every classical method have wall-clock times (5+ seeds). Always labelled simulator time, never a speed claim (NFR-04). |
| P1-4 visualization | `MANUAL`: has to be shown live in the dashboard. |
| P2-1 noise | A noisy run (5+ seeds) exists at the same depth, budget and warm-start setting as the best noiseless P1 configuration. Both gaps are shown. |
| P2-2 scale | Every case30 QAOA result has a valid two-zone split (right length, both zones used). The correctness tests themselves are KT-03's. |
| P2-3 at scale | Once case30 has 5+ seeds for every classical method and for noiseless and noisy QAOA: `MANUAL`, with the case30 verdict, as a prompt to update PRD §4.3. |
| P2-4 hardware | `MANUAL` once any `hardware: true` QAOA result exists. |

## The verdict (PRD §3)

- **Accuracy edge**: a QAOA configuration (5+ seeds) has a lower mean cost than every
  classical method's best configuration (5+ seeds) run at an equal or higher budget.
- **Speed edge**: an equal or lower mean cost at no more than half the wall-clock of every
  classical method, under the same conditions. **Only hardware-measured QAOA results**
  (`hardware: true`) can give a speed edge, because simulator time can't support a speed
  claim (PRD §5.2, Gate P1-3).
- **Either edge is reported as `no advantage found` while Gate P1-1 hasn't passed**, with
  the reason saying so. PRD §3 doesn't allow an advantage claim against unfair baselines.
- **`not enough data yet`** whenever QAOA or any classical method lacks 5 seeds at a
  recorded budget (NFR-08).

## Fields the checker needs

Older result files may omit these fields. The checker handles missing metrics and
never guesses. The experiment CLI now supplies the Phase 1 fields listed below.

| Field | Needed by | Written today? |
|---|---|---|
| `budget` on classical results | verdict (equal-budget rule) | Yes, through the experiment CLI |
| `wall_clock_seconds` | P1-3, speed edge | Yes, through the experiment CLI |
| `noise` | P2-1 | Yes, the experiment CLI runs noiselessly |
| `warm_start` | P1-2 | Yes, through the experiment CLI (`--warm-start` for QAOA) |
| `hardware` | P2-4, speed edge | No (defaults to `false`; comes with FR-14) |
| `timestamp` | picking the newest re-run | Yes, through the experiment CLI; otherwise taken from the filename |
