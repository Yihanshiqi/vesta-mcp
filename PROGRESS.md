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

## Phase 3 handoff

- Write English and Chinese open-source documentation for setup, CLI commands, and MCP client configuration. Include the seven tool schemas, periodic extended XYZ guidance, and the interactive desktop/OpenGL requirement for rendering.
- Use generated NaCl and silicon fixtures for visual acceptance. Compare default and rotated/scaled views, PNG dimensions, framing and clipping. Keep any published examples free of local paths and private structures.
