"""Streamlit entry point.

Run from the repository root:
    python -m streamlit run app/main.py
"""

import os
import sys
from argparse import Namespace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# save_result() writes to a relative results/ directory.
os.chdir(REPO_ROOT)

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from app.plots import plot_zone_map  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.sweep import run_sweep  # noqa: E402
from scripts.run_experiment import ALL_METHODS, run_and_save_method  # noqa: E402


@st.cache_data
def exact_cost_for(grid_name: str) -> float:
    return exact_best(load_grid(grid_name))["cost"]


def render_depth_gap_chart(chart_area, depths, qaoa_gaps, baseline_gaps):
    """Draw completed QAOA depths and the classical reference lines."""
    fig, ax = plt.subplots()

    try:
        for index, (method_name, gap) in enumerate(baseline_gaps.items()):
            if gap is not None:
                ax.axhline(
                    gap,
                    color=f"C{index % 10}",
                    linestyle="--",
                    label=method_name,
                )

        if qaoa_gaps:
            completed_depths = sorted(qaoa_gaps)
            ax.plot(
                completed_depths,
                [qaoa_gaps[depth] for depth in completed_depths],
                marker="o",
                color="black",
                linewidth=2,
                label="QAOA",
            )

        ax.set_title("QAOA Depth vs. Optimality Gap")
        ax.set_xlabel("QAOA depth (p)")
        ax.set_ylabel("Gap to exact optimum (symlog scale)")
        ax.set_xticks(depths)
        ax.set_xlim(min(depths) - 0.2, max(depths) + 0.2)
        ax.set_yscale("symlog", linthresh=0.5)
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
        ax.grid(alpha=0.2)

        handles, labels = ax.get_legend_handles_labels()
        if handles:
            ax.legend(handles, labels)

        fig.tight_layout()
        chart_area.pyplot(fig)
    finally:
        plt.close(fig)


st.title("QuantumGrid")

grid_name = st.sidebar.selectbox("Grid", ["case14"])
method = st.sidebar.selectbox("Method", ["All methods"] + ALL_METHODS)
depth = (
    st.sidebar.slider("QAOA depth", 1, 3, 1)
    if method in ("qaoa", "All methods")
    else None
)
budget = st.sidebar.number_input("Budget", min_value=1, value=1000)
seed = st.sidebar.number_input("Seed", min_value=0, value=42)

live_tab, = st.tabs(["Live"])

with live_tab:
    st.write("Choose your benchmark settings in the sidebar.")

    if st.button("Start benchmark"):
        args = Namespace(depth=depth, budget=budget, seed=seed)
        methods = ALL_METHODS if method == "All methods" else [method]
        results = []

        with st.status("Loading grid…", expanded=True) as status:
            problem = load_grid(grid_name)
            status.update(label="Calculating exact cost…")
            exact_cost = exact_cost_for(grid_name)
            progress = st.progress(0)

            for index, current_method in enumerate(methods, start=1):
                depth_text = str(depth) if current_method == "qaoa" else "N/A"
                status.update(
                    label=f"Running {current_method} · seed {seed} · depth {depth_text}"
                )
                result, _ = run_and_save_method(
                    problem, current_method, args, exact_cost
                )
                results.append(result)
                st.write(f"Completed: {current_method}")
                progress.progress(index / len(methods))

            status.update(label="Benchmark completed", state="complete")

        for current_method, result in zip(methods, results):
            st.subheader(current_method)
            gap = result["gap"]
            left, right = st.columns([1, 2])

            with left:
                st.metric(
                    "Cost",
                    f"{result['cost']:.2f}",
                    f"gap {gap:.1%}" if gap is not None else None,
                    delta_color="inverse",
                )

            with right:
                fig = plot_zone_map(problem, result["split"])
                try:
                    st.pyplot(fig)
                finally:
                    plt.close(fig)

    st.divider()
    st.subheader("Live Depth Sweep")
    st.write(
        "Compare QAOA across depths 1–3 against the classical baselines "
        "using the selected budget and seed."
    )

    if st.button("Start depth sweep (1–3)"):
        depths = (1, 2, 3)
        baseline_gaps = {}
        qaoa_gaps = {}

        with st.status("Preparing depth sweep…", expanded=True) as status:
            problem = load_grid(grid_name)
            exact_cost = exact_cost_for(grid_name)

            if exact_cost is None or exact_cost == 0:
                status.update(
                    label="Gap unavailable for this grid",
                    state="error",
                )
            else:
                baseline_args = Namespace(depth=None, budget=budget, seed=seed)

                for method_name in ALL_METHODS:
                    if method_name == "qaoa":
                        continue

                    status.update(label=f"Running {method_name} · seed {seed}")
                    result, _ = run_and_save_method(
                        problem, method_name, baseline_args, exact_cost
                    )
                    baseline_gaps[method_name] = result["gap"]
                    st.write(f"Completed: {method_name}")

                chart_area = st.empty()
                render_depth_gap_chart(
                    chart_area, depths, qaoa_gaps, baseline_gaps
                )
                progress = st.progress(0)

                for index, sweep_depth in enumerate(depths, start=1):
                    status.update(
                        label=f"Running QAOA · seed {seed} · depth {sweep_depth}"
                    )

                    depth_results = run_sweep(
                        problem,
                        depths=(sweep_depth,),
                        budgets=(budget,),
                        seeds=(seed,),
                    )
                    gap = float(depth_results.iloc[0]["gap"])
                    qaoa_gaps[sweep_depth] = gap

                    render_depth_gap_chart(
                        chart_area, depths, qaoa_gaps, baseline_gaps
                    )
                    st.write(f"Completed QAOA depth {sweep_depth} · gap {gap:.1%}")
                    progress.progress(index / len(depths))

                status.update(label="Depth sweep completed", state="complete")