"""Streamlit entry point.

Run from the repo root (or anywhere):
    streamlit run app/main.py
"""

import os
import sys
from pathlib import Path

# Make the repo root importable when run as `streamlit run app/main.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
# save_result() writes to a relative results/ dir; anchor it at the repo root.
os.chdir(REPO_ROOT)

import streamlit as st  # noqa: E402

from app.plots import plot_zone_map, save_result  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from baselines.heuristics import METHODS, heuristic_split  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.qaoa import qaoa_split  # noqa: E402


@st.cache_data
def exact_cost_for(grid_name: str) -> float:
    return exact_best(load_grid(grid_name))["cost"]


st.title("QuantumGrid")

grid_name = st.sidebar.selectbox("Grid", ["case14"])
method = st.sidebar.selectbox("Method", list(METHODS) + ["qaoa"])
depth = st.sidebar.slider("QAOA depth", 1, 3, 1) if method == "qaoa" else None
budget = st.sidebar.number_input("Budget", min_value=1, value=1000)
seed = st.sidebar.number_input("Seed", min_value=0, value=42)

if st.sidebar.button("Run"):
    with st.spinner("Running..."):
        problem = load_grid(grid_name)
        if method == "qaoa":
            result = qaoa_split(problem, depth=depth, budget=budget, seed=seed)
        else:
            result = heuristic_split(problem, method=method, budget=budget, seed=seed)
        exact_cost = exact_cost_for(grid_name)
        gap = (result["cost"] - exact_cost) / abs(exact_cost) if exact_cost else None
        save_result(result)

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
