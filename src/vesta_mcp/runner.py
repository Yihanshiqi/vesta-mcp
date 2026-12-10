"""VESTA CLI runner for headless structure conversion and GUI image rendering."""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .locator import _vesta_process, find_vesta

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_PNG_IEND = b"\x00\x00\x00\x00IEND\xaeB`\x82"


@dataclass(frozen=True)
class ConvertResult:
    ok: bool
    input_path: Path
    output_path: Path
    executable: Path
    elapsed_seconds: float
    returncode: int | None
    output_bytes: int
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "input_path": str(self.input_path),
            "output_path": str(self.output_path),
            "executable": str(self.executable),
            "elapsed_seconds": round(self.elapsed_seconds, 4),
            "returncode": self.returncode,
            "output_bytes": self.output_bytes,
            "message": self.message,
        }


@dataclass(frozen=True)
class RenderResult:
    ok: bool
    input_path: Path
    output_path: Path
    executable: Path
    elapsed_seconds: float
    output_bytes: int
    used_temp_vesta: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "input_path": str(self.input_path),
            "output_path": str(self.output_path),
            "executable": str(self.executable),
            "elapsed_seconds": round(self.elapsed_seconds, 4),
            "output_bytes": self.output_bytes,
            "used_temp_vesta": self.used_temp_vesta,
            "message": self.message,
        }


