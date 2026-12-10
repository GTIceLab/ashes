import pytest
import ashes_fg.class_lib as lib
from ashes_fg.fpaa.ir import Module
from ashes_fg.fpaa.py2blif import emit_py_to_blif
from ashes_fg.fpaa.vmm import vmm_target_string

W42 = [[(10 * j + i + 1) * 1e-9 for i in range(2)] for j in range(4)]  # 4 out x 2 in


def build_design(weights=W42, n_inputs=4):
    lib.vmm4x4.count = 0
    top = Module(name="vmm_py")
    ins = [lib.inpad(pad_number=p).build(top) for p in range(1, n_inputs + 1)]
    outs = lib.vmm4x4(input=ins, vmm4x4_weights=weights).build(top)
    for k, net in enumerate(outs):
        lib.outpad(net, pad_number=5 + k).build(top)
    return top, outs


def test_build_returns_four_named_outputs():
    _, outs = build_design()
    assert [n.name for n in outs] == [f"net_vmm4x4_0_out{j}" for j in range(4)]


def test_blif_subckt_line_matches_backend_format():
    top, _ = build_design()
    blif = emit_py_to_blif(top, "vmm_py")
    line = next(l for l in blif.splitlines() if l.startswith(".subckt vmm4x4"))
    for i in range(4):
        assert f"in[{i}]=net_inpad_{i + 1}" in line
        assert f"out[{i}]=net_vmm4x4_0_out{i}" in line
    assert line.endswith(" #vmm4x4_target =" + vmm_target_string(W42))


def test_blif_is_identical_between_runs():
    a = emit_py_to_blif(build_design()[0], "vmm_py")
    b = emit_py_to_blif(build_design()[0], "vmm_py")
    assert a == b


def test_fix_loc_only_written_when_enabled():
    top = Module(name="t")
    ins = [lib.inpad(pad_number=1).build(top)]
    lib.vmm4x4(input=ins, vmm4x4_weights=[[1e-9]], fix_loc=[1, 3, 2]).build(top)
    assert "fix_loc_x =3" in emit_py_to_blif(top, "t")
    assert "fix_loc" not in emit_py_to_blif(build_design()[0], "vmm_py")


def test_more_weight_columns_than_inputs_is_rejected():
    w = [[1e-9, 1e-9, 1e-9]] * 4            # 3 input columns
    with pytest.raises(ValueError, match="only 2 inputs"):
        build_design(weights=w, n_inputs=2)


def test_five_inputs_is_rejected():
    top = Module(name="t")
    ins = [lib.inpad(pad_number=p).build(top) for p in range(1, 6)]
    with pytest.raises(ValueError, match="1 to 4 inputs"):
        lib.vmm4x4(input=ins, vmm4x4_weights=[[1e-9]])


def test_default_names_are_unique():
    top = Module(name="t")
    ins = [lib.inpad(pad_number=1).build(top)]
    a = lib.vmm4x4(input=ins, vmm4x4_weights=[[1e-9]])
    b = lib.vmm4x4(input=ins, vmm4x4_weights=[[1e-9]])
    assert a.name != b.name
