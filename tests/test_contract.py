"""Smoke test and the contract every method's result has to meet.

test_imports() confirms the environment is set up correctly. The rest checks
that all five methods, classical and quantum, return the same shape on both
grids, so anything that reads a result can treat them alike.
"""
from argparse import Namespace

import pytest

import app.plots
from baselines.benchmark import PASS, _valid_split, check_gates
from baselines.cost import cost
from baselines.heuristics import METHODS
from grid.loader import load_grid
from scripts.run_experiment import run_and_save_method, run_method

ALL_METHODS = (*METHODS, "qaoa")
GRIDS = ("case14", "case30")
# Small enough to stay fast: these check the contract, not solution quality
ARGS = Namespace(depth=1, budget=60, seed=3)


def test_imports():
    import grid.loader  # noqa: F401
    import baselines.cost  # noqa: F401
    import baselines.heuristics  # noqa: F401
    import quantum.qaoa  # noqa: F401
    import app.plots  # noqa: F401


@pytest.fixture(scope="module", params=GRIDS)
def problem(request):
    return load_grid(request.param)


@pytest.fixture(scope="module", params=ALL_METHODS)
def method(request):
    return request.param


@pytest.fixture(scope="module")
def result(problem, method):
    return run_method(problem, method, ARGS)


def test_split_puts_every_bus_in_one_of_two_zones(problem, result):
    assert len(result["split"]) == problem["n_buses"]
    assert set(result["split"]) == {1, -1}
    # The same rule Gate P2-2 applies to saved results
    assert _valid_split(result["split"], problem["n_buses"])


def test_cost_is_the_shared_cost_of_the_split(problem, result):
    assert isinstance(result["cost"], float)
    assert result["cost"] == cost(problem, result["split"])


def test_result_says_what_produced_it(method, result):
    assert result["seed"] == ARGS.seed
    if method == "qaoa":
        assert (result["depth"], result["budget"], result["noise"]) == (1, ARGS.budget, False)
    else:
        assert result["method"] == method


def test_same_seed_gives_the_same_split(problem, method, result):
    assert run_method(problem, method, ARGS)["split"] == result["split"]


def test_saved_case30_qaoa_result_passes_gate_p2_2(tmp_path, monkeypatch):
    monkeypatch.setattr(app.plots, "RESULTS_DIR", tmp_path)
    args = Namespace(**vars(ARGS), grid="case30")
    run_and_save_method(load_grid("case30"), "qaoa", args, exact_cost=None)

    gates = {g["gate"]: g for g in check_gates(results_dir=tmp_path)}
    assert gates["P2-2"]["status"] == PASS
    assert gates["P2-2"]["detail"].startswith("1 case30 QAOA results")
