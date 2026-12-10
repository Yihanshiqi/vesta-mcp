"""Minimal stdlib argparse CLI for VESTA-mcp."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .locator import check_vesta
from .modeling import add_vacuum, build_slab, build_supercell, inspect_structure
from .runner import convert_structure, render_image


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    for key, val in payload.items():
        if isinstance(val, dict):
            summary = ", ".join(f"{k}={v}" for k, v in val.items())
            print(f"{key}: {summary}")
        else:
            print(f"{key}: {val}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vesta-mcp",
        description="VESTA crystal structure conversion, rendering, and modeling CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check local VESTA executable and headless connectivity.")
    p_doc.add_argument("--vesta", default=None, help="Explicit VESTA executable or directory.")
    p_doc.add_argument("--timeout", type=float, default=15.0, help="Timeout in seconds.")
    p_doc.add_argument("--json", action="store_true", help="Output JSON.")

    p_ins = sub.add_parser("inspect", help="Inspect structure formula, lattice, and space group.")
    p_ins.add_argument("input", help="Input structure path.")
    p_ins.add_argument("--json", action="store_true", help="Output JSON.")

    p_conv = sub.add_parser("convert", help="Convert structure format via headless VESTA.")
    p_conv.add_argument("input", help="Input structure path.")
    p_conv.add_argument("output", help="Output structure path (.cif, .vasp, .xyz, .vesta, ...).")
    p_conv.add_argument("--vesta", default=None, help="Explicit VESTA executable or directory.")
    p_conv.add_argument("--timeout", type=float, default=30.0, help="Timeout in seconds.")
    p_conv.add_argument("--json", action="store_true", help="Output JSON.")

    p_ren = sub.add_parser("render", help="Render structure to PNG via VESTA GUI.")
    p_ren.add_argument("input", help="Input structure path.")
    p_ren.add_argument("output", help="Output PNG file path.")
    p_ren.add_argument("--rotate-x", type=float, default=None, help="X rotation in degrees.")
    p_ren.add_argument("--rotate-y", type=float, default=None, help="Y rotation in degrees.")
    p_ren.add_argument("--rotate-z", type=float, default=None, help="Z rotation in degrees.")
    p_ren.add_argument("--scale", type=float, default=None, help="Scene zoom scale (> 0).")
    p_ren.add_argument("--vesta", default=None, help="Explicit VESTA executable or directory.")
    p_ren.add_argument("--timeout", type=float, default=20.0, help="Timeout in seconds.")
    p_ren.add_argument("--json", action="store_true", help="Output JSON.")

    p_sup = sub.add_parser("supercell", help="Expand a crystal structure into a supercell.")
    p_sup.add_argument("input", help="Input structure path.")
    p_sup.add_argument("output", help="Output structure path.")
    p_sup.add_argument(
        "-s",
        "--scaling",
        required=True,
        help="Supercell factors: '2,2,1' or 9-int/JSON 3x3 matrix.",
    )
    p_sup.add_argument("--json", action="store_true", help="Output JSON.")

    p_slab = sub.add_parser("slab", help="Cleave a surface slab with vacuum.")
    p_slab.add_argument("input", help="Input bulk structure path.")
    p_slab.add_argument("output", help="Output slab structure path.")
    p_slab.add_argument("-m", "--miller", required=True, help="Miller index, e.g. '1,1,1'.")
    p_slab.add_argument("--min-slab", type=float, default=10.0, help="Minimum slab thickness (A).")
    p_slab.add_argument("--min-vacuum", type=float, default=15.0, help="Minimum vacuum (A).")
    p_slab.add_argument("--shift", type=int, default=0, help="Termination shift index.")
    p_slab.add_argument("--no-primitive", action="store_true", help="Disable primitive reduction.")
    p_slab.add_argument("--json", action="store_true", help="Output JSON.")

    p_vac = sub.add_parser("vacuum", help="Add vacuum layer along an axis and center atoms.")
    p_vac.add_argument("input", help="Input structure path.")
    p_vac.add_argument("output", help="Output structure path.")
    p_vac.add_argument("-v", "--vacuum", type=float, required=True, help="Total vacuum (A).")
    p_vac.add_argument("--axis", type=int, choices=(0, 1, 2), default=2, help="Vacuum axis (0-2).")
    p_vac.add_argument("--json", action="store_true", help="Output JSON.")

    p_srv = sub.add_parser("serve", help="Start MCP stdio server (planned for Phase 2).")
    p_srv.add_argument("--json", action="store_true", help="Output JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "json", False))

    try:
        if args.command == "doctor":
            res = check_vesta(args.vesta, timeout=args.timeout)
            payload = {
                "ok": res.ok,
                "executable": str(res.executable),
                "version": res.version,
                "elapsed_seconds": round(res.elapsed_seconds, 4),
                "returncode": res.returncode,
                "output_bytes": res.output_bytes,
                "message": res.message,
            }
            _emit(payload, as_json)
            return 0 if res.ok else 1

        if args.command == "inspect":
            _emit(inspect_structure(args.input), as_json)
            return 0

        if args.command == "convert":
            res = convert_structure(
                args.input, args.output, vesta_path=args.vesta, timeout=args.timeout
            )
            _emit(res.to_dict(), as_json)
            return 0 if res.ok else 1

        if args.command == "render":
            res = render_image(
                args.input,
                args.output,
                rotate_x=args.rotate_x,
                rotate_y=args.rotate_y,
                rotate_z=args.rotate_z,
                scale=args.scale,
                vesta_path=args.vesta,
                timeout=args.timeout,
            )
            _emit(res.to_dict(), as_json)
            return 0 if res.ok else 1

        if args.command == "supercell":
            _emit(build_supercell(args.input, args.output, args.scaling), as_json)
            return 0

        if args.command == "slab":
            _emit(
                build_slab(
                    args.input,
                    args.output,
                    args.miller,
                    min_slab_size=args.min_slab,
                    min_vacuum_size=args.min_vacuum,
                    primitive=not args.no_primitive,
                    shift_index=args.shift,
                ),
                as_json,
            )
            return 0

        if args.command == "vacuum":
            _emit(add_vacuum(args.input, args.output, args.vacuum, axis=args.axis), as_json)
            return 0

        if args.command == "serve":
            msg = "MCP server ('vesta-mcp serve') is scheduled for Phase 2 and not yet implemented."
            _emit({"ok": False, "phase": 2, "message": msg}, as_json)
            return 2

    except Exception as exc:  # noqa: BLE001 - Report backend errors at the CLI boundary.
        if as_json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
