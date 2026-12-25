"""The angle scaling and the noisy seeds in _run_qaoa() (PRD §4.3)."""
import numpy as np
import pytest
from qiskit.primitives import StatevectorEstimator
from qiskit.quantum_info import SparsePauliOp
from qiskit_aer import AerSimulator

from grid.loader import load_grid
from quantum.qaoa import _run_qaoa, build_grid_cost_operator, build_grid_qaoa_circuit

SMALL_OP = SparsePauliOp.from_list([("III", 5.0), ("IZZ", 1.0), ("ZZI", 0.7), ("ZIZ", 0.4)])


@pytest.fixture(scope="module")
def case14():
    return load_grid("case14")


@pytest.mark.parametrize("seed", range(5))
def test_optimized_circuit_is_clearly_better_than_random_splits(case14, seed):
    cost_op = build_grid_cost_operator(case14)
    # The identity term is the mean cost over all splits, i.e. of random guessing
    random_mean = cost_op.coeffs[~(cost_op.paulis.z.any(axis=1))].real.sum()
    _, energy, _ = _run_qaoa(cost_op, depth=1, budget=10, seed=seed, noisy=False)
    # Some starts settle in a poorer local minimum (about 0.76); badly scaled angles stay near 1
    assert energy < 0.85 * random_mean


def test_units_of_the_cost_do_not_change_the_answer():
    _, energy, params = _run_qaoa(SMALL_OP, 1, 10, seed=3, noisy=False)
    _, big_energy, big_params = _run_qaoa(1000 * SMALL_OP, 1, 10, seed=3, noisy=False)
    # Loose tolerances: rounding can nudge COBYLA onto a slightly different path
    assert big_energy == pytest.approx(1000 * energy, rel=1e-3)
    # beta is unchanged; gamma multiplies the cost, so it shrinks to match
    assert big_params == pytest.approx([params[0], params[1] / 1000], rel=1e-2)


def test_saved_angles_fit_the_plain_grid_circuit(case14):
    """run_hardware.py and warm starts reuse optimal_params outside _run_qaoa()."""
    cost_op = build_grid_cost_operator(case14)
    _, energy, params = _run_qaoa(cost_op, depth=1, budget=10, seed=0, noisy=False)
    circuit = build_grid_qaoa_circuit(case14, depth=1)
    result = StatevectorEstimator().run([(circuit, cost_op, params)]).result()[0]
    assert float(result.data.evs) == pytest.approx(energy)


def test_starting_from_given_angles_uses_the_same_units():
    _, first_energy, params = _run_qaoa(1000 * SMALL_OP, 1, 10, seed=0, noisy=False)
    _, energy, _ = _run_qaoa(1000 * SMALL_OP, 1, 10, seed=0, noisy=False, initial_params=params)
    assert energy <= first_energy + 1e-3 * abs(first_energy)


def test_noisy_runs_with_nearby_seeds_do_not_share_shots(monkeypatch):
    """Aer seeds shot i with seed_simulator + i, so these must be further apart than the budget."""
    used = []
    real_run = AerSimulator.run

    def run(self, *args, **kwargs):
        used.append(kwargs["seed_simulator"])
        return real_run(self, *args, **kwargs)

    monkeypatch.setattr(AerSimulator, "run", run)
    for seed in range(20):
        _run_qaoa(SMALL_OP, 1, 10, seed=seed, noisy=True)
    assert len(used) == 20
    assert np.diff(sorted(used)).min() > 10_000
