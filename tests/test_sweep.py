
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
