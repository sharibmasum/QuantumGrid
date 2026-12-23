# QAOA optimization objectives

QUAN-31 / OI-03 · PRD FR-10

## CVaR

The default objective (`mean`) evaluates the exact expected energy of the
cost Hamiltonian using a noiseless Qiskit `StatevectorEstimator`. CVaR is an
alternative objective for the same COBYLA parameter optimization loop.

For every candidate set of angles, the CVaR path binds and measures the circuit,
decodes each sampled bitstring into bus order, and scores it using
`baselines.cost.cost()`. It sorts the costs and averages the lowest
`ceil(alpha * shots)` outcomes, weighted by their measurement counts (including
only the needed occurrences of the boundary outcome).

This is the **lowest-cost** tail, not the highest-cost tail, since QuantumGrid
minimizes cost. The reference is Barkoutsos et al.,
[Improving Variational Quantum Optimization using CVaR](https://doi.org/10.22331/q-2020-04-20-256),
*Quantum* 4, 256 (2020). The paper motivates CVaR as an alternative for improving
convergence, not a guarantee of faster execution or better splits on our grids.

### Configuration

- `CVAR_ALPHA = 0.25`: the best quarter of sampled costs.
- `CVAR_SHOTS_PER_ITERATION = 1000`: 250 of those shots contribute to CVaR.
- The original `budget` is still the final sampling budget, separate from
  optimizer shots. COBYLA can make up to 100 objective evaluations per
  sub-problem. CVaR may therefore use up to 100,000 additional shots per
  sub-problem, depending on convergence.
- Both objectives optimize noiselessly, even with `noisy=True`. The existing
  noise model applies only to final sampling.
- The sampler and starting angles use the run seed. Case30's sequential
  solver uses seeded sub-problems; CVaR scores their full splits with all
  buses outside the current block frozen.

### Running and interpreting results

```bash
python scripts/run_experiment.py --method qaoa --objective cvar --depth 1 --budget 1000 --seed 0
python scripts/run_experiment.py --method qaoa --objective mean --depth 1 --budget 1000 --seed 0
python scripts/run_experiment.py --method qaoa --objective cvar --depths 1-6 --seeds 0-4
```

The Python API is `qaoa_split(problem, depth=1, budget=1000, seed=0, objective="cvar")`.
Results retain the same final-split scoring and add the following fields:

| Field | Meaning |
|---|---|
| `objective` | `mean` or `cvar` |
| `cvar_alpha` | 0.25 for CVaR, otherwise null |
| `optimizer_shots_per_iteration` | 1000 for CVaR, otherwise 0 |
| `optimizer_shots` | Actual additional shots across all COBYLA evaluations and sub-problems |
| `optimal_energy` | Optimized objective value, not necessarily the cost of the selected final split |

The result's `cost` and gap are always calculated from the actual returned
split using the shared cost function. Comparing equal final sampling budgets
does not mean equal total shot budgets; the gate checker accounts for CVaR's
additional shots. See [gate checking](gate-checking.md).

The existing warm-start depth sweep in `quantum/sweep.py` continues to use
the mean objective. The CLI experiment sweep above selects CVaR per run.
No claim about a depth crossover or an advantage is made without measurements.