def _commit_file(src: Path, dst: Path) -> None:
    """Atomically publish src to dst (safe across drives and when dst already exists)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst.parent / f".{dst.name}.vesta_tmp_{os.getpid()}_{time.time_ns()}"
    try:
        shutil.copyfile(src, tmp_dst)
        os.replace(tmp_dst, dst)
    finally:
        tmp_dst.unlink(missing_ok=True)


def _is_complete_png(path: Path) -> int:
    """Return byte size if path is a valid PNG ending with an IEND chunk, else 0."""
    try:
        size = path.stat().st_size
        if size < len(_PNG_MAGIC) + len(_PNG_IEND):
            return 0
        with path.open("rb") as fh:
            if fh.read(len(_PNG_MAGIC)) != _PNG_MAGIC:
                return 0
            fh.seek(-len(_PNG_IEND), os.SEEK_END)
            if fh.read(len(_PNG_IEND)) != _PNG_IEND:
                return 0
        return size
    except OSError:
        return 0


def _rotation_matrix_xyz(rx_deg: float, ry_deg: float, rz_deg: float) -> list[list[float]]:
    """Build 3x3 rotation matrix R = Rz(rz) @ Ry(ry) @ Rx(rx) from angles in degrees."""
    ax, ay, az = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)

    rx = [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]]
    ry = [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]]
    rz = [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]
    return _matmul3(rz, _matmul3(ry, rx))


def _matmul3(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [
        [sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)]
        for i in range(3)
    ]


def _validate_view(rx: float, ry: float, rz: float, scale: float | None) -> None:
    try:
        angles_valid = all(
            not isinstance(angle, bool) and math.isfinite(angle) for angle in (rx, ry, rz)
        )
    except (TypeError, OverflowError) as exc:
        raise ValueError("Rotation angles must be finite numbers.") from exc
    if not angles_valid:
        raise ValueError("Rotation angles must be finite numbers.")
    if scale is not None:
        try:
            scale_valid = not isinstance(scale, bool) and math.isfinite(scale) and scale > 0
        except (TypeError, OverflowError) as exc:
            raise ValueError("scale must be a finite positive number.") from exc
        if not scale_valid:
            raise ValueError(f"scale must be a finite positive number, got {scale}")


def patch_vesta_scene(
    vesta_text: str,
    *,
    rotate_x: float = 0.0,
    rotate_y: float = 0.0,
    rotate_z: float = 0.0,
    scale: float | None = None,
) -> str:
    """Safely rewrite the SCENE rotation matrix and/or zoom scale in .vesta text."""
    _validate_view(rotate_x, rotate_y, rotate_z, scale)
    lines = vesta_text.splitlines(keepends=True)
    scenes = [i for i, line in enumerate(lines) if line.strip() == "SCENE"]
    if len(scenes) > 1:
        raise ValueError("Invalid .vesta content: multiple SCENE blocks.")
    if not scenes or scenes[0] + 7 >= len(lines):
        raise ValueError("Invalid .vesta content: missing or truncated SCENE block.")
    start = scenes[0] + 1
    fields = [line.split() for line in lines[start:start + 7]]
    try:
        values = [[float(token) for token in row] for row in fields]
    except ValueError as exc:
        raise ValueError("Invalid .vesta SCENE fields.") from exc
    if [len(row) for row in values] != [4, 4, 4, 4, 2, 1, 1] or not all(
        math.isfinite(value) for row in values for value in row
    ):
        raise ValueError("Invalid .vesta SCENE fields.")

    if rotate_x != 0.0 or rotate_y != 0.0 or rotate_z != 0.0:
        old_rot = [row[:3] for row in values[:3]]
        new_rot = _matmul3(_rotation_matrix_xyz(rotate_x, rotate_y, rotate_z), old_rot)
        for i, row in enumerate(new_rot, start):
            if not all(map(math.isfinite, row)):
                raise ValueError("Rotation produces non-finite .vesta SCENE fields.")
            rotation = " ".join(f"{value:9.6f}" for value in row)
            lines[i] = re.sub(r"^[^\S\r\n]*\S+[^\S\r\n]+\S+[^\S\r\n]+\S+", rotation, lines[i])

    if scale is not None:
        lines[start + 6] = re.sub(r"\S+", f"{scale:.15g}", lines[start + 6], count=1)

    return "".join(lines)


def convert_structure(
    input_path: str | Path,
    output_path: str | Path,
    *,
    vesta_path: str | Path | None = None,
    timeout: float = 30.0,
) -> ConvertResult:
    """Convert a crystal structure with VESTA headless mode (`-nogui`).

    Uses `-save` when output ends with `.vesta`, otherwise `-o`.
    On Windows VESTA `-nogui` returns -1 (4294967295) even on success, so success
    is judged strictly by non-empty output file creation.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError(f"timeout must be positive, got {timeout}")

    in_path = Path(input_path).resolve()
    if not in_path.is_file():
        raise FileNotFoundError(f"Input structure file not found: {in_path}")

    out_path = Path(output_path).resolve()
    if in_path == out_path:
        raise ValueError("input_path and output_path must be different files.")

    exe = find_vesta(vesta_path)
    t0 = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="vesta_mcp_conv_") as tmp_dir:
        staged_out = Path(tmp_dir) / out_path.name
        flag = "-save" if out_path.suffix.lower() == ".vesta" else "-o"
        cmd = [str(exe), "-nogui", "-i", str(in_path), flag, str(staged_out)]

        try:
            with _vesta_process(cmd, capture=True) as proc:
                stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - t0
            return ConvertResult(
                ok=False,
                input_path=in_path,
                output_path=out_path,
                executable=exe,
                elapsed_seconds=elapsed,
                returncode=None,
                output_bytes=0,
                message=f"VESTA conversion timed out after {timeout:.1f}s and was terminated.",
            )

        elapsed = time.perf_counter() - t0
        output_bytes = staged_out.stat().st_size if staged_out.is_file() else 0
        if output_bytes > 0:
            _commit_file(staged_out, out_path)
            return ConvertResult(
                ok=True,
                input_path=in_path,
                output_path=out_path,
                executable=exe,
                elapsed_seconds=elapsed,
                returncode=proc.returncode,
                output_bytes=output_bytes,
                message=f"Converted {in_path.name} -> {out_path.name} ({output_bytes} bytes).",
            )

        detail = (stderr or stdout).strip()[:300]
        msg = f"VESTA exited (code {proc.returncode}) without producing {out_path.name}."
        if detail:
            msg = f"{msg} Output: {detail}"
        return ConvertResult(
            ok=False,
            input_path=in_path,
            output_path=out_path,
            executable=exe,
            elapsed_seconds=elapsed,
            returncode=proc.returncode,
            output_bytes=0,
            message=msg,
        )


