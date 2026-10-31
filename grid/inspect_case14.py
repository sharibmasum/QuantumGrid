# Inspect IEEE 14-bus grid data

from grid.loader import load_grid


def inspect(name="case14"):
    problem = load_grid(name)
    net = problem["_net"]

    print("Bus loads (MW):")
    for bus, load in enumerate(problem["bus_loads"]):
        print(f"  Bus {bus}: {load:.2f} MW")

    print("\nBranch flows (MW):")
    for (i, j), flow in zip(
        problem["edges"], problem["line_weights"]
    ):
        print(f"  ({i}, {j}): {flow:.2f} MW")

    total_gen = (
        net.res_gen["p_mw"].sum()
        + net.res_ext_grid["p_mw"].sum()
    )
    total_load = sum(problem["bus_loads"])

    print(f"\nTotal generation: {total_gen:.2f} MW")
    print(f"Total load: {total_load:.2f} MW")

    assert total_load > 0, "Total load must be positive"

    difference = abs(total_gen - total_load) / total_load

    print(f"Power balance difference: {difference * 100:.2f}%")

    assert difference <= 0.05, "Power balance check failed!"

    print("Power balance check PASSED!")


if __name__ == "__main__":
    inspect()
