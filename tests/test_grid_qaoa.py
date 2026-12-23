import math

import pytest

from baselines.cost import cost
from grid.loader import load_grid
from quantum.qaoa import CVAR_ALPHA, CVAR_SHOTS_PER_ITERATION, qaoa_split


@pytest.fixture(scope="module")
def grid_problem():
    return load_grid("case14")


def test_qaoa_split_returns_expected_structure(grid_problem):
    result = qaoa_split(
        problem=grid_problem,
        depth=1,
        budget=100,
        seed=42
    )

    # Check that a split was returned
    assert result["split"] is not None

    # One bit per bus on the real 14-bus grid
    assert len(result["split"]) == grid_problem["n_buses"]

    # Every bus assignment should be +1 or -1
    assert all(bit in (-1, 1) for bit in result["split"])

    # Cost is scored by baselines.cost.cost, so it must be a finite number
    assert math.isfinite(result["cost"])

    # Check metadata
    assert result["depth"] == 1
    assert result["budget"] == 100
    assert result["seed"] == 42

    # Check that optimization produced a valid energy
    assert math.isfinite(result["optimal_energy"])


def test_qaoa_split_reproducible(grid_problem):
    result1 = qaoa_split(
        problem=grid_problem,
        depth=1,
        budget=100,
        seed=42
    )

    result2 = qaoa_split(
        problem=grid_problem,
        depth=1,
        budget=100,
        seed=42
    )

    assert result1["split"] == result2["split"]
    assert result1["cost"] == result2["cost"]


def test_qaoa_split_depth_2(grid_problem):
    result = qaoa_split(
        problem=grid_problem,
        depth=2,
        budget=100,
        seed=42
    )

    assert result["split"] is not None
    assert len(result["split"]) == grid_problem["n_buses"]
    assert all(bit in (-1, 1) for bit in result["split"])


def test_qaoa_split_noisy(grid_problem):
    result = qaoa_split(
        problem=grid_problem,
        depth=1,
        budget=1000,
        seed=42,
        noisy=True
    )

    # Check that a split was returned
    assert result["split"] is not None

    # One assignment per bus
    assert len(result["split"]) == grid_problem["n_buses"]

    # Every assignment must be +1 or -1
    assert all(bit in (-1, 1) for bit in result["split"])

    # Check that the cost and energy are valid
    assert math.isfinite(result["cost"])
    assert math.isfinite(result["optimal_energy"])

    # Check metadata
    assert result["depth"] == 1
    assert result["budget"] == 1000
    assert result["seed"] == 42


def test_cvar_and_mean_objectives(grid_problem):
    kwargs = dict(depth=1, budget=1000, seed=0)
    default = qaoa_split(grid_problem, **kwargs)
    mean = qaoa_split(grid_problem, **kwargs, objective="mean")
    cvar = qaoa_split(grid_problem, **kwargs, objective="cvar")
    repeated = qaoa_split(grid_problem, **kwargs, objective="cvar")

    assert default == mean
    assert mean["objective"] == "mean"
    assert mean["optimizer_shots"] == 0
    assert cvar == repeated
    assert cvar["objective"] == "cvar"
    assert cvar["optimal_params"] != mean["optimal_params"]
    assert math.isfinite(cvar["optimal_energy"])
    assert len(cvar["split"]) == grid_problem["n_buses"]
    assert set(cvar["split"]) == {-1, 1}
    assert cvar["cost"] == cost(grid_problem, cvar["split"])
    assert cvar["budget"] == kwargs["budget"]
    assert cvar["cvar_alpha"] == CVAR_ALPHA
    assert cvar["optimizer_shots_per_iteration"] == CVAR_SHOTS_PER_ITERATION
    assert 0 < cvar["optimizer_shots"] <= 100 * CVAR_SHOTS_PER_ITERATION
    assert cvar["optimizer_shots"] % CVAR_SHOTS_PER_ITERATION == 0


def test_invalid_objective(grid_problem):
    with pytest.raises(ValueError, match="objective"):
        qaoa_split(grid_problem, depth=1, budget=100, seed=0, objective="invalid")
