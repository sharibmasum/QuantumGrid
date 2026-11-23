import itertools
import pandas as pd
import matplotlib.pyplot as plt

from quantum.qaoa import qaoa_split
from baselines.cost import exact_best

def run_sweep(problem, depths=(1, 2, 3), budgets=(100, 1000), seeds=(0, 1, 2)) -> pd.DataFrame:
    exact_cost = exact_best(problem)["cost"]

    if exact_cost == 0:
        raise ValueError("Exact cost cannot be zero when calculating the gap.")
    
    rows = []
    for depth, budget, seed in itertools.product(depths, budgets, seeds):
        r = qaoa_split(problem, depth=depth, budget=budget, seed=seed)
        gap = (r["cost"] - exact_cost) / abs(exact_cost)
        rows.append({"depth": depth, "budget": budget, "seed": seed,
                      "cost": r["cost"], "gap": gap})
    return pd.DataFrame(rows)

def plot_convergence(df: pd.DataFrame):
    fig, ax = plt.subplots()
    for budget, group in df.groupby("budget"):
        means = group.groupby("depth")["gap"].mean()
        ax.plot(means.index, means.values, marker="o", label=f"budget={budget}")
    ax.set_xlabel("QAOA depth (p)")
    ax.set_ylabel("mean gap to exact_best")
    ax.legend()
    return fig