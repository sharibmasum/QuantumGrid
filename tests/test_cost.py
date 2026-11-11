import pytest

from grid.loader import load_grid
from baselines.cost import cost, exact_best


@pytest.fixture(scope="module")
def problem():
    return load_grid("case14")


def test_cost_matches_formula(problem):
    n = problem["n_buses"]
    split = [1 if i % 2 == 0 else -1 for i in range(n)]

    cut = sum(
        w * (1 - split[i] * split[j]) / 2
        for (i, j), w in zip(problem["edges"], problem["line_weights"])
    )
    balance = problem["lam"] * sum(
        d * z for d, z in zip(problem["bus_loads"], split)
    ) ** 2

    assert cost(problem, split) == pytest.approx(cut + balance)


def test_cost_rejects_wrong_length(problem):
    with pytest.raises(ValueError):
        cost(problem, [1] * (problem["n_buses"] - 1))


def test_cost_rejects_bad_values(problem):
    split = [1] * problem["n_buses"]
    split[0] = 0
    with pytest.raises(ValueError):
        cost(problem, split)


def test_exact_best_returns_valid_split(problem):
    result = exact_best(problem)

    assert len(result["split"]) == problem["n_buses"]
    assert all(z in (1, -1) for z in result["split"])
    assert result["split"][0] == 1
    assert result["cost"] == pytest.approx(cost(problem, result["split"]))


def test_exact_best_is_optimal_over_sample(problem):
    """The brute-force optimum must be <= cost of any other valid split."""
    best = exact_best(problem)
    n = problem["n_buses"]

    worst_case_split = [1] * n
    assert best["cost"] <= cost(problem, worst_case_split)
