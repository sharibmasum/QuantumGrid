"""Owned by: Floaters.

Reads result JSON files from results/ and plots the zone map and the
gap/cost curves. Never computes a result itself.
"""


def save_result(result: dict) -> str:
    """Write one result dict to results/ as a JSON file.

    Returns the path written to.
    """
    raise NotImplementedError


def plot_zone_map(problem: dict, split: list):
    """Plot the grid colored by zone."""
    raise NotImplementedError
