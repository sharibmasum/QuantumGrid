import math

from quantum.qaoa import qaoa_split


def test_qaoa_split_returns_expected_structure():
    result = qaoa_split(
        problem={},
        depth=1,
        budget=100,
        seed=42
    )

    # Check that a split was returned
    assert result["split"] is not None

    # Temporary circuit uses the 5-node toy graph
    assert len(result["split"]) == 5

    # Every bus assignment should be +1 or -1
    assert all(bit in (-1, 1) for bit in result["split"])

    # Temporary cost stub always returns zero
    assert result["cost"] == 0.0

    # Check metadata
    assert result["depth"] == 1
    assert result["budget"] == 100
    assert result["seed"] == 42

    # Check that optimization produced a valid energy
    assert math.isfinite(result["optimal_energy"])

def test_qaoa_split_reproducible():
    result1 = qaoa_split(
        problem={},
        depth=1,
        budget=100,
        seed=42
    )

    result2 = qaoa_split(
        problem={},
        depth=1,
        budget=100,
        seed=42
    )

    assert result1["split"] == result2["split"]

def test_qaoa_split_depth_2():
    result = qaoa_split(
        problem={},
        depth=2,
        budget=100,
        seed=42
    )

    assert result["split"] is not None
    assert len(result["split"]) == 5
    assert all(bit in (-1, 1) for bit in result["split"])