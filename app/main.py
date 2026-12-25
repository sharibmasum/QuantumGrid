"""Streamlit entry point.

Run from the repository root:
    python -m streamlit run app/main.py
"""

import json
import os
import sys
from argparse import Namespace
from pathlib import Path
from time import perf_counter

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# save_result() writes to a relative results/ directory.
os.chdir(REPO_ROOT)

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from app.plots import RESULTS_DIR, plot_zone_map, save_result  # noqa: E402
from baselines.benchmark import verdict  # noqa: E402
from baselines.cost import exact_best  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.qaoa import qaoa_split  # noqa: E402
from quantum.sweep import _interpolate_angles  # noqa: E402
from scripts.run_experiment import ALL_METHODS, run_and_save_method  # noqa: E402

MAX_DEPTH = 6  # FR-09's sweep range is p = 1..6


@st.cache_data
def exact_cost_for(grid_name: str) -> float:
    return exact_best(load_grid(grid_name))["cost"]


def render_depth_gap_chart(
    chart_area, depths, qaoa_gaps, baseline_gaps, noisy_gaps=None
):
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
                label="QAOA (noiseless)",
            )

        if noisy_gaps:
            completed_depths = sorted(noisy_gaps)
            ax.plot(
                completed_depths,
                [noisy_gaps[depth] for depth in completed_depths],
                marker="s",
                color="purple",
                linestyle="-.",
                linewidth=2,
                label="QAOA (noisy)",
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


def run_qaoa_step(
    problem, depth, budget, seed, exact_cost, noisy=False,
    warm_start=False, initial_params=None,
) -> dict:
    """Run QAOA once and return its result with the fields save_result() records."""
    started = perf_counter()
    result = qaoa_split(
        problem, depth=depth, budget=int(budget), seed=int(seed), noisy=noisy,
        initial_params=initial_params,
    )
    elapsed = perf_counter() - started
    gap = (result["cost"] - exact_cost) / abs(exact_cost)
    return {
        **result,
        "method": "qaoa",
        "grid": problem["name"],
        "warm_start": warm_start,
        "exact_cost": exact_cost,
        "gap": gap,
        "gap_to_optimal": gap,
        "wall_clock_seconds": elapsed,
    }


def text_or_dash(value) -> str:
    """Text for a table cell, with a dash when the field doesn't apply.

    Always a string: st.dataframe prints missing values as "None".
    """
    return "—" if value is None else str(value)


@st.fragment(run_every="1s")
def show_recent_results():
    """Automatically display recently saved experiment results."""
    st.subheader("Recent saved results")

    result_files = []
    for path in RESULTS_DIR.glob("*.json"):
        try:
            result_files.append((path.stat().st_mtime_ns, path))
        except FileNotFoundError:
            continue

    result_files.sort(key=lambda item: item[0], reverse=True)

    rows = []
    for _, path in result_files:
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            # A run may still be writing this file.
            continue

        if not isinstance(result, dict) or "cost" not in result:
            continue

        gap = result.get("gap")

        rows.append(
            {
                "Method": result.get(
                    "method", path.stem.split("_", 1)[0]
                ),
                "Depth": text_or_dash(result.get("depth")),
                "Seed": text_or_dash(result.get("seed")),
                "Budget": text_or_dash(result.get("budget")),
                "Noise": (
                    "Noisy" if result.get("noise") is True
                    else "Noiseless" if result.get("noise") is False
                    else "—"
                ),
                "Cost": result["cost"],
                "Gap": (
                    f"{gap:.1%}"
                    if isinstance(gap, (int, float))
                    else "—"
                ),
                "Result file": path.name,
            }
        )

        if len(rows) == 10:
            break

    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.info("Saved benchmark results will appear here.")


@st.fragment(run_every="1s")
def show_verdict(grid_name):
    """Display the verdict using the existing benchmark logic."""
    st.subheader("Quantum Advantage Verdict")

    result = verdict(
        results_dir=RESULTS_DIR,
        grid=grid_name,
    )

    # Support both verdict codes and existing human-readable labels.
    label = result["verdict"].strip().lower().replace("_", " ")

    labels = {
        "not enough data": "not enough data yet",
        "no advantage": "no advantage found",
        "accuracy edge": "accuracy edge found",
        "speed edge": "speed edge found",
    }

    label = labels.get(label, label)

    if label == "not enough data yet":
        st.info(label)
    elif label == "no advantage found":
        st.warning(label)
    elif label in ("accuracy edge found", "speed edge found"):
        st.success(label)
    else:
        st.error(f"Unexpected verdict: {label}")


st.title("QuantumGrid")

grid_name = st.sidebar.selectbox("Grid", ["case14"])

method = st.sidebar.selectbox(
    "Method", ["All methods"] + ALL_METHODS
)

depth = (
    st.sidebar.slider("QAOA depth", 1, MAX_DEPTH, 1)
    if method in ("qaoa", "All methods")
    else None
)

budget = st.sidebar.number_input("Budget", min_value=1, value=1000)
seed = st.sidebar.number_input("Seed", min_value=0, value=42)

include_noise = st.sidebar.checkbox(
    "Include noisy QAOA in depth sweep", value=True
)

first_depth, last_depth = st.sidebar.slider(
    "Sweep depths", 1, MAX_DEPTH, (1, MAX_DEPTH)
)

warm_start = st.sidebar.checkbox(
    "Warm-start the depth sweep",
    help="Start each depth from the previous depth's optimized angles (INTERP) "
         "instead of random ones. The sweep has to begin at p=1.",
)

live_tab, = st.tabs(["Live"])


with live_tab:
    st.write("Choose your benchmark settings in the sidebar.")

    # QUAN-36: Verdict indicator.
    show_verdict(grid_name)

    # QUAN-35: Automatic results refresh.
    show_recent_results()

    # QUAN-33: Live benchmark and progress tracking.
    if st.button("Start benchmark"):
        args = Namespace(depth=depth, grid=grid_name, budget=budget, seed=seed)

        methods = ALL_METHODS if method == "All methods" else [method]
        results = []

        with st.status("Loading grid…", expanded=True) as status:
            problem = load_grid(grid_name)

            status.update(label="Calculating exact cost…")
            exact_cost = exact_cost_for(grid_name)

            progress = st.progress(0)

            for index, current_method in enumerate(methods, start=1):
                depth_text = (
                    str(depth) if current_method == "qaoa" else "N/A"
                )

                status.update(
                    label=f"Running {current_method} · seed {seed} · depth {depth_text}"
                )

                result, _ = run_and_save_method(
                    problem, current_method, args, exact_cost
                )

                results.append(result)

                st.write(f"Completed: {current_method}")
                progress.progress(index / len(methods))

            status.update(
                label="Benchmark completed",
                state="complete",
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
                fig = plot_zone_map(problem, result["split"])
                try:
                    st.pyplot(fig)
                finally:
                    plt.close(fig)

    st.divider()

    # QUAN-34: Live depth-vs-gap chart.
    st.subheader("Live Depth Sweep")

    st.write(
        "Compare QAOA across depths against the classical baselines "
        "using the selected budget and seed. Enable the noise checkbox "
        "to compare noisy and noiseless QAOA in the same chart."
    )

    depths = range(first_depth, last_depth + 1)
    n_runs = len(depths) * (2 if include_noise else 1)
    st.caption(
        f"{n_runs} QAOA runs on the simulator. Deeper circuits, noise and "
        "bigger budgets all take longer."
    )

    # The chain of angles starts at p=1, so a warm sweep can't begin deeper
    warm_start_blocked = warm_start and first_depth != 1
    if warm_start_blocked:
        st.warning("A warm-started sweep has to begin at depth 1.")

    if st.button(
        f"Start depth sweep ({first_depth}–{last_depth})",
        disabled=warm_start_blocked,
    ):
        baseline_gaps = {}
        qaoa_gaps = {}
        noisy_gaps = {}
        comparison_rows = []

        with st.status(
            "Preparing depth sweep…", expanded=True
        ) as status:

            problem = load_grid(grid_name)
            exact_cost = exact_cost_for(grid_name)

            if exact_cost is None or exact_cost == 0:
                status.update(
                    label="Gap unavailable for this grid",
                    state="error",
                )

            else:
                baseline_args = Namespace(
                    grid=grid_name,
                    depth=None,
                    budget=budget,
                    seed=seed,
                )

                for method_name in ALL_METHODS:
                    if method_name == "qaoa":
                        continue

                    status.update(
                        label=f"Running {method_name} · seed {seed}"
                    )

                    result, _ = run_and_save_method(
                        problem, method_name, baseline_args, exact_cost
                    )

                    baseline_gaps[method_name] = result["gap"]

                    st.write(f"Completed: {method_name}")

                chart_area = st.empty()

                render_depth_gap_chart(
                    chart_area,
                    depths,
                    qaoa_gaps,
                    baseline_gaps,
                )

                progress = st.progress(0)
                initial_params = None  # None means random angles

                for index, sweep_depth in enumerate(depths, start=1):
                    status.update(
                        label=f"Running noiseless QAOA · seed {seed} · depth {sweep_depth}"
                    )

                    noiseless_record = run_qaoa_step(
                        problem, sweep_depth, budget, seed, exact_cost,
                        warm_start=warm_start, initial_params=initial_params,
                    )
                    gap = noiseless_record["gap"]
                    save_result(noiseless_record)

                    paired_records = [noiseless_record]
                    if include_noise:
                        status.update(
                            label=f"Running noisy QAOA · seed {seed} · depth {sweep_depth}"
                        )
                        noisy_record = run_qaoa_step(
                            problem, sweep_depth, budget, seed, exact_cost,
                            noisy=True, warm_start=warm_start,
                            initial_params=initial_params,
                        )
                        save_result(noisy_record)
                        paired_records.append(noisy_record)
                        noisy_gaps[sweep_depth] = noisy_record["gap"]

                    if warm_start:
                        initial_params = _interpolate_angles(
                            noiseless_record["optimal_params"]
                        )

                    # Publish both points together for each completed comparison.
                    qaoa_gaps[sweep_depth] = gap
                    render_depth_gap_chart(
                        chart_area, depths, qaoa_gaps, baseline_gaps, noisy_gaps
                    )

                    for record in paired_records:
                        comparison_rows.append({
                            "Depth": record["depth"],
                            "Budget": record["budget"],
                            "Seed": record["seed"],
                            "Noise": "Noisy" if record["noise"] else "Noiseless",
                            "Cost": record["cost"],
                            "Gap": f"{record['gap']:.1%}",
                            "Time (s)": round(record["wall_clock_seconds"], 3),
                        })
                        noise_label = "noisy" if record["noise"] else "noiseless"
                        st.write(
                            f"Completed {noise_label} QAOA depth {sweep_depth} "
                            f"· gap {record['gap']:.1%}"
                        )
                    progress.progress(index / len(depths))

                st.dataframe(comparison_rows, hide_index=True)

                status.update(
                    label="Depth sweep completed",
                    state="complete",
                )
