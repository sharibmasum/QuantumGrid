import numpy as np
from scipy.optimize import minimize
from qiskit.primitives import StatevectorEstimator, StatevectorSampler

def run_qaoa(circuit, cost_op, shots=1000, seed=42):
    estimator = StatevectorEstimator()
    sampler = StatevectorSampler(seed=seed)

    def expected_cost(params):
        job = estimator.run([(circuit, cost_op, params)])
        return job.result()[0].data.evs

    def cost_from_bitstring(bitstring, cost):
            total_cost = 0.0
            
            # Iterate through every term in H_C = sum(Q_ij * Z_i * Z_j) + sum(b_i * Z_i)
            for pauli_str, coeff in cost.to_list():
                term_value = 1.0
                
                # Qiskit uses right-to-left (little-endian) indexing for qubits
                for idx, char in enumerate(reversed(pauli_str)):
                    if char == 'Z':
                        # Map bit '0' -> +1 and bit '1' -> -1
                        bit = bitstring[-(idx + 1)]
                        spin = -1.0 if bit == '1' else 1.0
                        term_value *= spin
                        
                # Multiply by the coefficient and accumulate into the total cost
                total_cost += coeff.real * term_value
                
            return total_cost        

    x0 = np.random.default_rng(seed).uniform(0, np.pi, circuit.num_parameters)
    result = minimize(expected_cost, x0, method="COBYLA")

    bound = circuit.assign_parameters(result.x)
    bound.measure_all()
    counts = sampler.run([bound], shots=shots).result()[0].data.meas.get_counts()
    best_bitstring = min(counts, key=lambda bs: cost_from_bitstring(bs, cost_op))
    return best_bitstring, result.fun