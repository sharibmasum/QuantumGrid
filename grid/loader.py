"""Owned by: Grid and Classical team.

Loads an IEEE test grid and turns it into the problem dict every other
module works from.
"""


def load_grid(name: str) -> dict:
    """Load an IEEE grid with pandapower and return the problem.

    Args:
        name: grid identifier, e.g. "case14".

    Returns:
        A dict with per-bus loads, per-line weights, and the balance
        weight lambda (see docs/interfaces.md).
    """
    raise NotImplementedError
