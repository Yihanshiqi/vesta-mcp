"""Crystal structure inspection and common modeling operations via ASE and pymatgen."""

from __future__ import annotations

import json
import math
import operator
import re
import tempfile
from collections import Counter
from collections.abc import Sequence
from numbers import Real
from pathlib import Path
from typing import Any

import numpy as np
from ase import Atoms
from ase.io import read as ase_read
from ase.io import write as ase_write
from ase.io.formats import UnknownFileTypeError, filetype, get_ioformat
from pymatgen.core import Structure
from pymatgen.io.ase import AseAtomsAdaptor
from pymatgen.symmetry.analyzer import SpacegroupAnalyzer, SymmetryUndeterminedError


def _input_file(input_path: str | Path) -> Path:
    path = Path(input_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Structure file not found: {path}")
    if not path.stat().st_size:
        raise ValueError(f"Structure file is empty: {path}")
    return path


def _read_atoms(path: Path) -> Atoms:
    try:
        atoms = ase_read(str(path), do_not_split_by_at_sign=True)
    except (UnknownFileTypeError, ValueError, EOFError, IndexError, StopIteration) as exc:
        raise ValueError(f"Cannot read structure file {path}: {exc or type(exc).__name__}") from exc
    if not len(atoms):
        raise ValueError(f"Structure contains no atoms: {path}")
    return atoms


def _load_structure(path: Path) -> Structure:
    try:
        struct = Structure.from_file(str(path))
    except ValueError:
        atoms = _read_atoms(path)
        if not atoms.pbc.any() or atoms.cell.rank != 3 or abs(atoms.cell.volume) < 1e-8:
            raise ValueError(f"Structure has no periodic lattice: {path}")
        struct = AseAtomsAdaptor.get_structure(atoms)
    if not len(struct):
        raise ValueError(f"Structure contains no atoms: {path}")
    return struct


def _write_structure(struct: Structure, input_path: Path, output_path: str | Path) -> Path:
    out_path = Path(output_path).resolve()
    if out_path == input_path or (out_path.is_file() and out_path.samefile(input_path)):
        raise ValueError("Input and output must be different files.")
    if out_path.is_dir():
        raise ValueError(f"Structure output path is a directory: {out_path}")
    suffix = out_path.suffix.lower()
    ase_format = None
    if suffix == ".vasp" or out_path.name.upper().startswith(("POSCAR", "CONTCAR")):
        fmt = "poscar"
    elif suffix in {".cif", ".json", ".xsf", ".cssr", ".yaml", ".yml"}:
        fmt = "yaml" if suffix == ".yml" else suffix[1:]
    else:
        try:
            ase_format = get_ioformat(filetype(str(out_path), read=False))
            if not ase_format.can_write:
                raise UnknownFileTypeError(ase_format.name)
        except UnknownFileTypeError as exc:
            raise ValueError(f"Unsupported structure output format: {out_path.name!r}") from exc
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_path.parent, prefix=".vesta_mcp_") as tmp:
        staged = Path(tmp) / out_path.name
        if ase_format is None:
            struct.to(filename=str(staged), fmt=fmt)
        else:
            ase_write(str(staged), AseAtomsAdaptor.get_atoms(struct), format=ase_format.name)
        staged.replace(out_path)
    return out_path


def _lattice_dict(struct: Structure) -> dict[str, float]:
    lat = struct.lattice
    return {
        "a": round(float(lat.a), 6),
        "b": round(float(lat.b), 6),
        "c": round(float(lat.c), 6),
        "alpha": round(float(lat.alpha), 4),
        "beta": round(float(lat.beta), 4),
        "gamma": round(float(lat.gamma), 4),
    }


def _composition_counts(struct: Structure) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for site in struct:
        counts[site.specie.symbol] += 1
    return dict(sorted(counts.items()))


def _validate_length(name: str, value: float, *, allow_zero: bool = False) -> None:
    if (
        not isinstance(value, Real)
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value < 0
        or (value == 0 and not allow_zero)
    ):
        allowed = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{name} must be finite and {allowed}, got {value!r}")


