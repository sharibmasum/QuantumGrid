"""Owned by: Grid and Classical team.

Loads an IEEE test grid and turns it into the problem dict every other
module works from.
"""

import numpy as np
import pandapower as pp
import pandapower.networks as pn

DEFAULT_LAMBDA = 1.0

_CASES = {
    "case14": pn.case14,
    "case30": pn.case30,
}

# A line carrying ~0 MW (e.g. a synchronous-condenser spur) has weight 0, which makes the
# *weighted* graph disconnected for networkx's spectral routines. Floor tiny weights.
MIN_LINE_WEIGHT_MW = 0.01


def _floor_weights(problem, floor=MIN_LINE_WEIGHT_MW):
    w = problem["line_weights"]
    floored = np.where(np.abs(np.asarray(w, dtype=float)) >= floor, w, floor)
    problem["line_weights"] = floored.tolist() if isinstance(w, list) else floored
    return problem


def _build_net(name: str):
    if name not in _CASES:
        raise ValueError(f"Unknown grid {name!r}. Available: {sorted(_CASES)}")
    return _CASES[name]()


def load_grid(name: str) -> dict:
    """Load an IEEE grid with pandapower and return the problem.

    Args:
        name: grid identifier, e.g. "case14".

    Returns:
        A dict with per-bus loads, per-line weights, and the balance
        weight lambda (see docs/PRD.md section 9.1).

        Keys:
            name:         grid identifier
            n_buses:      number of buses; buses are indexed 0..n_buses-1
            bus_loads:    list[float], active load in MW per bus (0 if none)
            edges:        list[(int, int)], one per branch (lines AND transformers)
            line_weights: list[float], |active power flow| in MW per edge,
                          same order as edges (from the solved AC power flow)
            lam:          balance weight lambda
    """
    net = _build_net(name)
    pp.runpp(net)


    bus_ids = list(net.bus.index)
    pos = {b: i for i, b in enumerate(bus_ids)}

    loads = net.load.groupby("bus")["p_mw"].sum()
    bus_loads = [float(loads.get(b, 0.0)) for b in bus_ids]

    edges, weights = [], []
    for idx, row in net.line.iterrows():
        edges.append((pos[row.from_bus], pos[row.to_bus]))
        weights.append(abs(float(net.res_line.at[idx, "p_from_mw"])))
    for idx, row in net.trafo.iterrows():
        edges.append((pos[row.hv_bus], pos[row.lv_bus]))
        weights.append(abs(float(net.res_trafo.at[idx, "p_hv_mw"])))

    problem = {
        "name": name,
        "n_buses": len(bus_ids),
        "bus_loads": bus_loads,
        "edges": edges,
        "line_weights": weights,
        "lam": DEFAULT_LAMBDA,
        "_net": net,
    }
    return _floor_weights(problem)


if __name__ == "__main__":
    p = load_grid("case14")
    net = p["_net"]
    print(f"{p['name']}: {p['n_buses']} buses, {len(p['edges'])} branches")
    print("\nBus loads (MW):")
    for i, l in enumerate(p["bus_loads"]):
        print(f"  bus {i:2d}: {l:7.2f}")
    print(f"  total: {sum(p['bus_loads']):.2f} MW")
    print("\nBranch flows (|P| MW):")
    for (a, b), w in zip(p["edges"], p["line_weights"]):
        print(f"  {a:2d} - {b:2d}: {w:7.2f}")
    gen = net.res_gen.p_mw.sum() + net.res_ext_grid.p_mw.sum()
    print(f"\nGeneration {gen:.2f} MW, losses {net.res_line.pl_mw.sum()+net.res_trafo.pl_mw.sum():.2f} MW")