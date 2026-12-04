"""Streamlit entry point.

Run from the repository root:
    python -m streamlit run app/main.py
"""

import os
import sys
from argparse import Namespace
from pathlib import Path

# Make the repository importable when Streamlit runs this file.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# save_result() writes to a relative results/ directory.
os.chdir(REPO_ROOT)

import streamlit as st  # noqa: E402

from app.plots import plot_zone_map  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from scripts.run_experiment import ALL_METHODS, run_and_save_method  # noqa: E402


@st.cache_data
def exact_cost_for(grid_name: str) -> float:
    return exact_best(load_grid(grid_name))["cost"]


st.title("QuantumGrid")

grid_name = st.sidebar.selectbox("Grid", ["case14"])
method = st.sidebar.selectbox("Method", ["All methods"] + ALL_METHODS)
depth = (
    st.sidebar.slider("QAOA depth", 1, 3, 1)
    if method in ["qaoa", "All methods"]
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

            for i, current_method in enumerate(methods):
                depth_text = str(depth) if current_method == "qaoa" else "N/A"

                status.update(
                    label=f"Running {current_method} · seed {seed} · depth {depth_text}"
                )

                result, _ = run_and_save_method(
                    problem, current_method, args, exact_cost
                )

                results.append(result)

                st.write(f"Completed: {current_method}")
                progress.progress((i + 1) / len(methods))

            status.update(
                label="Benchmark completed",
                state="complete"
            )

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
                st.pyplot(plot_zone_map(problem, result["split"]))