def parse_scaling(scaling: str | Sequence[int] | Sequence[Sequence[int]]) -> list[int] | list[list[int]]:
    """Parse supercell scaling into `[nx, ny, nz]` or a 3x3 integer matrix."""
    if isinstance(scaling, str):
        raw = scaling.strip()
        if raw.startswith("["):
            parsed = json.loads(raw)
            return parse_scaling(parsed)
        tokens = [t for t in re.split(r"[\s,xX;]+", raw) if t]
        try:
            nums = [int(t) for t in tokens]
        except ValueError as exc:
            raise ValueError(f"scaling must contain integers, got {scaling!r}") from exc
        if len(nums) == 3:
            return parse_scaling(nums)
        if len(nums) == 9:
            mat = [nums[0:3], nums[3:6], nums[6:9]]
            return parse_scaling(mat)
        raise ValueError(f"scaling must have 3 or 9 integers, got {scaling!r}")

    try:
        items = list(scaling)
    except TypeError as exc:
        raise ValueError(f"Unsupported scaling format: {scaling!r}") from exc
    if len(items) == 3 and all(isinstance(v, (int, np.integer)) and not isinstance(v, bool) for v in items):
        diag = [int(v) for v in items]
        if any(n <= 0 for n in diag):
            raise ValueError(f"Diagonal supercell factors must be positive, got {diag}")
        return diag

    if len(items) == 3 and all(isinstance(row, Sequence) and not isinstance(row, (str, bytes)) for row in items):
        try:
            if any(isinstance(v, (bool, np.bool_)) for row in items for v in row):
                raise TypeError
            mat = [[operator.index(v) for v in row] for row in items]
        except TypeError as exc:
            raise ValueError("Supercell matrix entries must be integers.") from exc
        if any(len(row) != 3 for row in mat):
            raise ValueError("3x3 supercell matrix must have 3 columns in each row.")
        (a, b, c), (d, e, f), (g, h, i) = mat
        det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
        if det == 0:
            raise ValueError("3x3 supercell matrix must be non-singular (det != 0).")
        return mat

    raise ValueError(f"Unsupported scaling format: {scaling!r}")


def parse_miller(miller: str | Sequence[int]) -> tuple[int, int, int]:
    """Parse Miller indices `(h, k, l)` from a 3-sequence or delimited string."""
    if isinstance(miller, str):
        tokens = [t for t in re.split(r"[\s,]+", miller.strip()) if t]
        if len(tokens) == 3:
            try:
                hkl = tuple(int(t) for t in tokens)
            except ValueError as exc:
                raise ValueError("Miller indices must be integers.") from exc
        else:
            raise ValueError(f"Miller index must specify 3 integers (e.g. '1,1,1'), got {miller!r}")
    else:
        try:
            vals = list(miller)
            if any(isinstance(v, (bool, np.bool_)) for v in vals):
                raise TypeError
            vals = [operator.index(v) for v in vals]
        except TypeError as exc:
            raise ValueError("Miller indices must be integers.") from exc
        if len(vals) != 3:
            raise ValueError(f"Miller index must have length 3, got {vals}")
        hkl = (vals[0], vals[1], vals[2])

    if hkl == (0, 0, 0):
        raise ValueError("Miller index cannot be (0, 0, 0).")
    return hkl


def inspect_structure(input_path: str | Path) -> dict[str, Any]:
    """Inspect a crystal structure file and return formula, composition, lattice, and space group."""
    path = _input_file(input_path)

    try:
        struct = _load_structure(path)
    except ValueError:
        atoms = _read_atoms(path)
        counts = dict(sorted(Counter(atoms.get_chemical_symbols()).items()))
        return {
            "path": str(path),
            "formula": atoms.get_chemical_formula("reduce"),
            "full_formula": atoms.get_chemical_formula("hill"),
            "composition": counts,
            "num_atoms": len(atoms),
            "lattice": None,
            "volume": None,
            "space_group": None,
        }

    space_group: dict[str, Any] | None = None
    try:
        sga = SpacegroupAnalyzer(struct)
        space_group = {
            "symbol": sga.get_space_group_symbol(),
            "number": int(sga.get_space_group_number()),
        }
    except SymmetryUndeterminedError:
        space_group = None

    return {
        "path": str(path),
        "formula": struct.composition.reduced_formula,
        "full_formula": struct.composition.formula,
        "composition": _composition_counts(struct),
        "num_atoms": len(struct),
        "lattice": _lattice_dict(struct),
        "volume": round(float(struct.volume), 6),
        "space_group": space_group,
    }


