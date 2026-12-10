from pathlib import Path

import pytest
from pymatgen.core import Lattice, Structure

from vesta_mcp.locator import find_vesta


@pytest.fixture
def requires_vesta() -> None:
    try:
        find_vesta()
    except FileNotFoundError as exc:
        pytest.skip(str(exc))


@pytest.fixture
def nacl_cif(tmp_path: Path) -> Path:
    path = tmp_path / "nacl.cif"
    nacl = Structure.from_spacegroup(
        "Fm-3m", Lattice.cubic(5.6402), ["Na", "Cl"], [[0, 0, 0], [0.5, 0.5, 0.5]]
    )
    nacl.to(filename=path)
    return path
