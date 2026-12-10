"""CLI smoke tests for vesta-mcp."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from vesta_mcp.cli import main

NACL_CIF = """\
data_NaCl
_cell_length_a    5.6402
_cell_length_b    5.6402
_cell_length_c    5.6402
_cell_angle_alpha 90
_cell_angle_beta  90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'F m -3 m'
_symmetry_Int_Tables_number 225
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
Na1 Na 0.0 0.0 0.0
Cl1 Cl 0.5 0.5 0.5
"""

HAS_LOCAL_VESTA = Path(r"D:\VESTA\VESTA.exe").is_file() or bool(os.environ.get("VESTA_PATH"))


def test_cli_modeling_and_serve_placeholder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")

    assert main(["inspect", str(in_cif), "--json"]) == 0
    inspected = json.loads(capsys.readouterr().out)
    assert inspected["formula"] == "NaCl"
    assert inspected["num_atoms"] == 8

    sup_out = tmp_path / "nacl_211.vasp"
    assert main(["supercell", str(in_cif), str(sup_out), "-s", "2,1,1", "--json"]) == 0
    sup_data = json.loads(capsys.readouterr().out)
    assert sup_data["final_atoms"] == 16
    assert sup_out.is_file()

    slab_out = tmp_path / "nacl_100.vasp"
    assert (
        main(
            [
                "slab",
                str(in_cif),
                str(slab_out),
                "-m",
                "1,0,0",
                "--min-slab",
                "6",
                "--min-vacuum",
                "10",
                "--json",
            ]
        )
        == 0
    )
    slab_data = json.loads(capsys.readouterr().out)
    assert slab_data["num_atoms"] > 0
    assert slab_out.is_file()

    vac_out = tmp_path / "nacl_vac.vasp"
    assert main(["vacuum", str(slab_out), str(vac_out), "-v", "18", "--json"]) == 0
    vac_data = json.loads(capsys.readouterr().out)
    assert vac_data["vacuum"] == 18.0
    assert vac_out.is_file()

    assert main(["serve", "--json"]) == 2
    serve_data = json.loads(capsys.readouterr().out)
    assert serve_data["phase"] == 2
    assert serve_data["ok"] is False


@pytest.mark.skipif(not HAS_LOCAL_VESTA, reason="Local VESTA executable not available")
def test_cli_real_vesta_doctor_convert_render(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")

    assert main(["doctor", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["ok"] is True

    out_xyz = tmp_path / "nacl.xyz"
    assert main(["convert", str(in_cif), str(out_xyz), "--json"]) == 0
    conv = json.loads(capsys.readouterr().out)
    assert conv["ok"] is True
    assert out_xyz.is_file()

    out_png = tmp_path / "nacl.png"
    assert main(["render", str(in_cif), str(out_png), "--scale", "1.2", "--json"]) == 0
    ren = json.loads(capsys.readouterr().out)
    assert ren["ok"] is True
    assert ren["used_temp_vesta"] is True
    assert out_png.is_file()
