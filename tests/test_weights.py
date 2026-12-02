"""Tests for ashes_fg.asic.weights (no ASHES install or layout files needed)."""
import json

import pytest

from ashes_fg.asic.weights import WeightsError, apply_weights


class FakeVMM:
    """Stands in for a generated programmable cell: only weight_shape/weights matter."""
    def __init__(self, dim):
        self.weight_shape = (4 * dim[0], 2 * dim[1])
        self.weights = None


class FakeTA:
    def __init__(self, dim):
        self.weight_shape = (2 * dim[0], 1 * dim[1])
        self.weights = None


class NotProgrammable:
    pass


def design():
    """Namespace shaped like Trail.py after exec: VMMs 16x8, TAs 8x1, plus other objects."""
    return {"VMMs": FakeVMM([4, 4]), "TAs": FakeTA([4, 1]), "outerPins": NotProgrammable(), "i": 7}


def good_weights():
    return {"VMMs": [[0.1 * c for c in range(8)] for _ in range(16)], "TAs": [[1e-6] for _ in range(8)]}


def write(tmp_path, obj, raw=None):
    p = tmp_path / "weights.json"
    p.write_text(raw if raw is not None else json.dumps(obj))
    return p


def errors_of(tmp_path, obj=None, raw=None, ns=None):
    ns = ns or design()
    with pytest.raises(WeightsError) as e:
        apply_weights(ns, write(tmp_path, obj, raw))
    for name in ("VMMs", "TAs"):
        assert ns[name].weights is None, "no instance may be modified when there are errors"
    return str(e.value)


# --- valid input --------------------------------------------------------------

def test_valid_weights_are_attached(tmp_path):
    ns = design()
    shapes = apply_weights(ns, write(tmp_path, good_weights()))
    assert shapes == {"VMMs": (16, 8), "TAs": (8, 1)}
    assert ns["VMMs"].weights[0][1] == pytest.approx(0.1)
    assert ns["TAs"].weights == [[1e-6]] * 8


def test_integers_become_floats(tmp_path):
    w = good_weights()
    w["TAs"] = [[1] for _ in range(8)]
    ns = design()
    apply_weights(ns, write(tmp_path, w))
    assert all(isinstance(r[0], float) for r in ns["TAs"].weights)


def test_non_programmable_objects_are_ignored(tmp_path):
    ns = design()
    apply_weights(ns, write(tmp_path, good_weights()))  # outerPins, i need no entry


# --- invalid input: each must stop with a specific message --------------------

def test_missing_entry(tmp_path):
    w = good_weights(); del w["TAs"]
    assert "'TAs' (FakeTA) has no weights entry; expected 8 rows x 1 values" in errors_of(tmp_path, w)


def test_unknown_name_with_suggestion(tmp_path):
    w = good_weights(); w["VMM"] = w.pop("VMMs")
    msg = errors_of(tmp_path, w)
    assert "'VMM' is not a programmable cell in the design (did you mean 'VMMs'?)" in msg
    assert "'VMMs' (FakeVMM) has no weights entry" in msg


def test_wrong_row_count(tmp_path):
    w = good_weights(); w["VMMs"] = w["VMMs"][:15]
    assert "'VMMs': expected 16 rows, got 15" in errors_of(tmp_path, w)


def test_ragged_row(tmp_path):
    w = good_weights(); w["VMMs"][3] = w["VMMs"][3][:7]
    assert "'VMMs' row 3: expected 8 values, got 7" in errors_of(tmp_path, w)


def test_flat_list_instead_of_rows(tmp_path):
    w = good_weights(); w["TAs"] = [1e-6] * 8
    assert "'TAs': expected a list of 8 rows, each a list of 1 numbers" in errors_of(tmp_path, w)


def test_string_value(tmp_path):
    w = good_weights(); w["VMMs"][2][5] = "abc"
    assert "'VMMs'[2][5]: 'abc' is not a finite number" in errors_of(tmp_path, w)


def test_null_value(tmp_path):
    w = good_weights(); w["TAs"][0][0] = None
    assert "'TAs'[0][0]: None is not a finite number" in errors_of(tmp_path, w)


def test_boolean_value(tmp_path):
    w = good_weights(); w["TAs"][1][0] = True
    assert "'TAs'[1][0]: True is not a finite number" in errors_of(tmp_path, w)


def test_nan_value(tmp_path):
    raw = json.dumps(good_weights()).replace("1e-06", "NaN", 1)
    assert "is not a finite number" in errors_of(tmp_path, raw=raw)


def test_top_level_not_object(tmp_path):
    assert "must contain a JSON object keyed by instance name, not list" in errors_of(tmp_path, [1, 2])


def test_invalid_json(tmp_path):
    assert "is not valid JSON (line 1" in errors_of(tmp_path, raw='{"VMMs": [[1, 2]')


def test_file_not_found(tmp_path):
    with pytest.raises(WeightsError, match="Weights file not found"):
        apply_weights(design(), tmp_path / "nope.json")


def test_all_problems_reported_together(tmp_path):
    w = good_weights(); del w["TAs"]; w["VMMs"][0][0] = "x"
    msg = errors_of(tmp_path, w)
    assert msg.startswith("2 problem(s)")


def test_same_instance_under_two_names(tmp_path):
    ns = design(); ns["alias"] = ns["VMMs"]
    with pytest.raises(WeightsError, match="bound to two names"):
        apply_weights(ns, write(tmp_path, good_weights()))


# --- synthesis_settings.json switch ------------------------------------------

from ashes_fg.asic.weights import apply_weights_from_settings


def test_settings_absent_means_off(tmp_path):
    settings, ns = {"process": "sky_130nm"}, design()
    assert apply_weights_from_settings(settings, ns, tmp_path) is None
    assert settings == {"process": "sky_130nm"}
    assert ns["VMMs"].weights is None


def test_settings_off_removes_keys(tmp_path):
    settings = {"process": "sky_130nm", "apply_weights": 0, "weights_file": "w.json"}
    assert apply_weights_from_settings(settings, design(), tmp_path) is None
    assert settings == {"process": "sky_130nm"}  # safe to pass to compile(**settings)


def test_settings_on_applies_relative_to_project_dir(tmp_path):
    write(tmp_path, good_weights())  # tmp_path / "weights.json"
    settings, ns = {"apply_weights": 1, "weights_file": "weights.json"}, design()
    assert apply_weights_from_settings(settings, ns, tmp_path) == {"VMMs": (16, 8), "TAs": (8, 1)}
    assert settings == {}
    assert ns["TAs"].weights == [[1e-6]] * 8


@pytest.mark.parametrize("flag", [2, -1, "1", True, None])
def test_settings_flag_must_be_0_or_1(tmp_path, flag):
    with pytest.raises(WeightsError, match="apply_weights must be 0 or 1"):
        apply_weights_from_settings({"apply_weights": flag}, design(), tmp_path)


def test_settings_on_without_file(tmp_path):
    with pytest.raises(WeightsError, match="no weights_file is set"):
        apply_weights_from_settings({"apply_weights": 1}, design(), tmp_path)
