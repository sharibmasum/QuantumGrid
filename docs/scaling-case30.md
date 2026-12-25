# Scaling QAOA to case30

QUAN-39, QUAN-40, QUAN-41 · PRD §7 FR-12, Gates P2-2 and P2-3

**Result: QAOA runs on case30 and gives valid splits, but it has no advantage there.** Two
classical methods beat it clearly, and swapping its quantum samples for coin flips gives the
same cost.

## How it runs

One qubit per bus would need a 30-qubit statevector, about 16 GB. So above 20 buses,
`qaoa_split()` hands over to `qaoa_split_sequential()`:

1. Start from a random split.
2. Cut the grid into 3 connected blocks of 10 buses.
3. For each block, freeze all the other buses and run ordinary QAOA on the 10 in the block.
4. Keep the best sampled answer, but only if it lowers the cost of the **whole** grid.
5. Do it all twice, with new blocks the second time.

That is 6 small circuits. The shot budget is the total: 2,000 shots means 333 per circuit.
A tensor-network simulator was not used, because the balance term links almost every pair of
buses, which is the worst case for that method.

## What broke going from 14 to 30 buses

- **No exact optimum.** Brute force is out of reach, so case30 results have a cost but no gap.
- **No single QAOA answer.** Each circuit only sees a third of the grid, so depth `p` doesn't
  mean the same thing as on case14.
- **No warm starts.** Blocks change on every pass, so there are no earlier angles to reuse.

## The comparison (Gate P2-3)

case30, budget 2,000 for every method, seeds 0–19, run 2026-12-25. Lower cost is better.
Times are **simulator** time with four runs sharing one laptop, so read them as rough sizes.

| Method | Mean cost | Std. dev. | Mean time |
|---|---:|---:|---:|
| Spectral (balance-aware) | **30.98** | 0.00 | <0.01 s |
| Kernighan-Lin (balance-aware) | 45.13 | 19.89 | <0.01 s |
| Random search | 98.92 | 12.03 | 0.44 s |
| Simulated annealing | 109.38 | 18.59 | 0.03 s |

| QAOA depth | Noiseless cost | Std. dev. | Time | Noisy cost | Std. dev. | Time |
|---|---:|---:|---:|---:|---:|---:|
| p=1 | 76.17 | 22.35 | 0.85 s | 72.71 | 19.71 | 2.18 s |
| p=2 | **72.16** | 19.48 | 2.53 s | 73.22 | 18.79 | 4.57 s |
| p=3 | 74.58 | 17.07 | 4.14 s | **71.15** | 15.39 | 9.49 s |
| p=4 | 80.02 | 16.12 | 4.38 s | 74.65 | 20.37 | 7.22 s |
| p=5 | 74.28 | 20.03 | 7.78 s | 72.80 | 18.55 | 11.65 s |
| p=6 | 79.33 | 19.07 | 11.01 s | 71.45 | 25.27 | 18.38 s |

**Verdict from `--check-gates --grid case30`: `no advantage found`.** Going deeper doesn't help.
Noise makes no clear difference either; [noise-model.md](noise-model.md) explains why a noisy
run can look slightly better.

## Why QAOA beats random search here, and why that isn't an advantage

QAOA's 72–80 is well below random search's 99. But the two don't search the same way: QAOA
improves the split block by block, while random search guesses all 30 buses at once.

To separate the two effects, we kept the block search and replaced the quantum samples with
uniform random bits:

| Block search using | Mean cost | Std. dev. |
|---|---:|---:|
| QAOA samples, best noiseless depth (p=2) | 72.16 | 19.48 |
| **Coin flips** | **75.30** | 16.72 |

The paired difference is −3.1, with a 95% bootstrap interval of −11.1 to +4.3. The interval
includes zero at every other depth too, with and without noise. **The improvement over random
search comes from the block search, not from the quantum circuit.** With 333 shots for only
1,024 possible block answers, guessing already covers much of the space.

This is about QAOA as we run it today. Its angles start far too large for our cost values, so the
optimizer barely improves on random sampling (PRD §4.3). A well-tuned circuit might do better.

## Reproducing it

```bash
python scripts/run_experiment.py --grid case30 --all --depths 1-6 --seeds 0-19 --budget 2000 --with-noise
python baselines/benchmark.py --check-gates --grid case30
```

It took about 7 minutes with four processes, five seeds each. The coin-flip control:

```python
import collections
import numpy as np
import quantum.qaoa as qaoa
from grid.loader import load_grid

def coin_flips(op, depth, shots, seed, noisy, initial_params=None):
    bits = np.random.default_rng(seed).integers(0, 2, (shots, op.num_qubits))
    return dict(collections.Counter("".join(map(str, row)) for row in bits)), 0.0, []

qaoa._run_qaoa = coin_flips
problem = load_grid("case30")
print(np.mean([qaoa.qaoa_split(problem, 1, 2000, seed)["cost"] for seed in range(20)]))
```
