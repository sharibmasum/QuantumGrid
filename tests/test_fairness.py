"""EW-03 / QUAN-27: every method in the comparison table is scored by cost().

If one method were scored by anything other than baselines.cost.cost(), every
number in the table would be meaningless (PRD NFR-01). Two checks per method:

1. The reported cost equals an independent cost() call on the returned split.
2. The method's own search scored that split with cost(). heuristic_split()
   always calls cost() once more to fill in the reported number, so that last
   call is left out: counting it would make this check pass for any search.

The break-tests at the bottom swap in broken scoring and show each check fails.
"""
import pytest

from baselines import benchmark, heuristics
from baselines.cost import cost
from baselines.heuristics import METHODS, heuristic_split
from grid.loader import load_grid
from quantum import qaoa
from quantum.qaoa import qaoa_split

BUDGET = 100
SEED = 0
TABLE_METHODS = (*METHODS, "qaoa", "qaoa_noisy")


@pytest.fixture(scope="module")
def problem():
    return load_grid("case14")


def run_method(problem, method):
    if method in METHODS:
        return heuristic_split(problem, method=method, budget=BUDGET, seed=SEED)
    return qaoa_split(problem, depth=1, budget=BUDGET, seed=SEED,
                      noisy=(method == "qaoa_noisy"))


def assert_reported_cost_is_cost(problem, reported, split, method):
    assert reported == pytest.approx(cost(problem, split)), (
        f"{method}: reported cost is not cost() of the returned split"
    )


def assert_search_used_cost(problem, method, monkeypatch):
    """Run `method` and check its search passed the returned split to cost()."""
    scored = []

    def recording_cost(p, split):
        scored.append(tuple(split))  # copy: balance_pass edits its list in place
        return cost(p, split)

    # Both modules import cost by name, so it has to be replaced in each.
    monkeypatch.setattr(heuristics, "cost", recording_cost)
    monkeypatch.setattr(qaoa, "cost", recording_cost)
    split = tuple(run_method(problem, method)["split"])

    if method in METHODS:
        # Drop heuristic_split's own reporting call
        assert scored and scored.pop() == split, f"{method}: reported cost did not come from cost()"
    assert split in scored, f"{method}: search never scored the returned split with cost()"


@pytest.mark.parametrize("method", TABLE_METHODS)
def test_reported_cost_is_cost_of_returned_split(problem, method):
    result = run_method(problem, method)
    assert_reported_cost_is_cost(problem, result["cost"], result["split"], method)


@pytest.mark.parametrize("method", TABLE_METHODS)
def test_search_scores_returned_split_with_cost(problem, method, monkeypatch):
    assert_search_used_cost(problem, method, monkeypatch)


def test_benchmark_table_reports_cost_for_every_method(problem, monkeypatch):
    """run_benchmark's rows are TABLE_METHODS exactly, each with its cost() value."""
    splits = {}

    def recording_heuristic(*args, **kwargs):
        result = heuristic_split(*args, **kwargs)
        splits[kwargs["method"]] = result["split"]
        return result

    def recording_qaoa(*args, **kwargs):
        result = qaoa_split(*args, **kwargs)
        splits["qaoa_noisy" if kwargs.get("noisy") else "qaoa"] = result["split"]
        return result

    monkeypatch.setattr(benchmark, "heuristic_split", recording_heuristic)
    monkeypatch.setattr(benchmark, "qaoa_split", recording_qaoa)
    table = benchmark.run_benchmark(problem, seeds=(SEED,), budget=BUDGET, with_noise=True)

    # A method added to the table must be added to TABLE_METHODS too.
    assert set(table.index) == set(TABLE_METHODS)
    for method, split in splits.items():
        # One seed, so the mean is that single run's cost.
        assert_reported_cost_is_cost(problem, table.loc[method, "mean_cost"], split, method)


# --- Break-tests: prove the checks above can fail ----------------------------

def cut_only_cost(problem, split):
    """A hand-rolled score that leaves out the load-imbalance penalty."""
    return float(sum(w for (i, j), w in zip(problem["edges"], problem["line_weights"])
                     if split[i] != split[j]))


@pytest.mark.parametrize("module, method", [
    (heuristics, "spectral"), (qaoa, "qaoa"), (qaoa, "qaoa_noisy"),
])
def test_check_fails_when_a_method_reports_another_score(problem, module, method, monkeypatch):
    monkeypatch.setattr(module, "cost", cut_only_cost)
    result = run_method(problem, method)

    with pytest.raises(AssertionError, match="reported cost is not cost"):
        assert_reported_cost_is_cost(problem, result["cost"], result["split"], method)


def test_check_fails_when_a_search_bypasses_cost(problem, monkeypatch):
    """The reported cost is still right here, so only the search check catches it."""
    def min_cut_spectral(problem, budget):
        fiedler = heuristics._fiedler_vector(heuristics._build_graph(problem))
        return [1 if value >= 0 else -1 for value in fiedler]

    monkeypatch.setattr(heuristics, "_spectral", min_cut_spectral)
    result = run_method(problem, "spectral")
    assert_reported_cost_is_cost(problem, result["cost"], result["split"], "spectral")

    with pytest.raises(AssertionError, match="search never scored"):
        assert_search_used_cost(problem, "spectral", monkeypatch)
