# Scaling QAOA to case30

QUAN-39, QUAN-40, QUAN-41 · PRD §7 FR-12, Gates P2-2 and P2-3

**Result: QAOA runs on case30 and gives valid splits, but it has no advantage there.** Two
classical methods beat it clearly. The quantum circuit does better than coin flips, but not by
nearly enough to catch them.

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
Times are **simulator** time with five runs sharing one laptop, so read them as rough sizes.

| Method | Mean cost | Std. dev. | Mean time |
|---|---:|---:|---:|
| Spectral (balance-aware) | **30.98** | 0.00 | <0.01 s |
| Kernighan-Lin (balance-aware) | 45.13 | 19.89 | <0.01 s |
| Random search | 98.92 | 12.03 | 0.26 s |
| Simulated annealing | 109.38 | 18.59 | 0.03 s |

| QAOA depth | Noiseless cost | Std. dev. | Time | Noisy cost | Std. dev. | Time |
|---|---:|---:|---:|---:|---:|---:|
| p=1 | **66.42** | 20.14 | 1.43 s | 74.90 | 22.02 | 2.77 s |
| p=2 | 70.38 | 17.28 | 3.29 s | 73.82 | 17.60 | 4.89 s |
| p=3 | 68.57 | 20.16 | 4.12 s | 69.74 | 20.10 | 6.18 s |
| p=4 | 70.66 | 20.40 | 4.94 s | 74.64 | 19.74 | 7.92 s |
| p=5 | 73.08 | 21.43 | 6.33 s | 74.43 | 19.05 | 9.75 s |
| p=6 | 69.23 | 14.57 | 6.86 s | **67.94** | 16.12 | 10.87 s |

**Verdict from `--check-gates --grid case30`: `no advantage found`.** Going deeper doesn't help.
Noise makes the shallow circuits worse (by 8.5 at p=1 and 3.4 at p=2) and has no clear effect deeper.

## Why QAOA beats random search here, and why that isn't an advantage

QAOA's 66–73 is well below random search's 99. But the two don't search the same way: QAOA
improves the split block by block, while random search guesses all 30 buses at once.

To separate the two effects, we kept the block search and replaced the quantum samples with
uniform random bits:

| Block search using | Mean cost | Std. dev. |
|---|---:|---:|
| QAOA samples, best noiseless depth (p=1) | 66.42 | 20.14 |
| **Coin flips** | **75.30** | 16.72 |

**Most of the improvement over random search comes from the block search, but the circuit adds some.**
We checked p=1 again on 20 new seeds (1000–1019), chosen before the run: 68.97 for QAOA against 79.16
for coin flips. The paired difference is −10.2, with a 95% bootstrap interval of −16.8 to −4.4. That is
still more than twice spectral's 30.98.

Two limits on that result. With 333 shots for only 1,024 possible block answers, guessing already covers
much of the space, so this is an easy test. And the shot budget doesn't count the optimizer's own
circuit evaluations, up to 100 per block, which coin flips don't need.

Before 2026-12-25 QAOA's angles were badly scaled and the circuit did no better than coin flips here
(PRD §4.3).

## Reproducing it

```bash
python scripts/run_experiment.py --grid case30 --all --depths 1-6 --seeds 0-19 --budget 2000 --with-noise
python baselines/benchmark.py --check-gates --grid case30
```

It took a few minutes with five processes. The coin-flip control:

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