def build_supercell(
    input_path: str | Path,
    output_path: str | Path,
    scaling: str | Sequence[int] | Sequence[Sequence[int]],
) -> dict[str, Any]:
    """Create a supercell from a crystal structure and write it to output_path."""
    parsed_scaling = parse_scaling(scaling)
    in_path = _input_file(input_path)
    struct = _load_structure(in_path)

    initial_atoms = len(struct)
    supercell = struct.copy()
    supercell.make_supercell(parsed_scaling)
    out_path = _write_structure(supercell, in_path, output_path)

    return {
        "input_path": str(in_path),
        "output_path": str(out_path),
        "scaling": parsed_scaling,
        "initial_atoms": initial_atoms,
        "final_atoms": len(supercell),
        "formula": supercell.composition.reduced_formula,
        "lattice": _lattice_dict(supercell),
        "volume": round(float(supercell.volume), 6),
    }


def build_slab(
    input_path: str | Path,
    output_path: str | Path,
    miller: str | Sequence[int],
    min_slab_size: float = 10.0,
    min_vacuum_size: float = 15.0,
    *,
    lll_reduce: bool = True,
    center_slab: bool = True,
    primitive: bool = True,
    shift_index: int = 0,
) -> dict[str, Any]:
    """Cleave a surface slab along a Miller plane and add vacuum using pymatgen SlabGenerator."""
    from pymatgen.core.surface import SlabGenerator

    _validate_length("min_slab_size", min_slab_size)
    _validate_length("min_vacuum_size", min_vacuum_size, allow_zero=True)

    hkl = parse_miller(miller)
    if not isinstance(shift_index, (int, np.integer)) or isinstance(shift_index, bool):
        raise ValueError(f"shift_index must be an integer, got {shift_index}")  # noqa: TRY004
    in_path = _input_file(input_path)
    struct = _load_structure(in_path)

    gen = SlabGenerator(
        initial_structure=struct,
        miller_index=hkl,
        min_slab_size=min_slab_size,
        min_vacuum_size=min_vacuum_size,
        lll_reduce=lll_reduce,
        center_slab=center_slab,
        primitive=primitive,
    )
    slabs = gen.get_slabs()
    if not slabs:
        raise ValueError(f"No slabs generated for Miller index {hkl}.")
    if shift_index < 0 or shift_index >= len(slabs):
        raise ValueError(f"shift_index {shift_index} out of range (0..{len(slabs) - 1}).")

    slab = slabs[shift_index]
    out_path = _write_structure(slab, in_path, output_path)
    return {
        "input_path": str(in_path),
        "output_path": str(out_path),
        "miller": list(hkl),
        "min_slab_size": float(min_slab_size),
        "min_vacuum_size": float(min_vacuum_size),
        "num_terminations": len(slabs),
        "selected_index": shift_index,
        "num_atoms": len(slab),
        "formula": slab.composition.reduced_formula,
        "lattice": _lattice_dict(slab),
        "volume": round(float(slab.volume), 6),
    }


def add_vacuum(
    input_path: str | Path,
    output_path: str | Path,
    vacuum: float,
    axis: int = 2,
) -> dict[str, Any]:
    """Add total vacuum thickness (in Angstrom) along `axis` and center atoms in the cell."""
    _validate_length("vacuum", vacuum)
    if not isinstance(axis, (int, np.integer)) or isinstance(axis, bool) or axis not in (0, 1, 2):
        raise ValueError(f"axis must be 0, 1, or 2, got {axis}")

    in_path = _input_file(input_path)
    atoms = _read_atoms(in_path)
    if atoms.cell.rank != 3 or abs(atoms.cell.volume) < 1e-8:
        raise ValueError(f"Vacuum requires a 3D lattice. Use extended XYZ with a cell: {in_path}")

    # ASE center(vacuum=v) adds v Angstrom on each side (total vacuum = 2 * v).
    atoms.center(vacuum=vacuum / 2.0, axis=axis)
    struct = AseAtomsAdaptor.get_structure(atoms)
    out_path = _write_structure(struct, in_path, output_path)

    return {
        "input_path": str(in_path),
        "output_path": str(out_path),
        "vacuum": float(vacuum),
        "axis": axis,
        "num_atoms": len(struct),
        "formula": struct.composition.reduced_formula,
        "lattice": _lattice_dict(struct),
        "volume": round(float(struct.volume), 6),
    }
