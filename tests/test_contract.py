"""Smoke test: confirms the environment is set up correctly.

Run with `pytest`. Each team adds real tests for its own module as it
builds; this file just has to pass on a clean install.
"""


def test_imports():
    import grid.loader  # noqa: F401
    import baselines.cost  # noqa: F401
    import baselines.heuristics  # noqa: F401
    import quantum.qaoa  # noqa: F401
    import app.plots  # noqa: F401
