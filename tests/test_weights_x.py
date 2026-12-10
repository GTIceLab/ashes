from ashes_fg.asic.weights import check_matrix, DONT_CARE


def test_dont_care_symbol_is_capital_x():
    assert DONT_CARE == "X"


def test_x_mixed_with_numbers_is_valid():
    assert check_matrix("v", [[1e-9, "X"], ["X", 2e-9]], (2, 2)) == []


def test_all_x_is_valid():
    assert check_matrix("v", [["X", "X"], ["X", "X"]], (2, 2)) == []


def test_lowercase_x_is_rejected_with_clear_message():
    errors = check_matrix("v", [[1e-9, "x"]], (1, 2))
    assert len(errors) == 1
    assert "'x'" in errors[0] and '"X"' in errors[0]


def test_other_non_numbers_are_still_rejected():
    for bad in ["Y", "", "1e-9", None, True]:
        assert check_matrix("v", [[bad]], (1, 1)), f"{bad!r} should be rejected"
