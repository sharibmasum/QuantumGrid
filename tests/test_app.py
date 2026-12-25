"""Headless tests of the Streamlit dashboard, using Streamlit's AppTest.

Results go to a temporary folder, so these never read or write results/.
"""
import json

import pytest
from streamlit.testing.v1 import AppTest

import app.plots


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(app.plots, "RESULTS_DIR", tmp_path)
    return tmp_path


def run_app():
    at = AppTest.from_file("app/main.py", default_timeout=120).run()
    assert not at.exception
    return at


def write_result(folder, name, **fields):
    (folder / f"{name}.json").write_text(json.dumps({"cost": 150.0, "gap": 0.1, **fields}))


def test_recent_results_never_show_none(results_dir):
    """QUAN-55: depth doesn't apply to classical methods; old files lack a budget."""
    write_result(results_dir, "classical", method="annealing", seed=0, budget=50, depth=None)
    write_result(results_dir, "old", method="spectral")
    write_result(results_dir, "quantum", method="qaoa", seed=0, budget=50, depth=2)

    table = run_app().dataframe[0].value.set_index("Method")

    assert not table.isna().any().any()
    assert not table.isin(["None"]).any().any()
    assert table.loc["annealing", "Depth"] == "—"
    assert list(table.loc["spectral", ["Depth", "Seed", "Budget"]]) == ["—"] * 3
    assert list(table.loc["qaoa", ["Depth", "Seed", "Budget"]]) == ["2", "0", "50"]
