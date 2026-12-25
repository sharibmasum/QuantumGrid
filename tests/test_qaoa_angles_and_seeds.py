"""The noisy seeds in _run_qaoa() (PRD §4.3)."""
import numpy as np
from qiskit.quantum_info import SparsePauliOp
from qiskit_aer import AerSimulator

from quantum.qaoa import _run_qaoa

SMALL_OP = SparsePauliOp.from_list([("III", 5.0), ("IZZ", 1.0), ("ZZI", 0.7), ("ZIZ", 0.4)])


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
