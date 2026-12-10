"""Helpers for writing VMM weights into FPAA BLIF attributes."""
from ashes_fg.asic.weights import DONT_CARE, WeightsError, check_matrix


def vmm_target_string(weights, n_in=4, n_out=4):
    """Return the comma-separated target list for an n_in x n_out FPAA VMM block.

    ``weights[output][input]`` holds currents in amps or "X" (don't care).
    The FPAA list is input-major: entry ``n_out*i + j`` is the weight from
    input i to output j. Inputs/outputs the matrix does not use are "X".
    """
    if not isinstance(weights, list) or not weights or not isinstance(weights[0], list):
        raise WeightsError("VMM weights must be a non-empty list of rows")
    outputs, inputs = len(weights), len(weights[0])
    errors = check_matrix("vmm weights", weights, (outputs, inputs))
    if outputs > n_out or inputs > n_in:
        errors.append(f"{outputs}x{inputs} weights (outputs x inputs) do not fit a "
                      f"{n_in}-input, {n_out}-output VMM block")
    if errors:
        raise WeightsError("; ".join(errors))

    entries = []
    for i in range(n_in):            # input-major: one group per input
        for j in range(n_out):       # position in the group = output
            if i < inputs and j < outputs:
                v = weights[j][i]    # transpose: our matrix is [output][input]
                entries.append(DONT_CARE if v == DONT_CARE else repr(float(v)))
            else:
                entries.append(DONT_CARE)   # slot the matrix does not use
    return ",".join(entries)
