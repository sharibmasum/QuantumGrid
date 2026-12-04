
"""Owned by: Floaters.

Reads result JSON files from results/ and plots the zone map and the
gap/cost curves. Never computes a result itself.
"""

import json
import time
from pathlib import Path
from uuid import uuid4

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.patches import Patch

from baselines.heuristics import _build_graph

RESULTS_DIR = Path("results")


def save_result(result: dict) -> str:
    """Write one result dict to results/ as a JSON file.

    Returns the path written to.
    """
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    tag = result.get("method")
    if not tag:
        if "sweep_over" in result:
            tag = "qaoa_sweep"
        else:
            tag = "qaoa" if "depth" in result else "exact"

    ts = time.strftime("%Y%m%dT%H%M%S")
    seed = result.get("seed", "na")

    # Generate a unique filename to avoid overwriting results
    while True:
        suffix = uuid4().hex[:6]
        path = RESULTS_DIR / f"{tag}_{ts}_{seed}_{suffix}.json"

        try:
            with path.open("x", encoding="utf-8") as f:
                json.dump(result, f, indent=2)

            return str(path)

        except FileExistsError:
            continue


def plot_zone_map(problem: dict, split: list):
    """Plot the grid colored by zone and return a Figure."""

    # Build the graph using the existing heuristic helper
    G = _build_graph(problem)

    # Generate a reproducible layout
    pos = nx.spring_layout(G,
    seed=0,
    weight=None,
    k=1.5,
    iterations=200,)

    # Assign colors based on each bus's zone
    colors = [
        "#4C72B0" if split[node] == 1 else "#DD8452"
        for node in G.nodes()
    ]

    # Scale edge widths according to line weights
    weights = [
        data["weight"]
        for _, _, data in G.edges(data=True)
    ]

    max_weight = max(weights, default=0)

    widths = [
        0.5 + 3 * w / max_weight
        if max_weight > 0 else 0.5
        for w in weights
    ]

    # Create the figure
    fig, ax = plt.subplots(figsize=(8, 8))

    # Draw grid connections
    nx.draw_networkx_edges(
        G,
        pos,
        width=widths,
        alpha=0.5,
        ax=ax,
    )

    # Draw buses colored by zone
    nx.draw_networkx_nodes(
        G,
        pos,
        node_color=colors,
        node_size=400,
        ax=ax,
    )

    # Label each bus
    nx.draw_networkx_labels(
        G,
        pos,
        font_size=10,
        ax=ax,
    )

    # Add a legend for both zones
    legend_items = [
        Patch(facecolor="#4C72B0", label="Zone +1"),
        Patch(facecolor="#DD8452", label="Zone -1"),
    ]

    ax.legend(handles=legend_items, loc="best")

    ax.set_title(f"{problem['name']} — zone split")
    ax.axis("off")

    fig.tight_layout()

    return fig
