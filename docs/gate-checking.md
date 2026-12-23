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
  Files without an `objective` count as `mean`, the original QAOA objective.
- Results are grouped by configuration: method, grid, depth, budget, noise, warm start,
  hardware, objective (`mean` or `cvar`). Mean and CVaR runs never share a
  configuration. If one seed was run more than once, only the newest file counts (by its
  `timestamp`, or the timestamp in its filename).
- A configuration needs **at least 5 seeds** (PRD §3) before it counts toward any accuracy
  or speed decision.

## The gates

| Gate | What is checked |
|---|---|
| P1-1 fairness | On case14, every classical method's mean cost is within 100x of the exact optimum. Whether each method is actually scored through `cost()` is EW-03's regression test, not this check. |
| P1-2 accuracy | Warm-started (`warm_start: true`), noiseless QAOA on case14 has at least 5 seeds at every depth p=1..6. A pass means it was measured. The result goes into PRD §4.3. |
| P1-3 speed | The best noiseless QAOA configuration on case14 and every classical method have wall-clock times (5+ seeds). Always labelled simulator time, never a speed claim (NFR-04). |
| P1-4 visualization | `MANUAL`: has to be shown live in the dashboard. |
| P2-1 noise | A noisy run (5+ seeds) exists at the same depth, budget, objective and warm-start setting as the best noiseless P1 configuration. Both gaps are shown. |
| P2-2 scale | Every case30 QAOA result has a valid two-zone split (right length, both zones used). The correctness tests themselves are KT-03's. |
| P2-3 at scale | Once case30 has 5+ seeds for every classical method and for noiseless and noisy QAOA: `MANUAL`, with the case30 verdict, as a prompt to update PRD §4.3. |
| P2-4 hardware | `MANUAL` once any `hardware: true` QAOA result exists. |

## The verdict (PRD §3)

- **Accuracy edge**: a QAOA configuration (5+ seeds) has a lower mean cost than every
  classical method's best configuration (5+ seeds) run at an equal or higher budget.
- For CVaR, the budget comparison includes the extra optimizer shots:
  `budget + max(optimizer_shots across the configuration's seeds)`.
  A CVaR configuration missing its optimizer shot count cannot establish a
  budget-matched advantage. The original mean-energy budget convention is unchanged.
- **Speed edge**: an equal or lower mean cost at no more than half the wall-clock of every
  classical method, under the same conditions. **Only hardware-measured QAOA results**
  (`hardware: true`) can give a speed edge, because simulator time can't support a speed
  claim (PRD §5.2, Gate P1-3).
- **Either edge is reported as `no advantage found` while Gate P1-1 hasn't passed**, with
  the reason saying so. PRD §3 doesn't allow an advantage claim against unfair baselines.
- **`not enough data yet`** whenever QAOA or any classical method lacks 5 seeds at a
  recorded budget (NFR-08).

## Fields the checker needs that current result files don't record

These are why most gates read `NO DATA` today. The checker handles them as missing and
never guesses.

| Field | Needed by | Written today? |
|---|---|---|
| `budget` on classical results | verdict (equal-budget rule) | No. Only QAOA results record it. |
| `wall_clock_seconds` | P1-3, speed edge | No |
| `noise` | P2-1 | No (defaults to `false`) |
| `warm_start` | P1-2 | No (defaults to `false`; comes with OI-02) |
| `hardware` | P2-4, speed edge | No (defaults to `false`; comes with FR-14) |
| `timestamp` | picking the newest re-run | Taken from the filename |
