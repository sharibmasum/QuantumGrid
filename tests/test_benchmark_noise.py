"""KT-01: the benchmark's noise pass (--with-noise)."""
import pytest

from baselines import benchmark
from baselines.benchmark import run_benchmark


def _toy_problem():
    """Six-bus ring with loads: small enough that brute force and QAOA are instant."""
    return {
        "name": "toy6",
        "n_buses": 6,
        "bus_loads": [3.0, 1.0, 0.0, 2.0, 0.0, 4.0],
        "edges": [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)],
        "line_weights": [5.0, 2.0, 4.0, 3.0, 1.0, 6.0],
        "lam": 1.0,
    }


def test_with_noise_adds_noisy_row_next_to_noiseless():
    df = run_benchmark(_toy_problem(), seeds=(0, 1), budget=100, with_noise=True)
    assert {"qaoa", "qaoa_noisy"} <= set(df.index)
    # Same metrics for both, so they sit side by side in one table (NFR-06).
    assert list(df.columns) == ["mean_gap", "std_gap", "mean_cost", "mean_time_s"]
    assert (df.loc[["qaoa", "qaoa_noisy"], "mean_gap"] >= 0).all()


def test_default_run_has_no_noisy_row():
    df = run_benchmark(_toy_problem(), seeds=(0,), budget=100)
    assert "qaoa_noisy" not in df.index


def test_noisy_rerun_is_reproducible():
    a = run_benchmark(_toy_problem(), seeds=(0,), budget=100, with_noise=True)
    b = run_benchmark(_toy_problem(), seeds=(0,), budget=100, with_noise=True)
    assert a.loc["qaoa_noisy", "mean_cost"] == b.loc["qaoa_noisy", "mean_cost"]


def test_cli_flag(monkeypatch):
    monkeypatch.setattr(benchmark, "load_grid", lambda name: _toy_problem())
    df = benchmark.main(["--with-noise", "--seeds", "0", "--budget", "100"])
    assert "qaoa_noisy" in df.index


def test_large_grid_fails_fast_instead_of_brute_forcing():
    problem = _toy_problem() | {"n_buses": 30}
    with pytest.raises(ValueError, match="brute force is infeasible"):
        run_benchmark(problem, seeds=(0,), budget=10)