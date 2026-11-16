
"""Owned by: Floaters.

Reads result JSON files from results/ and plots the zone map and the
gap/cost curves. Never computes a result itself.
"""

import json
import time
from pathlib import Path
from uuid import uuid4


RESULTS_DIR = Path("results")


def save_result(result: dict) -> str:
    """Write one result dict to results/ as a JSON file.

    Returns the path written to.
    """
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    tag = result.get("method") or (
        "qaoa" if "depth" in result else "exact"
    )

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
    """Plot the grid colored by zone."""
    raise NotImplementedError
