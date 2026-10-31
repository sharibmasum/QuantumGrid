
# Inspect IEEE 14-bus grid data

from grid.loader import load_grid


def inspect(name="case14"):
    # Load the grid
    problem = load_grid(name)
    net = problem["_net"]

    # Print all bus loads
    print("Bus loads (MW):")
    for bus, load in enumerate(problem["bus_loads"]):
        print(f"  Bus {bus}: {load:.2f} MW")

    # Print all branch flows (lines and transformers)
    print("\nBranch flows (MW):")
    for (i, j), flow in zip(
        problem["edges"], problem["line_weights"]
    ):
        print(f"  ({i}, {j}): {flow:.2f} MW")

    # Calculate total generation (including slack bus)
    total_gen = (
        net.res_gen["p_mw"].sum()
        + net.res_ext_grid["p_mw"].sum()
    )

    # Calculate total load
    total_load = sum(problem["bus_loads"])

    print(f"\nTotal generation: {total_gen:.2f} MW")
    print(f"Total load: {total_load:.2f} MW")

    # Ensure total load is positive
    assert total_load > 0, "Total load must be positive"

    # Calculate generation/load percentage difference
    difference = abs(total_gen - total_load) / total_load

    print(f"Power balance difference: {difference * 100:.2f}%")

    # Calculate line and transformer losses
    line_losses = net.res_line["pl_mw"].sum()
    transformer_losses = net.res_trafo["pl_mw"].sum()

    total_losses = line_losses + transformer_losses

    print(f"Calculated network losses: {total_losses:.2f} MW")

    # Check whether generation matches load plus losses
    residual = abs(total_gen - total_load - total_losses)

    print(f"Power balance residual: {residual:.4f} MW")

    assert residual < 0.1, "Power balance check failed!"

    # Report how much the difference exceeds the approximate 5% target
    if difference > 0.05:
        excess = (difference - 0.05) * 100
        print(
            f"Note: Generation/load difference is {difference * 100:.2f}%, "
            f"exceeding the approximate 5% target by "
            f"{excess:.2f} percentage points."
        )

    print("Physical power balance check PASSED!")


if __name__ == "__main__":
    inspect()
