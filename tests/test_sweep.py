
import pandas as pd
import matplotlib.pyplot as plt

from grid.loader import load_grid
from quantum.sweep import run_sweep, plot_convergence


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
    assert list(df.columns) == ["depth", "budget", "seed", "cost", "gap"]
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
