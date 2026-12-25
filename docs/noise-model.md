# Noise model

QUAN-38, QUAN-41 · PRD §7 FR-11, §8 NFR-06, Gate P2-1

A noisy run answers one question: how much worse does the split get if the final circuit is
sampled on an imperfect machine? The model is `_toy_noise_model()` in `quantum/qaoa.py`.

## What is simulated

| Error | Where | Size |
|---|---|---|
| Depolarizing | After every `rz`, `rx` and `h` gate | 0.1% × p |
| Depolarizing | After every `cx` gate | 1% × p |
| Readout | Each measured bit | 2% chance of flipping, either way |

p is the QAOA depth. The error **per gate** grows with p, on top of the extra gates a deeper
circuit already has, so this model is harsher on deep circuits than a real device would be.

## What is not simulated

- **Optimization is noiseless.** COBYLA always finds the angles with the exact simulator. Only
  the final sampling is noisy. On real hardware without that help, optimizing would be noisy too.
- Limited connections between qubits, and the extra gates they force.
- Crosstalk, drift, and qubits losing their state while idle.

Treat the noisy number as a check on sensitivity, not a prediction for any device. For that,
see [hardware-run.md](hardware-run.md).

## Running it

```bash
python scripts/run_experiment.py --grid case30 --all --depths 1-6 --seeds 0-4 --with-noise   # saves results
python baselines/benchmark.py --with-noise                                     # prints a table
```

`run_experiment.py --with-noise` runs each QAOA step twice, noiseless then noisy, with the same
seed, depth and budget. Each run is its own file, marked `"noise": true` or `false`, so the gate
checker and dashboard can pair them. It works on case14 and case30.

`benchmark.py --with-noise` only prints, and only works on case14, because it needs the exact
optimum. In the dashboard, tick "Include noisy QAOA in depth sweep".

The gap is computed the same way for both: `(cost - exact) / |exact|`, scored by `cost()`.

## Space the seeds on case14

The noisy simulator gives shot number `i` the seed `seed + i`. So two case14 runs with seeds 0 and 1
reuse many of the same shots, so they aren't independent and their average can mislead. Until
`quantum/qaoa.py` spreads the seed, keep noisy case14 seeds further apart than the budget, for example
`--seeds 100000,200000,300000,400000,500000`. case30 isn't affected: it draws a new random seed for
every block. PRD §4.3 has the evidence.

## Why a noisy run can look better

It sometimes does, and it doesn't mean noise helps. The reported cost is the **best** split out
of all the shots, and noise spreads the shots over more splits. That makes the search a little
more like random guessing, which is already strong on case14. Compare averages over many seeds,
never one run.
