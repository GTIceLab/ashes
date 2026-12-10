"""Load user-defined FG weights and attach them to programmable cell instances.

A programmable cell is any instance whose class defines ``weight_shape``
(emitted by ``ashes cells generate``: rows = drain lines, cols = gate lines).
The user's weights file is a JSON object keyed by the variable names used in
the Python design, e.g. for Trail.py::

    {
      "VMMs": [[...8 values...], ... 16 rows ...],
      "TAs":  [[1e-6], [1e-6], ... 8 rows ...]
    }

Entry [r][c] is drain line r x gate line c; [0][0] is the top-left device.
Values are currents in amps. There are no defaults: every programmable instance must have an entry.
"""
import difflib
import json
import math
from pathlib import Path


class WeightsError(ValueError):
    """Raised when the weights file is missing, malformed, or does not match the design."""


def find_programmable(namespace):
    """Return {variable_name: cell} for every programmable cell bound to a top-level name."""
    found, seen = {}, {}
    for name, obj in namespace.items():
        if name.startswith("_") or not hasattr(obj, "weight_shape"):
            continue
        if id(obj) in seen:
            raise WeightsError(
                f"Cell instance is bound to two names, '{seen[id(obj)]}' and '{name}'; "
                "use one name per instance so its weights entry is unambiguous."
            )
        seen[id(obj)] = name
        found[name] = obj
    return found


def load_weights_file(path):
    """Read and parse the weights JSON file. Returns a dict."""
    path = Path(path)
    if not path.is_file():
        raise WeightsError(f"Weights file not found: {path}")
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise WeightsError(f"{path} is not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}") from None
    if not isinstance(data, dict):
        raise WeightsError(f"{path} must contain a JSON object keyed by instance name, not {type(data).__name__}")
    return data


DONT_CARE = "X"  # weight entry meaning "unused FG, program it off"


def _is_weight(v):
    return v == DONT_CARE or _is_number(v)


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_matrix(name, value, shape):
    """Return a list of error strings (empty if value is a valid rows x cols matrix)."""
    rows, cols = shape
    if not isinstance(value, list) or not all(isinstance(r, list) for r in value):
        return [f"'{name}': expected a list of {rows} rows, each a list of {cols} numbers"]
    errors = []
    if len(value) != rows:
        errors.append(f"'{name}': expected {rows} rows, got {len(value)}")
    for r, row in enumerate(value):
        if len(row) != cols:
            errors.append(f"'{name}' row {r}: expected {cols} values, got {len(row)}")
        for c, v in enumerate(row):
            if not _is_weight(v):
                errors.append(f"'{name}'[{r}][{c}]: {v!r} is not a finite number or \"X\"")
    return errors


def apply_weights(namespace, weights_path):
    """Validate the weights file against the design and set ``cell.weights`` on each instance.

    All problems are collected and reported together. If any are found, no
    instance is modified. Returns {name: (rows, cols)} for the instances set.
    """
    cells = find_programmable(namespace)
    data = load_weights_file(weights_path)

    errors = []
    for name in sorted(set(data) - set(cells)):
        hint = difflib.get_close_matches(name, list(cells), n=1)
        errors.append(f"'{name}' is not a programmable cell in the design"
                      + (f" (did you mean '{hint[0]}'?)" if hint else ""))
    for name, cell in cells.items():
        shape = tuple(cell.weight_shape)
        if name not in data:
            errors.append(f"'{name}' ({type(cell).__name__}) has no weights entry; "
                          f"expected {shape[0]} rows x {shape[1]} values")
        else:
            errors.extend(check_matrix(name, data[name], shape))

    if errors:
        raise WeightsError(f"{len(errors)} problem(s) in {weights_path}:\n  - " + "\n  - ".join(errors))

    for name, cell in cells.items():
        cell.weights = [[float(v) for v in row] for row in data[name]]
    return {name: tuple(cell.weight_shape) for name, cell in cells.items()}


def apply_weights_from_settings(settings, namespace, project_dir):
    """Handle the ``apply_weights`` and ``weights_file`` keys of synthesis_settings.json.

    Both keys are removed from ``settings``, because they are not compile()
    arguments. ``weights_file`` is relative to the design's folder.
    Returns {name: (rows, cols)} if weights were applied, or None if
    ``apply_weights`` is 0 or absent.
    """
    flag = settings.pop("apply_weights", 0)
    weights_file = settings.pop("weights_file", None)
    if isinstance(flag, bool) or flag not in (0, 1):
        raise WeightsError(f"apply_weights must be 0 or 1, got {flag!r}")
    if flag == 0:
        return None
    if not weights_file:
        raise WeightsError("apply_weights is 1 but no weights_file is set in synthesis_settings.json")
    return apply_weights(namespace, Path(project_dir) / weights_file)
