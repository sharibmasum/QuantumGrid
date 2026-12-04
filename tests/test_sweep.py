
import json

import pandas as pd
import matplotlib.pyplot as plt
import pytest

from app import plots
from grid.loader import load_grid
from quantum import sweep
from quantum.sweep import run_sweep, plot_convergence


@pytest.fixture(autouse=True)
def result_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)
    return tmp_path


def test_run_sweep_returns_expected_dataframe():
    problem = load_grid("case14")

    df = run_sweep(
        problem,
        depths=(1, 2),
        budgets=(100, 1000),
        seeds=(0, 1)
    )

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 8
    assert list(df.columns) == ["depth", "budget", "seed", "cost", "gap", "wall_clock_seconds"]
    assert df.notnull().all().all()


def test_plot_convergence():
    problem = load_grid("case14")

    df = run_sweep(
        problem,
        depths=(1, 2),
        budgets=(100, 1000),
        seeds=(0,)
    )

    fig = plot_convergence(df)

    assert fig is not None
    plt.close(fig)


def test_sweep_reproducibility():
    problem = load_grid("case14")

    df1 = run_sweep(
        problem,
        depths=(1,),
        budgets=(100,),
        seeds=(0,)
    )

    df2 = run_sweep(
        problem,
        depths=(1,),
        budgets=(100,),
        seeds=(0,)
    )

    assert df1["gap"].tolist() == df2["gap"].tolist()


def test_case14_cli_default_persists_all_six_depths(monkeypatch, result_dir, capsys):
    calls = []
    monkeypatch.setattr(sweep, "exact_best", lambda problem: {"cost": 100.0})

    def solve(problem, depth, budget, seed):
        calls.append((problem["name"], depth, budget, seed))
        return {"cost": 100.0 + depth}

    monkeypatch.setattr(sweep, "qaoa_split", solve)
    monkeypatch.setattr(sweep, "perf_counter", iter(range(12)).__next__)
    sweep.main([])

    depths = list(range(1, 7))
    assert calls == [("case14", depth, 2000, 0) for depth in depths]
    path, = result_dir.glob("qaoa_sweep_*.json")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record == {
        "grid": "case14",
        "sweep_over": "depth",
        "values": depths,
        "warm_start": False,
        "results": [
            {
                "depth": depth,
                "budget": 2000,
                "seed": 0,
                "gap_to_optimal": depth / 100,
                "wall_clock_seconds": 1,
            }
            for depth in depths
        ],
    }
    assert "gap_to_optimal" in capsys.readouterr().out


def test_warm_start_cli_interpolates_optimized_angles_per_budget_and_seed(
    monkeypatch, result_dir,
):
    monkeypatch.setattr(sweep, "load_grid", lambda name: {"name": name})
    monkeypatch.setattr(sweep, "exact_best", lambda problem: {"cost": 100.0})
    starts = {}

    def solve(problem, depth, budget, seed, *, initial_params=None):
        starts[depth, budget, seed] = initial_params
        beta = seed + depth
        gamma = budget + depth
        return {
            "cost": 100.0,
            "optimal_params": [beta + i * 3 for i in range(depth)]
            + [gamma + i * 6 for i in range(depth)],
        }

    monkeypatch.setattr(sweep, "qaoa_split", solve)
    sweep.main(["--warm-start"])
    path, = result_dir.glob("qaoa_sweep_*.json")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["warm_start"] is True
    assert record["values"] == [1, 2, 3, 4, 5, 6]
    assert [row["depth"] for row in record["results"]] == record["values"]
    assert starts[1, 2000, 0] is None
    assert starts[2, 2000, 0].tolist() == [1, 1, 2001, 2001]

    run_sweep({"name": "case14"}, (2, 3, 4), (2000, 3000), (1, 2), warm_start=True)
    for budget in (2000, 3000):
        for seed in (1, 2):
            assert starts[2, budget, seed] is None
            beta = seed + 3
            gamma = budget + 3
            assert starts[4, budget, seed] == pytest.approx([
                beta, beta + 2, beta + 4, beta + 6,
                gamma, gamma + 4, gamma + 8, gamma + 12,
            ])
