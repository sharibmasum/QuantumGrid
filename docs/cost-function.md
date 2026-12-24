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
