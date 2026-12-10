"""Unit tests for vesta_mcp.modeling using synthetic standard crystal structures."""

from __future__ import annotations

from pathlib import Path

import pytest
from ase import Atoms
from ase.build import bulk
from ase.io import write as ase_write

from vesta_mcp.modeling import (
    add_vacuum,
    build_slab,
    build_supercell,
    inspect_structure,
    parse_miller,
    parse_scaling,
)


@pytest.fixture()
def si_cif(tmp_path: Path) -> Path:
    path = tmp_path / "si.cif"
    ase_write(path, bulk("Si", "diamond", a=5.431, cubic=True))
    return path


def test_inspect_structure_nacl(nacl_cif: Path) -> None:
    info = inspect_structure(nacl_cif)
    assert info["formula"] == "NaCl"
    assert info["num_atoms"] == 8
    assert info["composition"] == {"Cl": 4, "Na": 4}
    assert info["lattice"]["a"] == pytest.approx(5.6402, abs=1e-4)
    assert info["volume"] == pytest.approx(5.6402**3, rel=1e-4)
    assert info["space_group"]["number"] == 225


def test_inspect_structure_non_periodic_xyz(tmp_path: Path) -> None:
    xyz = tmp_path / "h2o.xyz"
    xyz.write_text("3\nwater\nO 0 0 0\nH 0.757 0.586 0\nH -0.757 0.586 0\n", encoding="utf-8")
    info = inspect_structure(xyz)
    assert info["num_atoms"] == 3
    assert info["composition"] == {"H": 2, "O": 1}
    assert info["lattice"] is None
    assert info["space_group"] is None


def test_build_supercell_diagonal_and_matrix(si_cif: Path, tmp_path: Path) -> None:
    out_diag = tmp_path / "si_221.vasp"
    res_diag = build_supercell(si_cif, out_diag, "2,2,1")
    assert out_diag.is_file()
    assert res_diag["initial_atoms"] == 8
    assert res_diag["final_atoms"] == 32
    assert res_diag["lattice"]["a"] == pytest.approx(5.431 * 2, abs=1e-3)
    assert res_diag["lattice"]["c"] == pytest.approx(5.431, abs=1e-3)

    out_mat = tmp_path / "si_mat.cif"
    res_mat = build_supercell(si_cif, out_mat, [[1, 1, 0], [1, -1, 0], [0, 0, 1]])
    assert out_mat.is_file()
    assert res_mat["final_atoms"] == 16  # |det| = 2

    xyz = tmp_path / "si.xyz"
    build_supercell(si_cif, xyz, "1,1,1")
    assert inspect_structure(xyz)["space_group"]["number"] == 227
    assert build_supercell(xyz, tmp_path / "POSCAR", "2,1,1")["final_atoms"] == 16


def test_parse_scaling_validation() -> None:
    assert parse_scaling("2x2x1") == [2, 2, 1]
    assert parse_scaling("[[2,0,0],[0,2,0],[0,0,1]]") == [[2, 0, 0], [0, 2, 0], [0, 0, 1]]
    with pytest.raises(ValueError):
        parse_scaling("2,0,1")
    with pytest.raises(ValueError):
        parse_scaling([[1, 0, 0], [1, 0, 0], [0, 0, 1]])
    with pytest.raises(ValueError, match="integers"):
        parse_scaling("[[1.5,0,0],[0,1,0],[0,0,1]]")


def test_build_slab_si_111(si_cif: Path, tmp_path: Path) -> None:
    out_slab = tmp_path / "si_111.vasp"
    res = build_slab(si_cif, out_slab, miller="1,1,1", min_slab_size=8.0, min_vacuum_size=12.0)
    assert out_slab.is_file()
    assert res["miller"] == [1, 1, 1]
    assert res["num_atoms"] > 0
    assert res["lattice"]["c"] >= 18.0
    reloaded = inspect_structure(out_slab)
    assert reloaded["num_atoms"] == res["num_atoms"]


def test_parse_miller_validation() -> None:
    assert parse_miller("1, 0, 0") == (1, 0, 0)
    with pytest.raises(ValueError):
        parse_miller("0,0,0")
    with pytest.raises(ValueError, match="integers"):
        parse_miller([1.5, 0, 0])


@pytest.mark.parametrize("scaling", [[True, 1, 1], [[True, 0, 0], [0, 1, 0], [0, 0, 1]], 2])
def test_scaling_rejects_non_integer_factors(scaling: object) -> None:
    with pytest.raises(ValueError, match="scaling|integers"):
        parse_scaling(scaling)


@pytest.mark.parametrize(
    ("operation", "args"),
    [(build_supercell, ([1, 1, 1],)), (build_slab, ([1, 0, 0],)), (add_vacuum, (10,))],
)
def test_modeling_paths(operation, args, si_cif: Path, tmp_path: Path) -> None:
    empty = tmp_path / "empty.cif"
    empty.touch()
    invalid = tmp_path / "unused" / "out.unsupported"
    with pytest.raises(ValueError, match="empty"):
        operation(empty, invalid, *args)
    with pytest.raises(ValueError, match="Unsupported structure output format"):
        operation(si_cif, invalid, *args)
    assert not invalid.parent.exists()
    original = si_cif.read_bytes()
    with pytest.raises(ValueError, match="different files"):
        operation(si_cif, si_cif, *args)
    assert si_cif.read_bytes() == original


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"miller": [0, 0, 0]}, "Miller index"),
        ({"min_slab_size": 0}, "min_slab_size"),
        ({"min_vacuum_size": -1}, "min_vacuum_size"),
        ({"shift_index": 0.5}, "shift_index"),
    ],
)
def test_slab_rejects_invalid_parameters(kwargs: dict, message: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=message):
        build_slab(tmp_path / "in.cif", tmp_path / "out.cif", **({"miller": [1, 0, 0]} | kwargs))


def test_add_vacuum_centers_layer(tmp_path: Path) -> None:
    # Build a 2D buckled bilayer (thickness = 1.0 A) in a tight 4.0 A box along z.
    atoms = Atoms(
        symbols=["Si", "Si"],
        positions=[[0.0, 0.0, 0.5], [1.9, 1.1, 1.5]],
        cell=[[3.8, 0.0, 0.0], [1.9, 3.29, 0.0], [0.0, 0.0, 4.0]],
        pbc=True,
    )
    in_path = tmp_path / "layer.vasp"
    out_path = tmp_path / "layer_vac.vasp"
    ase_write(str(in_path), atoms, format="vasp")

    res = add_vacuum(in_path, out_path, vacuum=15.0, axis=2)
    assert out_path.is_file()
    # Expected c = thickness (1.0 A) + total vacuum (15.0 A) = 16.0 A.
    assert res["lattice"]["c"] == pytest.approx(16.0, abs=1e-3)

    with pytest.raises(ValueError):
        add_vacuum(in_path, out_path, vacuum=-2.0)
    with pytest.raises(ValueError):
        add_vacuum(in_path, out_path, vacuum=10.0, axis=3)
    with pytest.raises(ValueError, match="axis"):
        add_vacuum(in_path, out_path, vacuum=10.0, axis=2.0)
