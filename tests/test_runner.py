"""Unit and real local VESTA integration tests for vesta_mcp.runner."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from vesta_mcp.runner import (
    _PNG_IEND,
    _PNG_MAGIC,
    convert_structure,
    patch_vesta_scene,
    render_image,
)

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

MINIMAL_VESTA_SCENE = """\
#VESTA_FORMAT_VERSION 3.5.4
SCENE
 1.000000  0.000000  0.000000  0.000000
 0.000000  1.000000  0.000000  0.000000
 0.000000  0.000000  1.000000  0.000000
 0.000000  0.000000  0.000000  1.000000
  0.000   0.000
  0.000
  1.000
HBOND 0 2
"""

HAS_LOCAL_VESTA = Path(r"D:\VESTA\VESTA.exe").is_file() or bool(os.environ.get("VESTA_PATH"))


def _running_vesta_pids() -> set[int]:
    if os.name != "nt":
        return set()
    proc = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq VESTA.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        check=False,
    )
    pids: set[int] = set()
    for line in proc.stdout.splitlines():
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) >= 2 and parts[0].lower() == "vesta.exe" and parts[1].isdigit():
            pids.add(int(parts[1]))
    return pids


def test_patch_vesta_scene_rotates_and_scales() -> None:
    patched = patch_vesta_scene(MINIMAL_VESTA_SCENE, rotate_z=90.0, scale=1.75)
    lines = patched.splitlines()
    scene_i = lines.index("SCENE")
    row0 = [float(x) for x in lines[scene_i + 1].split()]
    row1 = [float(x) for x in lines[scene_i + 2].split()]
    row2 = [float(x) for x in lines[scene_i + 3].split()]
    assert row0[:3] == pytest.approx([0.0, -1.0, 0.0], abs=1e-5)
    assert row1[:3] == pytest.approx([1.0, 0.0, 0.0], abs=1e-5)
    assert row2[:3] == pytest.approx([0.0, 0.0, 1.0], abs=1e-5)
    assert float(lines[scene_i + 7].strip()) == pytest.approx(1.75, abs=1e-3)


def test_patch_vesta_scene_errors() -> None:
    with pytest.raises(ValueError):
        patch_vesta_scene("no scene here", scale=1.2)
    with pytest.raises(ValueError):
        patch_vesta_scene(MINIMAL_VESTA_SCENE, scale=0)


def test_convert_structure_validation_and_timeout(tmp_path: Path) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")
    fake_exe = tmp_path / "VESTA.exe"
    fake_exe.write_bytes(b"")

    with pytest.raises(ValueError):
        convert_structure(in_cif, in_cif, vesta_path=fake_exe)

    fake_proc = MagicMock()
    fake_proc.poll.return_value = None
    fake_proc.communicate.side_effect = subprocess.TimeoutExpired(cmd=[str(fake_exe)], timeout=1.0)
    with patch("vesta_mcp.runner.subprocess.Popen", return_value=fake_proc):
        res = convert_structure(in_cif, tmp_path / "out.vasp", vesta_path=fake_exe, timeout=1.0)

    assert not res.ok
    assert res.returncode is None
    assert "timed out" in res.message
    fake_proc.terminate.assert_called_once()

    existing = tmp_path / "out.vasp"
    existing.write_bytes(b"previous output")
    fake_proc.communicate.side_effect = None
    fake_proc.communicate.return_value = ("", "")
    fake_proc.returncode = 4294967295
    with patch("vesta_mcp.runner.subprocess.Popen", return_value=fake_proc):
        assert not convert_structure(in_cif, existing, vesta_path=fake_exe).ok
    assert existing.read_bytes() == b"previous output"


def test_render_image_rejects_non_png(tmp_path: Path) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")
    with pytest.raises(ValueError, match=r"\.png"):
        render_image(in_cif, tmp_path / "out.jpg")


@pytest.mark.skipif(not HAS_LOCAL_VESTA, reason="Local VESTA executable not available")
def test_real_vesta_convert_formats(tmp_path: Path) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")

    for name in ("out.cif", "out.vasp", "out.xyz", "out.vesta"):
        out_file = tmp_path / name
        res = convert_structure(in_cif, out_file, timeout=20.0)
        assert res.ok, res.message
        assert out_file.is_file()
        assert out_file.stat().st_size == res.output_bytes > 0
        print(f"{name}: {res.output_bytes} bytes, exit {res.returncode}")

    assert "#VESTA_FORMAT_VERSION" in (tmp_path / "out.vesta").read_text(encoding="utf-8")


@pytest.mark.skipif(not HAS_LOCAL_VESTA, reason="Local VESTA executable not available")
def test_real_vesta_render_default_and_rotated_no_leaked_process(tmp_path: Path) -> None:
    in_cif = tmp_path / "nacl.cif"
    in_cif.write_text(NACL_CIF, encoding="utf-8")

    pids_before = _running_vesta_pids()

    png_default = tmp_path / "nacl_default.png"
    res1 = render_image(in_cif, png_default, timeout=20.0)
    assert res1.ok, res1.message
    assert not res1.used_temp_vesta
    raw1 = png_default.read_bytes()
    assert raw1.startswith(_PNG_MAGIC)
    assert raw1.endswith(_PNG_IEND)

    png_rotated = tmp_path / "nacl_rotated.png"
    res2 = render_image(
        in_cif,
        png_rotated,
        rotate_x=25.0,
        rotate_y=35.0,
        scale=1.3,
        timeout=20.0,
    )
    assert res2.ok, res2.message
    assert res2.used_temp_vesta
    raw2 = png_rotated.read_bytes()
    assert raw2.startswith(_PNG_MAGIC)
    assert raw2.endswith(_PNG_IEND)
    assert raw1 != raw2

    template = tmp_path / "template.vesta"
    assert convert_structure(in_cif, template).ok
    original = template.read_bytes()
    png_template = tmp_path / "template.png"
    res3 = render_image(template, png_template, rotate_z=45.0)
    assert res3.ok, res3.message
    assert png_template.read_bytes().endswith(_PNG_IEND)
    assert template.read_bytes() == original

    pids_after = _running_vesta_pids()
    leaked = pids_after - pids_before
    assert not leaked, f"Leaked VESTA process PIDs: {leaked}"
    print(f"PNG default/rotated/template: {len(raw1)}/{len(raw2)}/{res3.output_bytes} bytes; new PIDs: {leaked}")
