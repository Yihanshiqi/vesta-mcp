"""MCP tools for the local VESTA engine."""

from __future__ import annotations

import platform
from dataclasses import asdict
from functools import wraps
from importlib.metadata import PackageNotFoundError, version
from math import gcd
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from PIL import Image, ImageOps
from pydantic import Field, StrictBool, StrictInt

from .locator import check_vesta
from .modeling import (
    _load_structure,
    add_vacuum,
    build_slab,
    build_supercell,
    inspect_structure,
    parse_miller,
)
from .runner import _commit_file, convert_structure, render_image

mcp = MCPServer("VESTA-mcp")

FilePath = Annotated[str, Field(strict=True, min_length=1)]
Positive = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
NonNegative = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]
Shift = Annotated[int, Field(strict=True, ge=0)]
Angle = Annotated[float, Field(strict=True, ge=-360, le=360, description="Degrees")]
Pixels = Annotated[int, Field(strict=True, ge=1, le=4096)]
Triple = tuple[StrictInt, StrictInt, StrictInt]
Scaling = tuple[PositiveInt, PositiveInt, PositiveInt] | tuple[Triple, Triple, Triple]
OutputFormat = Literal["cif", "vasp", "xyz", "vesta"]
DISPLAY_HINT = "VESTA rendering requires an interactive desktop session with OpenGL."


