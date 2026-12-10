"""Locate the local VESTA executable and verify headless CLI connectivity."""

from __future__ import annotations

import math
import mmap
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CANDIDATES: tuple[Path, ...] = (
    Path(r"D:\VESTA\VESTA.exe"),
    Path(r"C:\VESTA\VESTA.exe"),
    Path(r"C:\Program Files\VESTA\VESTA.exe"),
    Path(r"C:\Program Files (x86)\VESTA\VESTA.exe"),
    Path("/Applications/VESTA/VESTA.app/Contents/MacOS/VESTA"),
    Path("/usr/local/bin/VESTA"),
)

_EXECUTABLE_NAMES: tuple[str, ...] = ("VESTA.exe", "VESTA", "vesta")


@contextmanager
def _vesta_process(cmd: list[str], *, capture: bool = False) -> Iterator[subprocess.Popen[str]]:
    stream = subprocess.PIPE if capture else subprocess.DEVNULL
    with subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, stdout=stream, stderr=stream, text=True, errors="replace"
    ) as proc:
        try:
            yield proc
        finally:
            # Popen owns the process handle on Windows and reaps the child on context exit.
            if proc.poll() is None:
                proc.kill()
                proc.wait()

_MINIMAL_NACL_CIF = """\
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


@dataclass(frozen=True)
class VestaCheckResult:
    executable: Path
    ok: bool
    elapsed_seconds: float
    returncode: int | None
    output_bytes: int
    message: str
    version: str | None = None


def _vesta_version(executable: Path) -> str | None:
    # shortcut: reads embedded version text, extend detection when a build omits it
    if not executable.stat().st_size:
        return None
    with executable.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        match = re.search(rb"\bVESTA (\d+\.\d+\.\d+)\b", data)
        return match[1].decode("ascii") if match else None


def _resolve_dir_or_file(path: Path) -> Path | None:
    if path.is_file():
        return path
    if path.is_dir():
        for name in _EXECUTABLE_NAMES:
            candidate = path / name
            if candidate.is_file():
                return candidate
    return None


def find_vesta(explicit_path: str | Path | None = None) -> Path:
    """Locate the VESTA executable.

    Search order:
    1. explicit_path (if provided)
    2. VESTA_PATH environment variable (file or install directory)
    3. Default common locations (starting with D:\\VESTA\\VESTA.exe)
    4. System PATH lookup
    """
    if explicit_path is not None:
        resolved = _resolve_dir_or_file(Path(explicit_path))
        if resolved is None:
            raise FileNotFoundError(
                f"VESTA executable not found at explicit path: {explicit_path}"
            )
        return resolved.resolve()

    env_value = os.environ.get("VESTA_PATH", "").strip()
    if env_value:
        resolved = _resolve_dir_or_file(Path(env_value))
        if resolved is None:
            raise FileNotFoundError(
                f"VESTA_PATH is set to {env_value!r}, but no VESTA executable was found there."
            )
        return resolved.resolve()

    for candidate in DEFAULT_CANDIDATES:
        if candidate.is_file():
            return candidate.resolve()

    for name in _EXECUTABLE_NAMES:
        found = shutil.which(name)
        if found:
            return Path(found).resolve()

    searched = ", ".join(str(p) for p in DEFAULT_CANDIDATES)
    raise FileNotFoundError(
        f"VESTA executable not found. Checked VESTA_PATH, PATH, and [{searched}]. "
        "Set the VESTA_PATH environment variable to your VESTA.exe path."
    )


def check_vesta(
    vesta_path: str | Path | None = None,
    timeout: float = 15.0,
) -> VestaCheckResult:
    """Run a fast headless `-nogui` conversion check against a temporary CIF file.

    On Windows, VESTA `-nogui` exits with code 4294967295 (-1) even on success,
    so health is judged by clean termination within timeout and a non-empty output file.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError(f"timeout must be positive, got {timeout}")

    exe = find_vesta(vesta_path)
    version = _vesta_version(exe)
    t0 = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="vesta_mcp_check_") as tmp_dir:
        tmp = Path(tmp_dir)
        in_cif = tmp / "nacl.cif"
        out_cif = tmp / "out.cif"
        in_cif.write_text(_MINIMAL_NACL_CIF, encoding="utf-8")

        try:
            cmd = [str(exe), "-nogui", "-i", str(in_cif), "-o", str(out_cif)]
            with _vesta_process(cmd, capture=True) as proc:
                stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - t0
            return VestaCheckResult(
                executable=exe,
                ok=False,
                elapsed_seconds=elapsed,
                returncode=None,
                output_bytes=0,
                message=f"VESTA timed out after {timeout:.1f}s and was terminated.",
                version=version,
            )

        elapsed = time.perf_counter() - t0
        output_bytes = out_cif.stat().st_size if out_cif.is_file() else 0
        if output_bytes > 0:
            return VestaCheckResult(
                executable=exe,
                ok=True,
                elapsed_seconds=elapsed,
                returncode=proc.returncode,
                output_bytes=output_bytes,
                message="Headless CIF conversion succeeded.",
                version=version,
            )

        detail = (stderr or stdout).strip()[:200]
        msg = f"VESTA exited (code {proc.returncode}) without producing output."
        if detail:
            msg = f"{msg} Output: {detail}"
        return VestaCheckResult(
            executable=exe,
            ok=False,
            elapsed_seconds=elapsed,
            returncode=proc.returncode,
            output_bytes=0,
            message=msg,
            version=version,
        )
