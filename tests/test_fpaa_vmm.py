import pytest
from ashes_fg.asic.weights import WeightsError
from ashes_fg.fpaa.vmm import vmm_target_string


def parse(s):
    return [v if v == "X" else float(v) for v in s.split(",")]


def test_full_4x4_is_input_major():
    w = [[(10 * j + i + 1) * 1e-9 for i in range(4)] for j in range(4)]  # w[out][in]
    vals = parse(vmm_target_string(w))
    assert len(vals) == 16
    for i in range(4):
        for j in range(4):
            assert vals[4 * i + j] == pytest.approx(w[j][i])


def test_4x2_matches_vm_test_2c():
    # Same pattern as the VM's vmm_x test: w[out][in] = (10*out + in + 1) nA
    w = [[(10 * j + i + 1) * 1e-9 for i in range(2)] for j in range(4)]
    vm_2c = ("1.00e-09,1.10e-08,2.10e-08,3.10e-08,2.00e-09,1.20e-08,2.20e-08,3.20e-08,"
             "X,X,X,X,X,X,X,X")
    got, expected = parse(vmm_target_string(w)), parse(vm_2c)
    assert [v == "X" for v in got] == [v == "X" for v in expected]
    for g, e in zip(got, expected):
        if e != "X":
            assert g == pytest.approx(e)


def test_user_x_lands_in_the_right_slot():
    w = [[1e-9, "X"],
         [2e-9, 3e-9]]               # w[0][1] = input 1 -> output 0
    vals = parse(vmm_target_string(w))
    assert vals[4 * 1 + 0] == "X"
    assert vals[0] == pytest.approx(1e-9)


def test_exact_text_for_single_weight():
    assert vmm_target_string([[1e-9]]) == "1e-09," + ",".join(["X"] * 15)


@pytest.mark.parametrize("w", [
    [[1e-9] * 5],                    # 5 inputs
    [[1e-9]] * 5,                    # 5 outputs
])
def test_too_big_is_rejected(w):
    with pytest.raises(WeightsError, match="do not fit"):
        vmm_target_string(w)


@pytest.mark.parametrize("w", [
    [[1e-9, 2e-9], [3e-9]],          # uneven rows
    [[1e-9, "x"]],                   # lowercase x
    [],                              # empty
])
def test_bad_matrices_are_rejected(w):
    with pytest.raises(WeightsError):
        vmm_target_string(w)