def _tool(hint: str):
    def register(function):
        @wraps(function)
        def call(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - Report backend errors as tool results.
                return {"ok": False, "error": str(exc) or type(exc).__name__, "hint": hint}

        return mcp.tool()(call)

    return register


def _path(value: str, parameter: str) -> Path:
    path = Path(value)
    if (
        not value.strip()
        or ".." in path.parts
        or (path.anchor and not path.is_absolute())
        or path.anchor.startswith(("\\\\?\\", "\\\\.\\"))
        or any(char in value for char in ("\x00", "@"))
        or any(":" in part for part in path.parts if part != path.anchor)
        or path.is_reserved()
    ):
        raise ValueError(f"{parameter} must be a regular file path without '..' or special syntax.")
    return path.resolve()


def _input(value: str) -> Path:
    path = _path(value, "input_path")
    if not path.is_file():
        raise FileNotFoundError(f"input_path must name an existing structure file: {path}")
    return path


def _output(value: str, source: Path, suffix: str | None = None) -> Path:
    path = _path(value, "output_path")
    if suffix is not None and path.suffix.lower() != suffix:
        raise ValueError(f"output_path must end in {suffix}.")
    if path == source or (path.is_file() and path.samefile(source)):
        raise ValueError("output_path must be different from input_path.")
    if path.exists() and not path.is_file():
        raise ValueError(f"output_path must name a regular file: {path}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"Cannot create the parent directory for output_path: {exc}") from exc
    return path


def _installed_version(package: str) -> str | None:
    try:
        return version(package)
    except PackageNotFoundError:
        return None


def _model(operation, source: Path, output_path: str, *args, **kwargs) -> dict[str, Any]:
    dest = _output(output_path, source)
    with TemporaryDirectory(prefix="vesta_mcp_model_") as directory:
        staged = Path(directory) / dest.name
        result = operation(source, staged, *args, **kwargs)
        _commit_file(staged, dest)
    return {**result, "ok": True, "output_path": str(dest)}


@_tool("Check VESTA_PATH and confirm VESTA can run on this machine.")
def vesta_doctor(timeout: Positive = 15.0) -> dict[str, Any]:
    """Report Python and modeling dependencies and run a headless VESTA probe."""
    result: dict[str, Any] = {
        "platform": platform.system(),
        "python": platform.python_version(),
        "ase": _installed_version("ase"),
        "pymatgen": _installed_version("pymatgen"),
        "platform_hint": DISPLAY_HINT,
    }
    try:
        probe = check_vesta(timeout=timeout)
    except (OSError, ValueError) as exc:
        return {**result, "ok": False, "executable": None, "version": None, "error": str(exc)}
    return {**result, **asdict(probe), "executable": str(probe.executable)}


@_tool("Set input_path to a readable structure file such as CIF or extended XYZ.")
def vesta_inspect(input_path: FilePath) -> dict[str, Any]:
    """Inspect the formula, element counts, lattice and symmetry of a structure."""
    return {"ok": True, **inspect_structure(_input(input_path))}


@_tool("Check input_path, output_path and VESTA_PATH.")
def vesta_convert(
    input_path: FilePath,
    output_path: FilePath,
    output_format: OutputFormat,
    timeout: Positive = 30.0,
) -> dict[str, Any]:
    """Convert using VESTA. The output extension must match output_format."""
    source = _input(input_path)
    dest = _output(output_path, source, f".{output_format}")
    result = convert_structure(source, dest, timeout=timeout).to_dict()
    if result["returncode"] in (-1, 4294967295):
        result["exit_code_hint"] = "VESTA may exit with -1. Success requires fresh nonempty output."
    return result


@_tool(f"Check input_path, output_path and VESTA_PATH. {DISPLAY_HINT}")
def vesta_render(
    input_path: FilePath,
    output_path: FilePath,
    rotate_x: Angle | None = None,
    rotate_y: Angle | None = None,
    rotate_z: Angle | None = None,
    scale: Positive | None = None,
    width: Pixels | None = None,
    height: Pixels | None = None,
    timeout: Positive = 20.0,
) -> dict[str, Any]:
    """Render a structure or .vesta template to PNG. Set both dimensions to fit and pad."""
    if (width is None) != (height is None):
        raise ValueError("Specify both width and height in pixels, or omit both.")
    source = _input(input_path)
    dest = _output(output_path, source, ".png")
    with TemporaryDirectory(prefix="vesta_mcp_png_") as directory:
        staged = Path(directory) / dest.name if width is not None else dest
        result = render_image(
            source,
            staged,
            rotate_x=rotate_x,
            rotate_y=rotate_y,
            rotate_z=rotate_z,
            scale=scale,
            timeout=timeout,
        ).to_dict()
        result["output_path"] = str(dest)
        if not result["ok"]:
            result["hint"] = DISPLAY_HINT
        elif width is not None and height is not None:
            resized = Path(directory) / "resized.png.tmp"
            with Image.open(staged) as image:
                ImageOps.pad(image.convert("RGBA"), (width, height)).save(resized, format="PNG")
            _commit_file(resized, dest)
            result.update(width=width, height=height, output_bytes=resized.stat().st_size)
            result["message"] = f"Rendered {dest.name} at {width} x {height} pixels."
        return result


@_tool("Use a periodic input and positive scaling factors or a non-singular 3x3 matrix.")
def vesta_build_supercell(
    input_path: FilePath, output_path: FilePath, scaling: Scaling
) -> dict[str, Any]:
    """Expand a periodic structure by three factors or an integer 3x3 matrix."""
    return _model(build_supercell, _input(input_path), output_path, scaling)


@_tool("Use a periodic input, three Miller indices other than [0, 0, 0], and a valid shift_index.")
def vesta_build_slab(
    input_path: FilePath,
    output_path: FilePath,
    miller: Triple,
    min_slab_size: Positive | None = None,
    min_vacuum_size: NonNegative = 15.0,
    shift_index: Shift = 0,
    primitive: StrictBool = True,
    layers: PositiveInt | None = None,
) -> dict[str, Any]:
    """Cleave a slab. Set minimum thickness in angstroms or layers (interplanar spacings)."""
    hkl = parse_miller(miller)
    if min_slab_size is not None and layers is not None:
        raise ValueError("Choose either min_slab_size in angstroms or layers.")
    source = _input(input_path)
    thickness = min_slab_size if min_slab_size is not None else 10.0
    if layers is not None:
        divisor = gcd(*hkl)
        reduced_hkl = tuple(index // divisor for index in hkl)
        thickness = layers * _load_structure(source).lattice.d_hkl(reduced_hkl)
    return _model(
        build_slab,
        source,
        output_path,
        hkl,
        min_slab_size=thickness,
        min_vacuum_size=min_vacuum_size,
        shift_index=shift_index,
        primitive=primitive,
    )


@_tool("Use a periodic input and set vacuum to the total thickness in angstroms.")
def vesta_add_vacuum(
    input_path: FilePath,
    output_path: FilePath,
    vacuum: Positive,
    axis: Annotated[int, Field(strict=True, ge=0, le=2)] = 2,
) -> dict[str, Any]:
    """Center a structure and add total vacuum in angstroms along axis 0, 1 or 2."""
    return _model(add_vacuum, _input(input_path), output_path, vacuum, axis)
