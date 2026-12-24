# Cost function

`cost(problem, split)` in `baselines/cost.py` is the only function allowed to score a
split: the weight of the lines cut, plus `lam` times the squared load imbalance between
the two zones. The full contract is in [PRD §9.1](PRD.md).

## How fairness is enforced

Every method in the comparison table must be scored by `cost()` itself (PRD §8 NFR-01).
[`tests/test_fairness.py`](../tests/test_fairness.py) checks this on case14 for the four
classical heuristics and for QAOA, both noiseless and noisy:

- **The reported number is right.** Each method's reported cost must equal a separate
  `cost()` call on the split it returned. The same check runs on the table that
  `run_benchmark()` produces.
- **The search used `cost()`.** The returned split must be one the method's own search
  passed to `cost()`. The extra call `heuristic_split()` makes to fill in the reported
  cost doesn't count, because it happens whatever the search does.

The file also contains break-tests, which swap in a min-cut-only score or a search that
skips `cost()` and confirm that the checks fail.

**Adding a method to the table?** Add it to `TABLE_METHODS` in that file. The table check
fails until `TABLE_METHODS` matches the rows `run_benchmark()` returns.

## What "balance-aware" means on case30

case14 has an exact optimum to measure a gap against. case30 doesn't, because the
brute-force solver stops at 20 buses. So
[`tests/test_case_30.py`](../tests/test_case_30.py) defines "balance-aware" for spectral
and Kernighan-Lin without a gap, on seeds 0–4 at a budget of 2,000:

- **`balance_pass()` helps.** Compared with the split the method hands to
  `balance_pass()`, the final split never has a higher `cost()`, and its load-imbalance
  part is strictly smaller.
- **The result is competitive.** On each seed, the final `cost()` is at most twice the
  better of random and annealing.

The imbalance part is `cost()` minus the cut weight, and the cut weight is `cost()` with
`lam` set to 0. The test has no copy of the formula.

These checks show that the two methods balance the load on case30. They don't show how
close either one is to the best possible split.

Spectral's starting split is already partly balanced, because its sweep picks the
cheapest threshold under `cost()`. Its imbalance therefore shrinks less in
`balance_pass()` than Kernighan-Lin's does.
