# VESTA-mcp Progress

## Phase 1 — Complete

- `uv sync --locked` completed with project-local `.venv` on Python 3.12.16. `uv.lock` resolves 107 packages.
- `uv run ruff check .` reported `All checks passed!`.
- `uv run pytest` reported 25 passed, including the real Windows VESTA tests, with four pymatgen warnings for the minimal NaCl CIF fixture.
- The CLI `doctor` command reported VESTA 3.5.8 and a successful 5,196-byte CIF probe.
- `uv run pytest -s` recorded real NaCl conversion and rendering results.

| Real VESTA output | Bytes |
| --- | ---: |
| CIF | 5,196 |
| VASP | 699 |
| XYZ | 2,290 |
| VESTA project | 16,426 |
| Default PNG | 57,321 |
| Rotated and scaled PNG from CIF | 167,073 |
| Rotated PNG from a VESTA project | 68,485 |

Each conversion produced fresh output with Windows exit code `4294967295` (`-1`). PNGs passed signature and IEND checks. The template remained byte-for-byte intact. The render test found no new VESTA PIDs, and PowerShell found zero VESTA processes after the full suite.

## Phase 2 — Complete

- **2A** Added `vesta-mcp serve` with seven MCP stdio tools for diagnostics, inspection, conversion, rendering, supercell, slab, and vacuum. The stdio integration tests check tool discovery, validation, and JSON-RPC output.
- **2B** Hardened scene templates, modeling inputs and output writes, and VESTA process cleanup. Added the `live_vesta` marker and Windows/Ubuntu CI for tests that can run without VESTA.
- **2C** Merged both branches into `main` and resolved the CLI test conflict. The MCP test exercises the missing executable path regardless of local installation and marks real conversion and rendering as `live_vesta`. Use `VESTA_PATH` for custom installation locations.

Locked dependency sync and Ruff passed. Windows passed all 44 tests with VESTA 3.5.8 and zero VESTA processes after the suite. The no-VESTA suite passed 39 tests with 5 deselected on both Windows (invalid `VESTA_PATH`) and WSL Ubuntu (VESTA unavailable).

## Phase 3 — Complete

- Added MIT + NO CLAUDE `LICENSE` (MITNC-1.0; originally MIT, switched 2026-12-20) (`Copyright (c) 2026 Yihanshiqi`), bilingual documentation (`README.md`, `README.zh-CN.md`), and the AI agent operational guide (`docs/SKILL.md`), synced 1:1 with `cli.py` (8 subcommands) and `server.py` (7 MCP tools).
- Performed live Windows visual acceptance using generated public rocksalt NaCl (`a = 5.6402 Å`) and diamond Si (`a = 5.4309 Å`) CIFs (all 456×387 px):
  - Default unscaled NaCl (`57,321` B) and rotated `--scale 1.15` NaCl (`156,582` B) / Si (`136,895` B) clipped edge atoms against the viewport border.
  - Adjusting rotated framing to `--rotate-x 18 --rotate-y 28 --scale 0.6` produced cleanly centered, unclipped renders for both NaCl (`69,181` B) and Si (`59,142` B) with crisp lighting, white background, visible axes indicator, and zero overlay artifacts.
  - Kept the public NaCl sample at `docs/assets/nacl-sample.png` (`69,181` B, `< 200 KB`), whitelisted `docs/assets/*.png` in `.gitignore`, and deleted all temporary CIF/PNG files.
- Verified `uv run ruff check .` (`All checks passed!`), `uv run pytest -m "not live_vesta"` (`39 passed, 5 deselected`), and zero lingering `VESTA.exe` processes (`count = 0`).

## Phase 4 — Complete

**V1 Ready for GitHub Publish（等待主人确认建仓与 push）**

- Verified the local Orca registration with `orca bot tools`. The official Python MCP client launched the exact registered command, `uv --directory F:/orca/VESTA-mcp run --quiet vesta-mcp serve`, from a directory under `%TEMP%`. The acceptance process supplied `VESTA_PATH=D:\VESTA\VESTA.exe` for the local installation.
- `list_tools` returned all seven tools with valid input schemas and the expected properties and required fields. Raw server stdout contained nine valid JSON-RPC 2.0 frames and zero extraneous output.

| MCP tool | Live result |
| --- | --- |
| `vesta_doctor` | Found VESTA 3.5.8 and produced a 5,196-byte headless CIF probe. |
| `vesta_build_supercell` | Expanded an 8-atom diamond Si CIF (`a = 5.4309 Å`) to 16 atoms with `[2, 1, 1]`. |
| `vesta_build_slab` | Cleaved the supercell along (100), producing an 8-atom slab. |
| `vesta_add_vacuum` | Set 20 Å total vacuum along axis 2 and retained all eight atoms. |
| `vesta_inspect` | Confirmed Si₈, `c = 29.504075 Å`, and space group Pmma (51). |
| `vesta_convert` | Converted the padded CIF to a 5,468-byte `.vesta` project. |
| `vesta_render` | Rendered that project with `rotate_x=18`, `rotate_y=28`, and `scale=0.6`. The 456×387 PNG was 11,268 bytes and passed signature, terminal IEND, and Pillow integrity checks. |

- Removed the acceptance script and generated files from `%TEMP%`. Zero `VESTA.exe` processes remained after the MCP client disconnected and after the test suite.
- `uv run --locked ruff check --no-cache .` passed. `uv run --locked pytest -p no:cacheprovider` passed all 44 tests, including the live VESTA tests.
