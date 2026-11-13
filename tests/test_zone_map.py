
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from matplotlib.figure import Figure
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba

from app.plots import plot_zone_map
from baselines.cost import exact_best
from grid.loader import load_grid


def get_node_collection(fig):
    """Return the collection containing the graph nodes."""
    for collection in fig.axes[0].collections:
        if isinstance(collection, PathCollection):
            return collection

    raise AssertionError("No node collection found")


def test_plot_zone_map_returns_figure():
    problem = load_grid("case14")
    result = exact_best(problem)

    fig = plot_zone_map(problem, result["split"])

    try:
        assert isinstance(fig, Figure)
        assert len(fig.axes) == 1
    finally:
        plt.close(fig)


def test_plot_zone_map_colors():
    problem = load_grid("case14")
    result = exact_best(problem)

    fig = plot_zone_map(problem, result["split"])

    try:
        nodes = get_node_collection(fig)
        actual_colors = nodes.get_facecolors()

        expected_colors = [
            to_rgba("#4C72B0" if zone == 1 else "#DD8452")
            for zone in result["split"]
        ]

        np.testing.assert_allclose(
            actual_colors,
            expected_colors,
        )

        assert len(np.unique(actual_colors, axis=0)) == 2

    finally:
        plt.close(fig)


def test_plot_zone_map_deterministic_layout():
    problem = load_grid("case14")
    result = exact_best(problem)

    fig1 = plot_zone_map(problem, result["split"])
    fig2 = plot_zone_map(problem, result["split"])

    try:
        positions1 = get_node_collection(fig1).get_offsets()
        positions2 = get_node_collection(fig2).get_offsets()

        np.testing.assert_allclose(
            positions1,
            positions2,
        )

    finally:
        plt.close(fig1)
        plt.close(fig2)
