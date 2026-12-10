# VESTA-mcp Progress

## Phase 1 — Complete

- `uv sync --locked` completed with project-local `.venv` on Python 3.12.16. `uv.lock` resolves 107 packages.
- `uv run ruff check .` reported `All checks passed!`.
- `uv run pytest` reported 25 passed, including the real Windows VESTA tests, with four pymatgen warnings for the minimal NaCl CIF fixture.
- `uv run vesta-mcp doctor --vesta D:/VESTA/VESTA.exe --json` reported VESTA 3.5.8 and a successful 5,196-byte CIF probe.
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

## Phase 2A / 2B handoff

- **2A** Replace the `serve` placeholder with FastMCP stdio. Keep stdout for protocol messages. Reuse the existing results and keep render in an interactive desktop session that can create an OpenGL context. Preserve isolated staging and process-handle cleanup.
- **2B** Expose the existing modeling functions. Validate tool paths and arguments at the MCP boundary. Supercell, slab, and vacuum require a lattice. Use extended XYZ for periodic round trips.

Phases 3 and 4 remain planned in [PLAN.md](PLAN.md).
