"""KT-02: qubit-bounded sequential QAOA, which is what makes case30 runnable."""
import numpy as np
import pytest

from baselines.cost import cost
from grid.loader import load_grid
from quantum.qaoa import (
    MAX_MONOLITHIC_QUBITS,
    CVAR_SHOTS_PER_ITERATION,
    _regional_blocks,
    build_block_cost_operator,
    qaoa_split,
    qaoa_split_sequential,
)


@pytest.fixture(scope="module")
def case14():
    return load_grid("case14")


@pytest.fixture(scope="module")
def case30():
    return load_grid("case30")


@pytest.mark.parametrize("fixture_name,n_block", [("case14", 8), ("case30", 8)])
def test_block_operator_agrees_with_cost_on_every_assignment(request, fixture_name, n_block):
    """Same bar as the full cost operator: diagonal == baselines.cost.cost()."""
    problem = request.getfixturevalue(fixture_name)
    rng = np.random.default_rng(3)
    split = [int(rng.choice([1, -1])) for _ in range(problem["n_buses"])]
    block = [int(b) for b in rng.permutation(problem["n_buses"])[:n_block]]

    diag = np.real(np.diag(build_block_cost_operator(problem, block, split).to_matrix()))
    for idx in range(2 ** n_block):
        full = split[:]
        for k, bus in enumerate(block):
            full[bus] = 1 if (idx >> k) & 1 == 0 else -1   # qubit k = bit k, |0> -> +1
        assert diag[idx] == pytest.approx(cost(problem, full), abs=1e-8)


def test_blocks_cover_every_bus_once_and_respect_the_qubit_bound(case30):
    blocks = _regional_blocks(case30, 10, np.random.default_rng(0))
    flat = [b for block in blocks for b in block]
    assert sorted(flat) == list(range(30))
    assert max(len(b) for b in blocks) <= 10


def test_case30_gives_a_valid_split(case30):
    r = qaoa_split_sequential(case30, depth=1, budget=300, seed=0, block_qubits=6, sweeps=1)
    assert len(r["split"]) == 30
    assert set(r["split"]) <= {1, -1}
    assert r["cost"] == pytest.approx(cost(case30, r["split"]))   # scored by the shared cost()
    assert r["n_subproblems"] == 5                                # 30 buses / 6 per block


def test_sequential_is_reproducible(case30):
    kwargs = dict(depth=1, budget=300, seed=1, block_qubits=6, sweeps=1)
    assert qaoa_split_sequential(case30, **kwargs)["split"] == \
        qaoa_split_sequential(case30, **kwargs)["split"]


def test_sequential_noisy_path_runs(case30):
    r = qaoa_split_sequential(case30, depth=1, budget=300, seed=0,
                              noisy=True, block_qubits=6, sweeps=1)
    assert r["noise"] is True
    assert r["cost"] == pytest.approx(cost(case30, r["split"]))


def test_qaoa_split_routes_big_grids_to_sequential(case30):
    assert case30["n_buses"] > MAX_MONOLITHIC_QUBITS
    r = qaoa_split(case30, depth=1, budget=300, seed=0)
    assert r["mode"] == "sequential"
    assert len(r["split"]) == 30


def test_case14_still_uses_the_monolithic_circuit(case14):
    r = qaoa_split(case14, depth=1, budget=200, seed=0)
    assert r["mode"] == "monolithic"
    assert r["noise"] is False


def test_sequential_cvar(case30):
    result = qaoa_split_sequential(case30, depth=1, budget=300, seed=0,
                                   block_qubits=6, sweeps=1, objective="cvar")
    assert result["objective"] == "cvar"
    assert len(result["split"]) == 30
    assert set(result["split"]) == {-1, 1}
    assert result["cost"] == cost(case30, result["split"])
    assert result["optimizer_shots"] >= result["n_subproblems"] * CVAR_SHOTS_PER_ITERATION


def test_sequential_rejects_invalid_objective(case30):
    with pytest.raises(ValueError, match="objective"):
        qaoa_split_sequential(case30, depth=1, budget=300, seed=0, objective="invalid")


def test_case30_dispatches_cvar_objective(case30, monkeypatch):
    from quantum import qaoa

    def sequential(problem, depth, budget, seed, *, noisy, objective):
        assert objective == "cvar"
        return {"objective": objective, "mode": "sequential"}

    monkeypatch.setattr(qaoa, "qaoa_split_sequential", sequential)
    assert qaoa_split(case30, depth=1, budget=300, seed=0, objective="cvar") == {
        "objective": "cvar", "mode": "sequential",
    }