def render_image(
    input_path: str | Path,
    output_path: str | Path,
    *,
    rotate_x: float | None = None,
    rotate_y: float | None = None,
    rotate_z: float | None = None,
    scale: float | None = None,
    vesta_path: str | Path | None = None,
    timeout: float = 20.0,
    poll_interval: float = 0.05,
    stable_wait: float = 0.15,
) -> RenderResult:
    """Render a crystal structure to PNG via VESTA GUI (`-open ... -export_img ... -close`).

    If rotation or scale arguments are supplied, a temporary `.vesta` file with a patched
    SCENE block is rendered and cleaned up automatically. Only the child process PID
    launched by this function is terminated once the PNG is complete and stable.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError(f"timeout must be positive, got {timeout}")
    if not math.isfinite(poll_interval) or poll_interval <= 0:
        raise ValueError(f"poll_interval must be positive, got {poll_interval}")
    if not math.isfinite(stable_wait) or stable_wait <= 0:
        raise ValueError(f"stable_wait must be positive, got {stable_wait}")
    rx, ry, rz = (0.0 if angle is None else angle for angle in (rotate_x, rotate_y, rotate_z))
    _validate_view(rx, ry, rz, scale)

    in_path = Path(input_path).resolve()
    if not in_path.is_file():
        if in_path.suffix.lower() == ".vesta":
            raise ValueError(f".vesta template file not found: {in_path}")
        raise FileNotFoundError(f"Input structure file not found: {in_path}")
    if not in_path.stat().st_size:
        raise ValueError(f"Render input file is empty: {in_path}")

    out_path = Path(output_path).resolve()
    if out_path.suffix.lower() != ".png":
        raise ValueError(f"render_image requires a .png output path, got {out_path.name!r}")

    exe = find_vesta(vesta_path)
    needs_patch = rx != 0.0 or ry != 0.0 or rz != 0.0 or scale is not None

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="vesta_mcp_render_") as tmp_dir:
        tmp = Path(tmp_dir)
        staged_png = tmp / out_path.name
        open_target = in_path

        if needs_patch:
            if in_path.suffix.lower() == ".vesta":
                template = in_path
            else:
                temp_vesta = tmp / "base.vesta"
                conv = convert_structure(in_path, temp_vesta, vesta_path=exe, timeout=timeout)
                if not conv.ok:
                    return RenderResult(
                        ok=False,
                        input_path=in_path,
                        output_path=out_path,
                        executable=exe,
                        elapsed_seconds=time.perf_counter() - t0,
                        output_bytes=0,
                        used_temp_vesta=True,
                        message=f"Failed to stage .vesta for scene edit: {conv.message}",
                    )
                template = temp_vesta

            patched_vesta = tmp / "scene.vesta"
            patched_text = patch_vesta_scene(
                template.read_bytes().decode("utf-8", errors="surrogateescape"),
                rotate_x=rx,
                rotate_y=ry,
                rotate_z=rz,
                scale=scale,
            )
            patched_vesta.write_bytes(patched_text.encode("utf-8", errors="surrogateescape"))
            open_target = patched_vesta

        cmd = [str(exe), "-open", str(open_target), "-export_img", str(staged_png), "-close"]
        output_bytes = 0
        exited_early = False
        with _vesta_process(cmd) as proc:
            deadline = t0 + timeout
            while time.perf_counter() < deadline:
                size = _is_complete_png(staged_png)
                if size > 0 and time.perf_counter() + stable_wait < deadline:
                    time.sleep(stable_wait)
                    size2 = _is_complete_png(staged_png)
                    if size2 == size and time.perf_counter() <= deadline:
                        output_bytes = size2
                        break
                if proc.poll() is not None and not _is_complete_png(staged_png):
                    exited_early = True
                    break
                time.sleep(min(poll_interval, max(0, deadline - time.perf_counter())))

        elapsed = time.perf_counter() - t0
        if output_bytes > 0:
            _commit_file(staged_png, out_path)
            return RenderResult(
                ok=True,
                input_path=in_path,
                output_path=out_path,
                executable=exe,
                elapsed_seconds=elapsed,
                output_bytes=output_bytes,
                used_temp_vesta=needs_patch,
                message=f"Rendered {in_path.name} -> {out_path.name} ({output_bytes} bytes).",
            )

        reason = (
            f"VESTA exited early (code {proc.returncode}) without writing a valid PNG."
            if exited_early
            else f"Timed out after {timeout:.1f}s waiting for complete PNG output."
        )
        return RenderResult(
            ok=False,
            input_path=in_path,
            output_path=out_path,
            executable=exe,
            elapsed_seconds=elapsed,
            output_bytes=0,
            used_temp_vesta=needs_patch,
            message=(
                f"{reason} VESTA rendering requires an unlocked interactive desktop "
                "with a working OpenGL context."
            ),
        )
